"""Point H2 (Lot H) : vue dediee avocat MRE.

Reception et consultation des dossiers F8 et Passeports MRE pour les
avocats de specialite `mre` et de palier 2 ou 3 (`PALIER_2`, `PALIER_3`).
- Conserve le masquage des coordonnees du citoyen avant acceptation
  (`presenter_dossier_pour_avocat`) ;
- Aucun depot automatique ;
- Journalise la consultation dans `JournalHorodate`.
"""
from django.core.exceptions import PermissionDenied

from communs.constantes import PALIER_2, PALIER_3
from comptes.models import Avocat, nettoyer_texte_simple
from dossiers.models import DossierF8, Passeport
from dossiers.services_f8 import presenter_dossier_pour_avocat
from journal.models import JournalHorodate


def _avocat_est_mre_et_eligible(avocat):
    """Verifie que l'avocat possede la specialite mre et, hors acces
    ouvert, qu'il est palier 2 ou 3. En acces ouvert, tout avocat a
    la specialite mre est eligible, quel que soit son palier
    (decision Moulay 2026-12-08 : Gratuit = palier 3 le temps des
    tests)."""
    if avocat is None or not isinstance(avocat, Avocat):
        return False
    if not avocat.specialites.filter(nom="mre").exists():
        return False
    from django.conf import settings

    if getattr(settings, "MIZANE_ACCES_OUVERT", False):
        return True
    if avocat.palier not in (PALIER_2, PALIER_3):
        return False
    return True


def obtenir_vue_avocat_mre_h2(avocat):
    """Construit la vue dediee avocat MRE (dossiers F8 et Passeports MRE).

    Leve `PermissionDenied` si l'avocat n'a pas la specialite `mre`
    ou, hors acces ouvert, s'il n'est pas palier 2/3.
    """
    if not _avocat_est_mre_et_eligible(avocat):
        raise PermissionDenied(
            "Acces reserve aux avocats de specialite MRE et de palier 2 ou 3."
        )

    dossiers_qs = (
        DossierF8.objects.select_related(
            "citoyen",
            "citoyen__utilisateur",
            "avocat",
            "specialite",
        )
        .filter(avocat=avocat)
        .filter(citoyen__est_mre=True)
        .order_by("-date_envoi")
    )

    dossiers_presentes = [
        presenter_dossier_pour_avocat(dossier, avocat=avocat)
        for dossier in dossiers_qs
    ]

    passeports_qs = (
        Passeport.objects.select_related("citoyen", "citoyen__utilisateur", "coffre", "avocat")
        .filter(avocat=avocat, statut=Passeport.STATUT_TRANSMIS)
        .order_by("-modifie_le")
    )

    passeports_recus = []
    for passeport in passeports_qs:
        est_accepte_ou_transmis = passeport.statut == Passeport.STATUT_TRANSMIS
        passeports_recus.append(
            {
                "id": str(passeport.pk),
                "statut": passeport.statut,
                "citoyen": {
                    "nom_complet": nettoyer_texte_simple(
                        passeport.citoyen.nom_complet
                    ),
                    "est_mre": passeport.citoyen.est_mre,
                    "pays_residence": passeport.citoyen.pays_residence,
                    "ville": nettoyer_texte_simple(
                        passeport.citoyen.ville
                    ),
                },
                "membres_famille": list(passeport.membres_famille or []),
                "inventaire_patrimoine": list(
                    passeport.inventaire_patrimoine or []
                ),
                "situation_familiale": dict(passeport.situation_familiale or {}),
                "personne_confiance_nom": passeport.personne_confiance_nom,
                "personne_confiance_contact": (
                    passeport.personne_confiance_contact
                    if est_accepte_ou_transmis
                    else ""
                ),
                "coffre_id": passeport.coffre_id,
            }
        )

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_CONSULTATION_VUE_MRE,
        acteur=avocat.utilisateur,
        details={
            "avocat_id": str(avocat.pk),
            "palier": avocat.palier,
            "specialite": "mre",
            "nombre_dossiers_f8": len(dossiers_presentes),
            "nombre_passeports_mre": len(passeports_recus),
            "depot_automatique": False,
        },
    )

    return {
        "avocat_id": str(avocat.pk),
        "palier": avocat.palier,
        "specialite": "mre",
        "dossiers_f8": dossiers_presentes,
        "passeports_mre": passeports_recus,
        "depot_automatique": False,
    }
