"""Mode hors ligne et synchronisation serveur E4 (Lot E).

Garde-fous stricts :
- aucun delai legal ne nait hors ligne ;
- le journal local est purement informatif et n'est jamais une source
  de dates juridiques ou de dates limites ;
- lors de la synchronisation, les dates legales sont calculees
  exclusivement cote serveur via calculateurs.services.calculer_delai.
"""
from datetime import date

from django.utils import timezone

from calculateurs.services import calculer_delai

MATRICE_DISPONIBILITE_HORS_LIGNE_E4 = [
    {
        "fonctionnalite": "consultation_questions_deja_chargees",
        "hors_ligne": True,
        "connexion_requise": False,
        "motif": "Lecture du cache local deja telecharge (format 8 points).",
    },
    {
        "fonctionnalite": "consultation_parcours_local",
        "hors_ligne": True,
        "connexion_requise": False,
        "motif": "Consultation des etapes et pieces deja en cache.",
    },
    {
        "fonctionnalite": "journal_local_informatif",
        "hors_ligne": True,
        "connexion_requise": False,
        "motif": (
            "Saisie d'actions informatives locales, sans calcul ni "
            "creation de delai legal."
        ),
    },
    {
        "fonctionnalite": "calcul_delai_legal",
        "hors_ligne": False,
        "connexion_requise": True,
        "motif": "Calcul officiel exclusivement cote serveur (calculer_delai).",
    },
    {
        "fonctionnalite": "transmission_dossier_f8",
        "hors_ligne": False,
        "connexion_requise": True,
        "motif": "Transmission au serveur et demarrage du compteur horaire.",
    },
    {
        "fonctionnalite": "generation_pacte_pdf",
        "hors_ligne": False,
        "connexion_requise": True,
        "motif": "Generation PDF et trace SHA256 cote serveur.",
    },
    {
        "fonctionnalite": "paiement_et_bon_prepaye",
        "hors_ligne": False,
        "connexion_requise": True,
        "motif": "Validation atomique cote serveur.",
    },
]

TYPES_ACTIONS_JOURNAL_LOCAL = frozenset(
    {
        "consultation_fiche",
        "cochage_etape_local",
        "cochage_piece_local",
        "demande_calcul_delai",
    }
)


def matrice_disponibilite_e4():
    """Retourne la matrice de disponibilite hors ligne / en ligne."""
    return [dict(ligne) for ligne in MATRICE_DISPONIBILITE_HORS_LIGNE_E4]


def creer_entree_journal_local_e4(action, reference_objet="", horodatage_local=None):
    """Construit une entree structuree du journal local informatif."""
    if action not in TYPES_ACTIONS_JOURNAL_LOCAL:
        raise ValueError(f"Action de journal local non autorisee : {action}")
    return {
        "action": action,
        "reference_objet": str(reference_objet or ""),
        "horodatage_local": (
            horodatage_local.isoformat()
            if hasattr(horodatage_local, "isoformat")
            else str(horodatage_local or "")
        ),
        "informatif_seulement": True,
        "source_date_legale": False,
        "delai_calcule": None,
    }


def synchroniser_journal_local_e4(entrees_journal, aujourd_hui=None):
    """Synchronise cote serveur les entrees du journal local."""
    if aujourd_hui is None:
        aujourd_hui = timezone.localdate()

    resultats_sync = []
    for entree in entrees_journal or []:
        action = entree.get("action")
        if action not in TYPES_ACTIONS_JOURNAL_LOCAL:
            raise ValueError(f"Action de journal inconnue : {action}")

        if action != "demande_calcul_delai":
            resultats_sync.append(
                {
                    "action": action,
                    "reference_objet": entree.get("reference_objet", ""),
                    "delai": None,
                    "date_locale_ignoree": "date_limite" in entree,
                }
            )
            continue

        delai_id = entree.get("delai_id")
        date_depart_brute = entree.get("date_depart")
        if date_depart_brute is None:
            date_depart = None
        elif isinstance(date_depart_brute, date):
            date_depart = date_depart_brute
        else:
            date_depart = date.fromisoformat(str(date_depart_brute))

        resultat_delai = calculer_delai(
            date_depart=date_depart,
            delai_id=delai_id,
            aujourd_hui=aujourd_hui,
        )
        resultats_sync.append(
            {
                "action": action,
                "reference_objet": entree.get("reference_objet", ""),
                "delai": resultat_delai,
                "date_locale_ignoree": "date_limite" in entree,
            }
        )

    return {
        "synchronise_le": aujourd_hui.isoformat(),
        "entrees": resultats_sync,
    }
