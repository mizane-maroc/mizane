"""Suivi Mahakim manuel saisi par l'avocat, sans connexion Mahakim."""

from datetime import datetime, time

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from dossiers.models import AlerteDelai, SuiviMahakimManuel

MENTION_MAHAKIM_MANUEL = (
    "Suivi saisi manuellement par l'avocat. Mizane ne se connecte pas "
    "a Mahakim et ne depose rien."
)


def saisir_suivi_mahakim_manuel(
    dossier,
    avocat,
    statut_saisi,
    date_statut,
    prochaine_date=None,
    reference_mahakim="",
    note="",
):
    if dossier.avocat_id != avocat.pk:
        raise PermissionDenied("Seul l'avocat du dossier peut saisir le suivi.")
    statut = (statut_saisi or "").strip()
    if not statut:
        raise ValidationError("Statut Mahakim saisi obligatoire.")
    suivi = SuiviMahakimManuel(
        dossier=dossier,
        avocat=avocat,
        statut_saisi=statut,
        reference_mahakim=(reference_mahakim or "").strip(),
        date_statut=date_statut,
        prochaine_date=prochaine_date,
        note=(note or "").strip(),
    )
    suivi.full_clean()
    suivi.save()
    if prochaine_date is not None:
        date_limite = timezone.make_aware(
            datetime.combine(prochaine_date, time(23, 59))
        )
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            dossier=dossier,
            libelle=f"Mahakim manuel : {statut}",
            date_limite=date_limite,
            statut=AlerteDelai.STATUT_ACTIVE,
        )
        suivi.alerte_delai = alerte
        suivi.save(update_fields=["alerte_delai", "modifie_le"])
    return suivi
