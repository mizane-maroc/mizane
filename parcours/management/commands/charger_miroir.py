"""Charge le contenu du Miroir de l'Adversaire (F9) a partir de
parcours/donnees/miroir.json.

Validation avant tout enregistrement, pour chaque argument :
- la question existe (domaine + numero) ;
- l'article BO existe dans le corpus (jamais un numero invente) ;
- l'article est ancre dans la question : lie a la question, ou
  cite par son numero dans les points 1 a 3, ou sa loi est citee
  dans les points 1 a 3 ;
- l'argument et la preuve ne contiennent aucun motif interdit
  (prediction de l'issue, probabilite, date calendaire).

La commande est idempotente : un second passage met a jour les
3 arguments de chaque question, sans doublon.
"""
import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from corpus.models import ArticleBO, QuestionVerifiee
from parcours.models import ArgumentMiroir
from parcours.services import contenu_miroir_interdit

CHEMIN_DONNEES = (
    Path(__file__).resolve().parent.parent.parent
    / "donnees"
    / "miroir.json"
)


def _article_ancre(question, article):
    """Comment l'article est ancre dans la question : "lie" (lien
    direct dans le corpus), "cite" (numero cite dans les points
    1 a 3), "loi" (loi citee dans les points 1 a 3), ou None."""
    if question.articles.filter(pk=article.pk).exists():
        return "lie"
    textes = " ".join(
        question.texte_point(numero, "fr")[0] or ""
        for numero in (1, 2, 3)
    )
    numero = re.escape(article.article_numero)
    if re.search(
        r"art(?:icle)?\.?\s*" + numero + r"(?![0-9])",
        textes,
        re.IGNORECASE,
    ):
        return "cite"
    loi = article.loi_numero
    if loi in textes:
        return "loi"
    if loi.startswith("1-"):
        annee = "19" + loi.split("-")[1]
        if annee in textes:
            return "loi"
    return None


class Command(BaseCommand):
    help = "Charge le contenu du Miroir de l'Adversaire (F9)."

    def handle(self, *args, **options):
        try:
            donnees = json.loads(CHEMIN_DONNEES.read_text("utf-8"))
        except FileNotFoundError:
            raise CommandError(f"Fichier absent : {CHEMIN_DONNEES}")
        creees = 0
        mises_a_jour = 0
        for entree in donnees:
            question = QuestionVerifiee.objects.filter(
                domaine__slug=entree["domaine"],
                numero=entree["numero"],
            ).first()
            if question is None:
                raise CommandError(
                    "Question absente : %(domaine)s Q%(numero)s"
                    % entree
                )
            arguments = entree["arguments"]
            if len(arguments) != 3 or sorted(
                a["ordre"] for a in arguments
            ) != [1, 2, 3]:
                raise CommandError(
                    "La question %(domaine)s Q%(numero)s doit "
                    "avoir exactement 3 arguments, ordres 1, 2, 3."
                    % entree
                )
            for donnees_argument in arguments:
                article = ArticleBO.objects.filter(
                    loi_numero=donnees_argument["loi_numero"],
                    article_numero=donnees_argument[
                        "article_numero"
                    ],
                ).first()
                if article is None:
                    raise CommandError(
                        "Article BO absent : loi %(loi_numero)s, "
                        "art. %(article_numero)s (question "
                        "%(domaine)s Q%(numero)s)."
                        % {**donnees_argument, **entree}
                    )
                ancre = _article_ancre(question, article)
                if ancre is None:
                    raise CommandError(
                        "Article non ancre dans la question : loi "
                        "%(loi_numero)s, art. %(article_numero)s "
                        "(question %(domaine)s Q%(numero)s)."
                        % {**donnees_argument, **entree}
                    )
                for champ in ("argument", "preuve"):
                    interdits = contenu_miroir_interdit(
                        donnees_argument[champ]
                    )
                    if interdits:
                        raise CommandError(
                            "Motif interdit %(motifs)s dans le "
                            "champ %(champ)s (question %(domaine)s "
                            "Q%(numero)s, argument %(ordre)s)."
                            % {
                                "motifs": interdits,
                                "champ": champ,
                                "domaine": entree["domaine"],
                                "numero": entree["numero"],
                                "ordre": donnees_argument["ordre"],
                            }
                        )
                _, cree = ArgumentMiroir.objects.update_or_create(
                    question=question,
                    ordre=donnees_argument["ordre"],
                    defaults={
                        "argument": donnees_argument["argument"],
                        "preuve_a_reunir": donnees_argument[
                            "preuve"
                        ],
                        "article": article,
                    },
                )
                if cree:
                    creees += 1
                else:
                    mises_a_jour += 1
                self.stdout.write(
                    "  %(domaine)s Q%(numero)s argument "
                    "%(ordre)s : loi %(loi_numero)s, art. "
                    "%(article_numero)s (ancre : %(ancre)s)."
                    % {
                        **donnees_argument,
                        "domaine": entree["domaine"],
                        "numero": entree["numero"],
                        "ancre": ancre,
                    }
                )
        self.stdout.write(
            self.style.SUCCESS(
                f"Miroir charge : {creees} argument(s) cree(s), "
                f"{mises_a_jour} mis a jour."
            )
        )
