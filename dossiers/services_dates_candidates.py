"""Dates candidates extraites d'un document, confirmees par l'avocat.

L'extraction propose une date. Elle ne cree aucune alerte critique.
Seule la confirmation explicite de l'avocat cree une AlerteDelai
visible dans le cockpit.
"""

from datetime import datetime, time

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from dossiers.models import AlerteDelai, DateCandidateDelai
from dossiers.services_coherence_prescription import extraire_dates_citees

MENTION_DATE_CANDIDATE = (
    "Date candidate seulement : aucune alerte critique n'existe avant "
    "confirmation explicite de l'avocat."
)


def extraire_dates_candidates(dossier, avocat, texte_source, piece=None):
    if dossier.avocat_id != avocat.pk:
        raise PermissionDenied("Seul l'avocat du dossier peut extraire des dates candidates.")
    candidates = []
    for valeur in extraire_dates_citees(texte_source):
        candidate, _ = DateCandidateDelai.objects.get_or_create(
            dossier=dossier,
            avocat=avocat,
            piece=piece,
            date_candidate=valeur,
            statut=DateCandidateDelai.STATUT_A_CONFIRMER,
            defaults={"texte_source": (texte_source or "")[:2000]},
        )
        candidates.append(candidate)
    return candidates


def confirmer_date_candidate(candidate, avocat, libelle=None):
    if candidate.avocat_id != avocat.pk or candidate.dossier.avocat_id != avocat.pk:
        raise PermissionDenied("Seul l'avocat du dossier peut confirmer cette date.")
    if candidate.statut == DateCandidateDelai.STATUT_CONFIRMEE and candidate.alerte_delai_id:
        return candidate.alerte_delai
    if candidate.statut == DateCandidateDelai.STATUT_REJETEE:
        raise PermissionDenied("Une date rejetee ne peut pas etre confirmee.")
    date_limite = timezone.make_aware(
        datetime.combine(candidate.date_candidate, time(hour=23, minute=59))
    )
    alerte = AlerteDelai.objects.create(
        avocat=avocat,
        dossier=candidate.dossier,
        libelle=libelle or "Delai confirme depuis une date candidate",
        date_limite=date_limite,
        statut=AlerteDelai.STATUT_ACTIVE,
    )
    candidate.statut = DateCandidateDelai.STATUT_CONFIRMEE
    candidate.date_confirmation = timezone.now()
    candidate.alerte_delai = alerte
    candidate.save(
        update_fields=["statut", "date_confirmation", "alerte_delai", "modifie_le"]
    )
    return alerte


def rejeter_date_candidate(candidate, avocat):
    if candidate.avocat_id != avocat.pk or candidate.dossier.avocat_id != avocat.pk:
        raise PermissionDenied("Seul l'avocat du dossier peut rejeter cette date.")
    candidate.statut = DateCandidateDelai.STATUT_REJETEE
    candidate.date_confirmation = timezone.now()
    candidate.save(update_fields=["statut", "date_confirmation", "modifie_le"])
    return candidate
