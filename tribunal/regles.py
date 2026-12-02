"""Regles de competence du GPS tribunal (deterministe).

Chaque regle vient du corpus verifie (domaine Tribunal, phase0) ou
de la maquette, avec sa reference exacte. Aucune regle n'est
inventee. Le module ne contient aucune adresse de tribunal : les
adresses vivent uniquement en base, via le modele Tribunal.

Sources utilisees :
- corpus Tribunal Q1 : loi 38-15, art. 1er (organisation judiciaire,
  tribunal de premiere instance, tribunal de droit commun) ;
- corpus Tribunal Q2 : loi 58-25, art. 66 (tribunal du domicile du
  defendeur), art. 67 (exceptions selon la matiere), art. 70
  (matiere commerciale), art. 71 (matiere administrative : tribunal
  du domicile du demandeur) ; loi 38-15, art. 2 (carte judiciaire
  fixee par decret) ;
- corpus Tribunal, section 2 : loi 42-10, art. 10 et loi 58-25,
  art. 328 a 334 (justice de proximite, jusqu'a 5 000 DH) ; loi
  58-25, art. 30 (tribunal de premiere instance, premier et dernier
  ressort jusqu'a 10 000 DH), art. 31 et 35 (affaires commerciales
  jusqu'a 80 000 DH devant le tribunal de premiere instance s'il
  n'y a pas de tribunal de commerce dans son ressort), art. 204
  (appel, 30 jours), art. 233 (injonction de payer, 5 000 DH) ;
- maquette, ecran GPS tribunal : loi 67-12, art. 71 (tribunal de
  premiere instance du lieu du local pour le bail).
"""
from tribunal.models import Tribunal

NATURE_PARTICULIER = "particulier"
NATURE_COMMERCIAL = "commercial"
NATURE_ADMINISTRATIF = "administratif"
NATURE_BAIL = "bail"
NATURE_FAMILLE = "famille"
NATURE_TRAVAIL = "travail"

NATURES = [
    (NATURE_PARTICULIER, "Litige entre particuliers (civil)"),
    (NATURE_COMMERCIAL, "Litige commercial"),
    (NATURE_ADMINISTRATIF, "Litige contre l'administration"),
    (NATURE_BAIL, "Bail : loyer, caution, expulsion du local"),
    (NATURE_FAMILLE, "Famille"),
    (NATURE_TRAVAIL, "Travail"),
]

SEUIL_PROXIMITE_DH = 5000
SEUIL_TPI_DERNIER_RESSORT_DH = 10000
SEUIL_TPI_COMMERCIAL_DH = 80000
SEUIL_INJONCTION_PAYER_DH = 5000
DELAI_APPEL_JOURS = 30

RAPPEL_TERRITORIAL = (
    "En regle generale, on saisit le tribunal du lieu ou habite la "
    "personne contre qui on agit (loi 58-25, art. 66). Des exceptions "
    "existent selon la matiere (loi 58-25, art. 67)."
)
RAPPEL_APPEL = (
    "Appel : 30 jours (loi 58-25, art. 204)."
)


def tribunal_competent(nature, montant_dh=None, ville=None):
    """Determine le tribunal competent pour une situation donnee.

    Entrees : nature (une des NATURES), montant du litige en DH
    (optionnel), ville (optionnelle). Sortie : dictionnaire avec le
    type de tribunal, la regle, la reference exacte, les rappels et,
    si la base en contient un pour ce type et cette ville, le
    tribunal correspondant. Sans tribunal en base, le champ
    ``tribunal`` vaut None : l'ecran affiche alors la donnee comme
    manquante, jamais une adresse inventee.
    """
    if nature not in dict(NATURES):
        return {
            "nature": nature,
            "type_tribunal": None,
            "type_tribunal_libelle": None,
            "regle": None,
            "reference": None,
            "notes": [],
            "rappels": [RAPPEL_TERRITORIAL, RAPPEL_APPEL],
            "tribunal": None,
            "ville": ville or "",
            "erreur": "Nature de litige inconnue.",
        }

    notes = []
    if (
        nature == NATURE_PARTICULIER
        and montant_dh is not None
        and montant_dh <= SEUIL_PROXIMITE_DH
    ):
        type_tribunal = Tribunal.TYPE_PROXIMITE
        regle = (
            "Actions personnelles et mobilieres jusqu'a 5 000 DH : "
            "section de justice de proximite."
        )
        reference = "Loi 42-10, art. 10 ; loi 58-25, art. 328 a 334"
        notes.append(
            "Hors famille, immobilier, social et expulsions "
            "(loi 42-10, art. 10)."
        )
    elif nature == NATURE_COMMERCIAL:
        type_tribunal = Tribunal.TYPE_COMMERCE
        regle = "Un litige commercial va au tribunal de commerce."
        reference = "Loi 38-15, art. 1er ; loi 58-25, art. 70"
        notes.append(
            "S'il n'y a pas de tribunal de commerce dans le ressort, "
            "le tribunal de premiere instance connait des affaires "
            "commerciales jusqu'a 80 000 DH "
            "(loi 58-25, art. 31 et 35)."
        )
    elif nature == NATURE_ADMINISTRATIF:
        type_tribunal = Tribunal.TYPE_ADMINISTRATIF
        regle = (
            "Un litige contre l'administration va au tribunal "
            "administratif, celui du domicile du demandeur."
        )
        reference = "Loi 38-15, art. 1er ; loi 58-25, art. 71"
    elif nature == NATURE_BAIL:
        type_tribunal = Tribunal.TYPE_TPI
        regle = (
            "Tribunal de premiere instance du lieu du local."
        )
        reference = "Loi 67-12, art. 71"
    else:
        type_tribunal = Tribunal.TYPE_TPI
        regle = (
            "Le tribunal de premiere instance est le tribunal de "
            "droit commun : il connait de toutes les affaires qui "
            "ne sont pas donnees expressement a une autre "
            "juridiction."
        )
        reference = "Loi 38-15, art. 1er"
        if montant_dh is not None and montant_dh <= SEUIL_TPI_DERNIER_RESSORT_DH:
            notes.append(
                "Le tribunal de premiere instance juge en premier "
                "et dernier ressort jusqu'a 10 000 DH "
                "(loi 58-25, art. 30)."
            )

    tribunal = None
    if ville:
        tribunal = (
            Tribunal.objects.filter(
                type_tribunal=type_tribunal, ville__iexact=ville.strip()
            )
            .order_by("ville")
            .first()
        )

    return {
        "nature": nature,
        "type_tribunal": type_tribunal,
        "type_tribunal_libelle": dict(Tribunal.TYPES)[type_tribunal],
        "regle": regle,
        "reference": reference,
        "notes": notes,
        "rappels": [RAPPEL_TERRITORIAL, RAPPEL_APPEL],
        "tribunal": tribunal,
        "ville": ville or "",
        "erreur": None,
    }
