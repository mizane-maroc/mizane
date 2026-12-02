"""Import et audit des fiches Miroir de l'Adversaire (F9).

Point P1.9 du cahier des charges d'integration.

Deux modes, une seule commande :
- import (defaut) : lit un fichier JSON au meme format que
  parcours/donnees/miroir.json et charge ses fiches. Chaque fiche
  est validee avec les memes regles que charger_miroir : question
  existante (domaine + numero), article BO existant dans le
  corpus, article ancre dans la question (lien direct, numero
  cite dans les points 1 a 3, ou loi citee), aucun motif interdit
  dans les arguments et les preuves, aucun tiret cadratin ni
  demi-cadratin dans la fiche. Une fiche invalide est rejetee
  proprement : message clair, compteur de rejets, rien n'est
  enregistre pour cette fiche, et la commande continue avec les
  fiches suivantes. L'import est idempotent : un second passage
  met a jour les 3 arguments de chaque question, sans doublon.
  Le chemin du fichier est ancre a settings.BASE_DIR : tout
  chemin qui en sort est refuse.
- audit (--audit) : verifie 0 tiret cadratin et 0 demi-cadratin
  dans le code (meme perimetre que audit_zero_tiret, ancre a
  settings.BASE_DIR) et signale les questions verifiees sans
  ArticleBO lie. En cas de probleme, la commande sort en echec
  (CommandError) avec la liste. Sinon elle affiche un message
  de succes.

Note sur "article verifie" : ArticleBO ne porte aucun drapeau
de verification, seulement un statut en vigueur, modifie ou
abroge. Comme dans charger_miroir, un article est donc tenu
pour verifie quand il existe dans le corpus, jamais un numero
invente.

Les caracteres interdits sont ecrits ici en echappement Unicode
pour que ce fichier lui-meme ne les contienne pas.
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count

from communs.validateurs import verifier_zero_tiret_json
from corpus.models import ArticleBO, QuestionVerifiee
from parcours.management.commands.charger_miroir import _article_ancre
from parcours.models import ArgumentMiroir
from parcours.services import contenu_miroir_interdit

CHEMIN_DEFAUT = "parcours/donnees/miroir.json"


def _resoudre_chemin_fichier(valeur):
    """Chemin du fichier a importer, ancre a settings.BASE_DIR.

    Un chemin relatif est lu depuis BASE_DIR. Un chemin absolu
    doit rester dans BASE_DIR. Tout chemin qui en sort est refuse.
    """
    racine = Path(settings.BASE_DIR).resolve()
    chemin = Path(valeur)
    if not chemin.is_absolute():
        chemin = racine / chemin
    chemin = chemin.resolve()
    if not chemin.is_relative_to(racine):
        raise CommandError(
            "Option --fichier refusee : le chemin doit rester "
            "dans BASE_DIR."
        )
    return chemin


def _valider_fiche(entree):
    """Motifs de rejet d'une fiche, liste vide si elle est valide.

    Validation en lecture seule : elle ne touche jamais a la base.
    Les regles sont celles de charger_miroir, avec en plus le
    controle 0 tiret sur le contenu de la fiche.
    """
    if not isinstance(entree, dict):
        return ["Fiche mal formee : un objet JSON est attendu."]
    domaine = entree.get("domaine")
    numero = entree.get("numero")
    arguments = entree.get("arguments")
    if not domaine or numero is None or not isinstance(arguments, list):
        return [
            "Fiche mal formee : domaine, numero et arguments "
            "sont obligatoires."
        ]
    rejets = []
    try:
        verifier_zero_tiret_json(entree)
    except ValidationError:
        rejets.append(
            f"Tiret cadratin ou demi-cadratin interdit dans la "
            f"fiche {domaine} Q{numero}."
        )
    question = QuestionVerifiee.objects.filter(
        domaine__slug=domaine,
        numero=numero,
    ).first()
    if question is None:
        rejets.append(f"Question absente : {domaine} Q{numero}.")
        return rejets
    ordres = []
    for donnees_argument in arguments:
        if not isinstance(donnees_argument, dict):
            rejets.append(
                f"Argument mal forme dans la fiche {domaine} "
                f"Q{numero}."
            )
            return rejets
        ordres.append(donnees_argument.get("ordre"))
    if (
        len(ordres) != 3
        or not all(isinstance(ordre, int) for ordre in ordres)
        or sorted(ordres) != [1, 2, 3]
    ):
        rejets.append(
            f"La question {domaine} Q{numero} doit avoir "
            "exactement 3 arguments, ordres 1, 2, 3."
        )
        return rejets
    for donnees_argument in arguments:
        loi = donnees_argument.get("loi_numero")
        numero_article = donnees_argument.get("article_numero")
        article = None
        if loi and numero_article:
            article = ArticleBO.objects.filter(
                loi_numero=loi,
                article_numero=numero_article,
            ).first()
        if article is None:
            rejets.append(
                f"Article BO absent : loi {loi}, art. "
                f"{numero_article} (question {domaine} "
                f"Q{numero})."
            )
            continue
        if _article_ancre(question, article) is None:
            rejets.append(
                f"Article non ancre dans la question : loi {loi}, "
                f"art. {numero_article} (question {domaine} "
                f"Q{numero})."
            )
            continue
        for champ in ("argument", "preuve"):
            interdits = contenu_miroir_interdit(
                donnees_argument.get(champ) or ""
            )
            if interdits:
                rejets.append(
                    f"Motif interdit {interdits} dans le champ "
                    f"{champ} (question {domaine} Q{numero}, "
                    f"argument {donnees_argument.get('ordre')})."
                )
    return rejets


def _importer_fiche(entree):
    """Enregistre les 3 arguments d'une fiche deja validee.

    Renvoie (crees, mis_a_jour). Tout ou rien par fiche : les
    3 arguments sont ecrits dans une seule transaction.
    """
    question = QuestionVerifiee.objects.get(
        domaine__slug=entree["domaine"],
        numero=entree["numero"],
    )
    crees = 0
    mis_a_jour = 0
    with transaction.atomic():
        for donnees_argument in entree["arguments"]:
            article = ArticleBO.objects.get(
                loi_numero=donnees_argument["loi_numero"],
                article_numero=donnees_argument["article_numero"],
            )
            _, cree = ArgumentMiroir.objects.update_or_create(
                question=question,
                ordre=donnees_argument["ordre"],
                defaults={
                    "argument": donnees_argument["argument"],
                    "preuve_a_reunir": donnees_argument["preuve"],
                    "article": article,
                },
            )
            if cree:
                crees += 1
            else:
                mis_a_jour += 1
    return crees, mis_a_jour


class Command(BaseCommand):
    help = (
        "Importe des fiches Miroir depuis un fichier JSON "
        "(defaut : parcours/donnees/miroir.json) ou audite le "
        "Miroir avec --audit (0 tiret dans le code, questions "
        "sans ArticleBO signalees)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--fichier",
            type=str,
            default=None,
            help=(
                "Chemin du fichier JSON a importer, relatif a "
                "BASE_DIR (defaut : parcours/donnees/miroir.json). "
                "Un chemin qui sort de BASE_DIR est refuse."
            ),
        )
        parser.add_argument(
            "--audit",
            action="store_true",
            help=(
                "Audit global : 0 tiret cadratin ni demi-cadratin "
                "dans le code, questions verifiees sans ArticleBO "
                "signalees. Ignore --fichier."
            ),
        )

    def handle(self, *args, **options):
        if options.get("audit"):
            self._audit()
            return
        self._importer(options.get("fichier") or CHEMIN_DEFAUT)

    def _importer(self, valeur_chemin):
        chemin = _resoudre_chemin_fichier(valeur_chemin)
        if not chemin.is_file():
            raise CommandError(f"Fichier absent : {chemin}")
        try:
            donnees = json.loads(chemin.read_text(encoding="utf-8"))
        except json.JSONDecodeError as erreur:
            raise CommandError(
                f"Fichier JSON invalide : {chemin} ({erreur})."
            )
        if not isinstance(donnees, list):
            raise CommandError(
                "Fichier JSON invalide : une liste de fiches "
                "est attendue."
            )
        crees = 0
        mises_a_jour = 0
        rejetees = 0
        for entree in donnees:
            motifs = _valider_fiche(entree)
            if motifs:
                rejetees += 1
                for motif in motifs:
                    self.stderr.write(
                        self.style.WARNING("  Rejet : " + motif)
                    )
                continue
            crees_fiche, mises_a_jour_fiche = _importer_fiche(entree)
            crees += crees_fiche
            mises_a_jour += mises_a_jour_fiche
            self.stdout.write(
                f"  {entree['domaine']} Q{entree['numero']} : "
                f"{crees_fiche} argument(s) cree(s), "
                f"{mises_a_jour_fiche} mis a jour."
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Miroir importe : {crees} argument(s) cree(s), "
                f"{mises_a_jour} mis a jour, {rejetees} fiche(s) "
                "rejetee(s)."
            )
        )

    def _audit(self):
        problemes = []
        try:
            call_command("audit_zero_tiret")
        except CommandError as erreur:
            problemes.append(str(erreur))
        sans_article = (
            QuestionVerifiee.objects.annotate(
                nombre_articles=Count("articles")
            )
            .filter(nombre_articles=0)
            .order_by("domaine__slug", "numero")
        )
        for question in sans_article:
            problemes.append(
                f"Question sans ArticleBO : "
                f"{question.domaine.slug} Q{question.numero}."
            )
        if problemes:
            for probleme in problemes:
                self.stderr.write(
                    self.style.ERROR("  - " + probleme)
                )
            raise CommandError(
                "Audit Miroir echoue : " + "; ".join(problemes)
            )
        self.stdout.write(
            self.style.SUCCESS(
                "Audit Miroir reussi : 0 tiret interdit dans le "
                "code et chaque question verifiee a au moins un "
                "ArticleBO lie."
            )
        )
