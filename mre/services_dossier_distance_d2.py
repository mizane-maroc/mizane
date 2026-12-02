"""Service deterministe du parcours Dossier pret a distance par theme MRE (lot D, D2)."""

from coffre.constantes import (
    FORMATS_ACCEPTES,
    NOMBRE_MAX_PIECES,
    TAILLE_MAX_OCTETS,
)
from parcours.models import Parcours

LIBELLE_DEPOT_MAHAKIM_D2 = (
    "Mizane prepare le dossier, le depot sur Mahakim reste fait par l'avocat "
    "avec ses propres identifiants."
)

THEMES_MRE_D2 = {
    "immobilier": {
        "code": "immobilier",
        "etapes_f3": [
            "Verifier la situation fonciere ou le titre de propriete",
            "Rassembler les justificatifs d'identite et de residence du MRE",
            "Preparer les pieces de la transaction ou du litige immobilier",
        ],
        "pieces_recommandees": [
            "Piece d'identite (CIN ou passeport)",
            "Justificatif de residence a l'etranger",
            "Titre foncier, certificat de propriete ou contrat",
        ],
        "cible_f8": "transmission_f8_immobilier",
    },
    "famille_divorce": {
        "code": "famille_divorce",
        "etapes_f3": [
            "Identifier la situation familiale et les actes concernes",
            "Rassembler les actes d'etat civil et justificatifs utiles",
            "Organiser les pieces pour l'examen juridique",
        ],
        "pieces_recommandees": [
            "Acte de mariage ou justificatif familial",
            "Extraits d'etat civil concernes",
            "Piece d'identite (CIN ou passeport)",
        ],
        "cible_f8": "transmission_f8_famille_divorce",
    },
    "procuration": {
        "code": "procuration",
        "etapes_f3": [
            "Definir le perimetre exact de la procuration",
            "Verifier les modalites consulaires ou notariales applicables",
            "Rassembler les pieces d'identite du mandant et du mandataire",
        ],
        "pieces_recommandees": [
            "Piece d'identite du mandant (MRE)",
            "Informations d'identification du mandataire",
            "Justificatif de residence a l'etranger",
        ],
        "cible_f8": "transmission_f8_procuration",
    },
}


def _normaliser_theme_d2(theme):
    """Normalise le theme vers immobilier, famille_divorce ou procuration."""
    valeur = str(theme or "").strip().lower().replace("-", "_").replace(" ", "_")
    if valeur in ("famille", "divorce", "famille_et_divorce", "famille_divorce"):
        return "famille_divorce"
    if valeur in THEMES_MRE_D2:
        return valeur
    raise ValueError(
        "Theme MRE invalide. Themes acceptes : immobilier, famille_divorce, procuration."
    )


def _lister_pieces_coffre(coffre):
    """Extrait la liste des pieces disponibles dans le coffre lie si present."""
    if coffre is None:
        return []
    for nom_relation in ("pieces", "documents", "fichiers", "elements"):
        mgr = getattr(coffre, nom_relation, None)
        if mgr is not None and hasattr(mgr, "all"):
            try:
                return [str(item) for item in mgr.all()]
            except Exception:
                return []
    return []


def construire_parcours_dossier_distance(
    theme,
    parcours=None,
    coffre=None,
):
    """Assemble un dossier pret a distance pour un theme MRE (coffre, F3, renvoi F8)."""
    theme_norm = _normaliser_theme_d2(theme)
    config_theme = THEMES_MRE_D2[theme_norm]

    etapes_cochees = []
    pieces_cochees = []
    parcours_id = None

    if parcours is not None and isinstance(parcours, Parcours):
        parcours_id = parcours.id
        if isinstance(parcours.etapes_cochees, list):
            etapes_cochees = [str(e) for e in parcours.etapes_cochees]
        if isinstance(parcours.pieces_cochees, list):
            pieces_cochees = [str(p) for p in parcours.pieces_cochees]

    pieces_coffre = _lister_pieces_coffre(coffre)
    pieces_assemblees = sorted(
        set(pieces_cochees) | set(pieces_coffre)
    )

    total_etapes_f3 = len(config_theme["etapes_f3"])
    nb_etapes_validees = len(
        [e for e in config_theme["etapes_f3"] if e in etapes_cochees]
    )

    return {
        "theme": theme_norm,
        "parcours_id": parcours_id,
        "checklist_f3": {
            "etapes": list(config_theme["etapes_f3"]),
            "etapes_cochees": etapes_cochees,
            "etapes_validees": nb_etapes_validees,
            "total_etapes": total_etapes_f3,
        },
        "coffre": {
            "lie": coffre is not None,
            "pieces_coffre": pieces_coffre,
            "pieces_cochees": pieces_cochees,
            "pieces_assemblees": pieces_assemblees,
            "limites": {
                "taille_max_octets": TAILLE_MAX_OCTETS,
                "max_pieces": NOMBRE_MAX_PIECES,
                "formats_autorises": list(FORMATS_ACCEPTES),
            },
        },
        "renvoi_f8": {
            "cible": config_theme["cible_f8"],
            "pret_pour_f8": nb_etapes_validees == total_etapes_f3,
            "depot_mahakim_par_mizane": False,
            "commission_dh": 0,
        },
        "libelle_mahakim": LIBELLE_DEPOT_MAHAKIM_D2,
    }
