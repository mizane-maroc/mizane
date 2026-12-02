"""Commande planifiee de decouverte quotidienne de veille BO (lot A, A1)."""

from datetime import date

from django.core.management.base import BaseCommand
from django.utils import timezone

from communs.constantes import ROLE_ADMIN
from comptes.models import Utilisateur
from corpus.models import Domaine
from corpus.services_veille import (
    bo_deja_connu,
    extraire_articles_bo_pdf,
    proposer_brouillons_bo,
    telecharger_bo_pdf,
)
from journal.models import Notification


class Command(BaseCommand):
    """Consulte les numeros de BO candidats et prepare des brouillons detectes."""

    help = (
        "Decouvre les nouveaux BO, telecharge, extrait, calcule le diff et "
        "cree des brouillons au statut detecte sans publication automatique."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--numeros",
            nargs="+",
            required=True,
            help="Liste des numeros de BO a verifier (ex: 7540 7541).",
        )
        parser.add_argument(
            "--annee",
            type=int,
            default=None,
            help="Annee du BO (par defaut: annee locale courante).",
        )
        parser.add_argument(
            "--langue",
            default="ar",
            choices=["ar", "fr"],
            help="Langue du BO cible (ar ou fr).",
        )
        parser.add_argument(
            "--domaine",
            default="",
            help="Slug optionnel du domaine cible.",
        )
        parser.add_argument(
            "--date-bo",
            default="",
            help="Date du BO au format AAAA-MM-JJ (par defaut: date locale).",
        )

    def _notifier_admins(self, message):
        admins = Utilisateur.objects.filter(role=ROLE_ADMIN, is_active=True)
        for admin in admins:
            Notification.objects.create(
                utilisateur=admin,
                type_notification=Notification.TYPE_MAJ_BO,
                canal=Notification.CANAL_APPLICATION,
                statut=Notification.STATUT_ENVOYEE,
                contenu=message,
            )

    def handle(self, *args, **options):
        annee = options["annee"] or timezone.localdate().year
        langue = options["langue"]
        slug_domaine = (options["domaine"] or "").strip()
        domaine = None
        if slug_domaine:
            domaine = Domaine.objects.filter(slug=slug_domaine).first()
            if domaine is None:
                message = f"Alerte veille BO: domaine introuvable ({slug_domaine})."
                self._notifier_admins(message)
                self.stderr.write(message)
                return

        date_bo = timezone.localdate()
        if options["date_bo"]:
            date_bo = date.fromisoformat(options["date_bo"])

        for numero_brut in options["numeros"]:
            numero = str(numero_brut).strip()
            if not numero:
                continue
            if bo_deja_connu(numero):
                self.stdout.write(f"BO {numero}: deja connu, ignore.")
                continue

            resultat_dl = telecharger_bo_pdf(
                bo_numero=numero,
                bo_annee=annee,
                langue=langue,
            )
            if resultat_dl.get("statut") == "ECHEC":
                details_err = " | ".join(resultat_dl.get("erreurs") or [])
                alerte = (
                    f"Echec decouverte BO {numero} ({annee}, {langue}): "
                    f"{details_err or 'source indisponible ou structure inattendue'}."
                )
                self._notifier_admins(alerte)
                self.stderr.write(alerte)
                continue

            chemin_pdf = resultat_dl.get("chemin")
            articles_extraits = extraire_articles_bo_pdf(chemin_pdf)
            if not articles_extraits:
                alerte = (
                    f"Extraction vide ou structure modifiee pour BO {numero} "
                    f"({annee}, {langue})."
                )
                self._notifier_admins(alerte)
                self.stderr.write(alerte)
                continue

            resume = proposer_brouillons_bo(
                domaine=domaine,
                bo_numero=numero,
                bo_date=date_bo,
                articles_nouveaux=articles_extraits,
            )
            nb_brouillons = len(resume.get("brouillons") or [])
            for brouillon in resume.get("brouillons") or []:
                if brouillon.statut != "detecte":
                    brouillon.statut = "detecte"
                    brouillon.save(update_fields=["statut"])
            self.stdout.write(
                f"BO {numero}: {nb_brouillons} brouillon(s) en statut detecte."
            )
