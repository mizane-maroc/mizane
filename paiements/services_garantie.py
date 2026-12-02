"""Garantie de service paliers 2 et 3 apres 90 jours sans dossier F8.

Ce n'est pas une garantie de volume. La regle est verifiable :
abonnement pro paye et actif, palier 2 ou 3, avocat verifie,
profil recevable, aucun dossier F8 recu pendant les 90 premiers
jours de l'abonnement paye. Si toutes les conditions sont remplies,
le mois suivant est gratuit par prolongation de 30 jours.
"""

from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from communs.constantes import ABONNEMENT_ACTIF
from dossiers.models import DossierF8
from paiements.models import Abonnement

MENTION_GARANTIE_90J = (
    "Garantie de service seulement : si aucun dossier F8 n'est recu "
    "pendant 90 jours dans les conditions verifiables, le mois suivant "
    "est gratuit. Aucun volume de dossiers n'est promis."
)


def _debut_periode(abonnement):
    return timezone.make_aware(
        datetime.combine(abonnement.date_debut, time.min)
    )


def evaluer_garantie_service(abonnement, maintenant=None):
    reference = maintenant or timezone.now()
    raisons = []
    if not abonnement.est_pro or abonnement.palier_formule() not in (2, 3):
        raisons.append("Formule palier 2 ou 3 requise.")
    if abonnement.statut != ABONNEMENT_ACTIF:
        raisons.append("Abonnement actif requis.")
    avocat = getattr(abonnement.utilisateur, "profil_avocat", None)
    if avocat is None:
        raisons.append("Profil avocat requis.")
    else:
        if not avocat.justificatif_barreau_verifie:
            raisons.append("Justificatif de barreau verifie requis.")
        if avocat.palier != abonnement.palier_formule():
            raisons.append("Palier avocat different de la formule payee.")
        if not avocat.ville or not avocat.specialites.exists():
            raisons.append("Ville et specialites requises pour recevoir des dossiers.")
    debut = _debut_periode(abonnement)
    fin = debut + timedelta(days=90)
    if reference < fin:
        raisons.append("Periode de 90 jours non terminee.")
    dossiers_recus = 0
    if avocat is not None:
        dossiers_recus = DossierF8.objects.filter(
            avocat=avocat,
            consentement=True,
            date_envoi__gte=debut,
            date_envoi__lt=fin,
        ).count()
    if dossiers_recus:
        raisons.append("Au moins un dossier F8 a ete recu pendant la periode.")
    if abonnement.garantie_90j_mois_gratuit:
        raisons.append("Mois gratuit deja applique pour cet abonnement.")
    return {
        "mention": MENTION_GARANTIE_90J,
        "eligible": not raisons,
        "raisons": raisons,
        "periode_debut": debut.isoformat(),
        "periode_fin": fin.isoformat(),
        "dossiers_recus": dossiers_recus,
        "mois_suivant_gratuit": not raisons,
    }


@transaction.atomic
def appliquer_garantie_service(abonnement, maintenant=None):
    evaluation = evaluer_garantie_service(abonnement, maintenant=maintenant)
    if not evaluation["eligible"]:
        return {"statut": "NON_ELIGIBLE", **evaluation}
    reference = maintenant or timezone.now()
    base_fin = abonnement.date_fin or reference.date()
    abonnement.date_fin = base_fin + timedelta(days=30)
    abonnement.garantie_90j_evaluee_le = reference
    abonnement.garantie_90j_mois_gratuit = True
    abonnement.garantie_90j_dossiers_recus = evaluation["dossiers_recus"]
    abonnement.save(
        update_fields=[
            "date_fin",
            "garantie_90j_evaluee_le",
            "garantie_90j_mois_gratuit",
            "garantie_90j_dossiers_recus",
            "modifie_le",
        ]
    )
    return {
        "statut": "MOIS_GRATUIT_APPLIQUE",
        "date_fin": abonnement.date_fin.isoformat(),
        **evaluation,
    }
