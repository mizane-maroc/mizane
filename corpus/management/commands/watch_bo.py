"""Commande watch_bo (P1.7, chantier 1) : detection des textes BO
a re-verifier, et telechargement HTTP reel des nouveaux BO.

Sans option : detection seulement, comme avant (aucun appel
HTTP, aucune publication, pas de Celery).

Avec --telecharger : telecharge les BO donnes par --bo-numeros
qui sont absents du dossier bo-pdf/ et du corpus, puis propose
des brouillons de veille (statut "detecte") a partir des
articles extraits du PDF. Jamais de publication : la porte
P1.7 (validation humaine + avis ecrit de l'avocat) reste la
seule voie de publication.

Limite honnete : la commande ne peut pas decouvrir seule les
numeros des nouveaux BO (le site SGG ne publie pas de liste
exploitable en HTTP simple). Sans --bo-numeros, elle ne
telecharge rien et l'explique.
"""
from datetime import date

from django.core.management.base import BaseCommand

from corpus.models import ArticleBO
from corpus.services_veille import (
    bo_deja_connu,
    detecter_articles_a_reverifier,
    extraire_articles_bo_pdf,
    proposer_brouillons_bo,
    telecharger_bo_pdf,
)


class Command(BaseCommand):
    help = (
        "Liste les articles BO a re-verifier "
        "(date de verification plus vieille que le seuil), "
        "et telecharge les nouveaux BO avec --telecharger."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--jours",
            type=int,
            default=180,
            help="Age maximal en jours avant re-verification (180).",
        )
        parser.add_argument(
            "--telecharger",
            action="store_true",
            help="Telecharger les nouveaux BO donnes par "
            "--bo-numeros (aucune publication).",
        )
        parser.add_argument(
            "--bo-numeros",
            nargs="*",
            default=None,
            help="Numeros de BO a telecharger, ex. 7537 7538.",
        )
        parser.add_argument(
            "--annee",
            type=int,
            default=None,
            help="Annee des BO a telecharger "
            "(annee en cours par defaut).",
        )
        parser.add_argument(
            "--langue",
            choices=("ar", "fr"),
            default="ar",
            help="Langue du PDF BO a telecharger (ar par defaut).",
        )
        parser.add_argument(
            "--dossier-bo",
            default=None,
            help="Dossier local des PDF BO "
            "(bo-pdf/ du projet par defaut).",
        )
        parser.add_argument(
            "--delai",
            type=int,
            default=30,
            help="Delai maximal en secondes par tentative HTTP (30).",
        )

    def handle(self, *args, **options):
        jours = options["jours"]
        articles = detecter_articles_a_reverifier(
            ArticleBO.objects.all(), jours=jours
        )
        nombre = articles.count()
        self.stdout.write(
            f"{nombre} texte(s) a re-verifier "
            f"(plus de {jours} jours sans verification) :"
        )
        for article in articles.order_by("loi_numero", "article_numero"):
            self.stdout.write(
                f"Loi {article.loi_numero}, article "
                f"{article.article_numero}"
            )
        if not options["telecharger"]:
            return
        self._telecharger_nouveaux(options)

    def _telecharger_nouveaux(self, options):
        numeros = options["bo_numeros"] or []
        if not numeros:
            self.stdout.write(
                "Telechargement demande sans numero de BO : "
                "aucun BO telecharge."
            )
            self.stdout.write(
                "Precisez les numeros : watch_bo --telecharger "
                "--bo-numeros 7537 7538 [--annee 2026] "
                "[--langue ar]."
            )
            self.stdout.write(
                "La decouverte automatique des nouveaux numeros "
                "n'existe pas encore : le site SGG ne publie pas "
                "de liste exploitable en HTTP simple."
            )
            return
        annee = options["annee"] or date.today().year
        langue = options["langue"]
        dossier = options["dossier_bo"]
        delai = options["delai"]
        telecharges = 0
        deja_connus = 0
        echecs = 0
        brouillons_crees = 0
        for numero in numeros:
            if bo_deja_connu(numero, dossier):
                deja_connus += 1
                self.stdout.write(
                    f"BO {numero} : deja connu "
                    "(fichier local ou corpus), ignore."
                )
                continue
            resultat = telecharger_bo_pdf(
                numero,
                annee,
                dossier=dossier,
                langue=langue,
                delai_secondes=delai,
            )
            if resultat["statut"] != "TELECHARGE":
                echecs += 1
                details = "; ".join(resultat["erreurs"])
                self.stdout.write(
                    f"BO {numero} : echec du telechargement. "
                    f"{details}"
                )
                continue
            telecharges += 1
            self.stdout.write(
                f"BO {numero} : telecharge "
                f"({resultat['taille_octets']} octets, "
                f"protocole {resultat['protocole']})."
            )
            articles_extraits = extraire_articles_bo_pdf(
                resultat["chemin"]
            )
            if not articles_extraits:
                self.stdout.write(
                    f"BO {numero} : 0 article extrait du PDF : "
                    "les brouillons sont a preparer a la main."
                )
                continue
            proposition = proposer_brouillons_bo(
                domaine=None,
                bo_numero=numero,
                bo_date=None,
                articles_nouveaux=articles_extraits,
            )
            brouillons_crees += len(proposition["brouillons"])
            ignores = len(proposition["ignores_sans_loi"])
            self.stdout.write(
                f"BO {numero} : "
                f"{len(proposition['brouillons'])} brouillon(s) "
                "cree(s) (statut detecte, aucune publication)"
                + (
                    f", {ignores} article(s) ignore(s) "
                    "(numero de loi introuvable)"
                    if ignores
                    else ""
                )
                + "."
            )
            self.stdout.write(
                "Attention : le texte extrait du PDF doit etre "
                "re-verifie par un humain avant toute validation "
                "de brouillon."
            )
        self.stdout.write(
            f"Compte-rendu telechargement : {telecharges} "
            f"telecharge(s), {deja_connus} deja connu(s), "
            f"{echecs} echec(s), {brouillons_crees} "
            "brouillon(s) cree(s), 0 publication."
        )
