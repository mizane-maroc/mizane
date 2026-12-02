"""Service deterministe du cockpit avocat trie par urgence (lot F, F3)."""

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from alertes.services import (
    AVERTISSEMENT,
    COULEUR_DEPASSEE,
    COULEUR_NORMALE,
    COULEUR_ORANGE,
    COULEUR_ROUGE,
    NOTE_FETES_RELIGIEUSES,
    couleur_delai,
    delai_restant_texte,
)
from communs.constantes import DOSSIER_ACCEPTE, ROLE_AVOCAT
from comptes.models import Avocat
from dossiers.models import AlerteDelai, DossierF8
from dossiers.services_coherence_prescription import analyser_coherence_dossier
from dossiers.services_f8 import presenter_dossier_pour_avocat
from dossiers.services_palier3 import construire_analytics_marche_palier3
from dossiers.services_preparation_f8 import construire_indicateur_preparation_f8

ORDRE_URGENCE_NIVEAU = {
    AlerteDelai.NIVEAU_ROUGE: 0,
    COULEUR_ROUGE: 0,
    COULEUR_DEPASSEE: 1,
    AlerteDelai.NIVEAU_ORANGE: 2,
    COULEUR_ORANGE: 2,
    AlerteDelai.NIVEAU_NORMAL: 3,
    COULEUR_NORMALE: 3,
}


def _resoudre_avocat_cockpit(avocat_ou_utilisateur):
    """Resout et valide le profil Avocat pour l'acces au cockpit."""
    if isinstance(avocat_ou_utilisateur, Avocat):
        return avocat_ou_utilisateur

    if avocat_ou_utilisateur is None or not getattr(
        avocat_ou_utilisateur, "is_authenticated", False
    ):
        raise PermissionDenied("Authentification de l'avocat requise.")

    if getattr(avocat_ou_utilisateur, "role", None) != ROLE_AVOCAT:
        raise PermissionDenied("Acces reserve aux avocats.")

    profil = (
        getattr(avocat_ou_utilisateur, "profil_avocat", None)
        or getattr(avocat_ou_utilisateur, "avocat", None)
        or Avocat.objects.filter(utilisateur=avocat_ou_utilisateur).first()
    )
    if profil is None:
        raise PermissionDenied("Profil avocat introuvable.")
    return profil


def _rang_urgence(niveau_ou_couleur):
    """Retourne un rang numerique d'urgence (0 = plus urgent)."""
    return ORDRE_URGENCE_NIVEAU.get(niveau_ou_couleur, 99)


def construire_cockpit_avocat_f3(avocat_ou_utilisateur, maintenant=None):
    """Construit le cockpit de l'avocat trie par urgence (alertes F4 et dossiers F8).

    Reutilise AlerteDelai.calculer_niveau(), couleur_delai() et
    presenter_dossier_pour_avocat() en conservant le masquage de l'identite
    du citoyen avant acceptation du dossier.
    """
    avocat = _resoudre_avocat_cockpit(avocat_ou_utilisateur)
    reference_temps = maintenant or timezone.now()

    alertes_qs = (
        AlerteDelai.objects.filter(
            avocat=avocat,
            statut=AlerteDelai.STATUT_ACTIVE,
        )
        .select_related("dossier", "dossier__citoyen")
        .order_by("date_limite", "id")
    )

    alertes_triees = []
    for alerte in alertes_qs:
        niveau_modele = alerte.calculer_niveau()
        couleur_f4 = couleur_delai(alerte.date_limite, maintenant=reference_temps)
        niveau_effectif = (
            couleur_f4
            if couleur_f4 == COULEUR_DEPASSEE
            else niveau_modele
        )
        rang = _rang_urgence(niveau_effectif)
        alertes_triees.append(
            {
                "alerte_id": alerte.id,
                "libelle": alerte.libelle,
                "affaire_libelle": alerte.affaire_libelle,
                "dossier_id": alerte.dossier_id,
                "date_limite": alerte.date_limite.isoformat(),
                "niveau_modele": niveau_modele,
                "couleur_f4": couleur_f4,
                "niveau_urgence": niveau_effectif,
                "delai_restant": delai_restant_texte(
                    alerte.date_limite, maintenant=reference_temps
                ),
                "rang_urgence": rang,
            }
        )

    alertes_triees.sort(
        key=lambda item: (item["rang_urgence"], item["date_limite"], item["alerte_id"])
    )

    dossiers_qs = (
        DossierF8.objects.filter(avocat=avocat)
        .select_related("citoyen", "avocat", "specialite")
        .order_by("date_limite_acceptation", "id")
    )

    dossiers_tries = []
    for dossier in dossiers_qs:
        presentation = presenter_dossier_pour_avocat(dossier, avocat=avocat)
        if dossier.date_limite_acceptation is not None:
            couleur_limite = couleur_delai(
                dossier.date_limite_acceptation, maintenant=reference_temps
            )
            rang_dossier = _rang_urgence(couleur_limite)
            timestamp_limite = dossier.date_limite_acceptation.timestamp()
        else:
            couleur_limite = COULEUR_NORMALE
            rang_dossier = _rang_urgence(COULEUR_NORMALE)
            timestamp_limite = float("inf")

        coherence = analyser_coherence_dossier(
            dossier, maintenant=reference_temps
        )
        dossiers_tries.append(
            {
                "dossier": presentation,
                "couleur_limite": couleur_limite,
                "rang_urgence": rang_dossier,
                "alertes_coherence": coherence,
                "alertes_coherence_total": coherence["total"],
                "alertes_coherence_critiques": coherence["critiques"],
                "indicateur_preparation_f8": construire_indicateur_preparation_f8(
                    dossier, maintenant=reference_temps
                ),
                "dates_candidates_a_confirmer": dossier.dates_candidates_delai.filter(
                    statut="a_confirmer"
                ).count(),
                "_timestamp_limite": timestamp_limite,
                "_id": dossier.id,
            }
        )

    dossiers_tries.sort(
        key=lambda item: (
            item["rang_urgence"],
            item["_timestamp_limite"],
            item["_id"],
        )
    )

    for item in dossiers_tries:
        item.pop("_timestamp_limite", None)
        item.pop("_id", None)

    return {
        "avocat_id": avocat.id,
        "palier": avocat.palier,
        "peut_recevoir_f8": avocat.peut_recevoir_f8(),
        "avertissement": AVERTISSEMENT,
        "note_fetes_religieuses": NOTE_FETES_RELIGIEUSES,
        "alertes_f4": alertes_triees,
        "alertes_coherence_total": sum(
            item["alertes_coherence_total"] for item in dossiers_tries
        ),
        "alertes_coherence_critiques": sum(
            item["alertes_coherence_critiques"] for item in dossiers_tries
        ),
        "dossiers_f8": dossiers_tries,
        "palier3": construire_analytics_marche_palier3(avocat)
        if (avocat.palier == 3 and avocat.justificatif_barreau_verifie) or __import__("django.conf", fromlist=["settings"]).settings.MIZANE_ACCES_OUVERT
        else None,
        "statuts_acceptes_identite_visible": [DOSSIER_ACCEPTE],
    }
