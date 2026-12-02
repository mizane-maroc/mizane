"""Module de correspondance deterministe entre types de situation
et categories de pieces attendues pour le Passeport de preuves.

Sources :
- parcours/services.py (contenu_parcours / points_controle, points 4 et 5)
- corpus/catalogue_frais_procedure.py (ETAPES_CATALOGUE_FRAIS, champ pieces)

Regle stricte :
Les etapes du catalogue B1 dont le champ "pieces" est vide ne fabriquent
aucune categorie attendue (pas de statut Manquante sans categorie attendue).
"""

STATUT_PRESENTE = "Presente"
STATUT_A_VERIFIER_OU_A_COMPLETER = "A verifier ou A completer"
STATUT_MANQUANTE = "Manquante"

STATUTS_FIXES = (
    STATUT_PRESENTE,
    STATUT_A_VERIFIER_OU_A_COMPLETER,
    STATUT_MANQUANTE,
)

# Correspondance type de situation -> cles de controle issues de points_controle
# et codes d'etape du catalogue B1 dont la liste "pieces" est non vide.
CORRESPONDANCE_SITUATIONS = {
    "litige_civil_general": {
        "libelles_i18n": {
            "fr": "Situation civile et procedure generale",
            "ar": "وضعية مدنية ومسطرة عامة",
            "dar": "وضعية مدنية ومسطرة عامة",
            "en": "Civil situation and general procedure",
        },
        "cles_points_controle": ["e0", "p0", "p1"],
        "codes_etapes_b1": ["depot_revision_premiere_instance"],
    },
    "recours_revision_et_cassation": {
        "libelles_i18n": {
            "fr": "Recours en revision et consignation de procedure",
            "ar": "طلب المراجعة والإيداع الإجرائي",
            "dar": "طلب المراجعة والإيداع الإجرائي",
            "en": "Review application and procedural deposit",
        },
        "cles_points_controle": ["p0", "p2"],
        "codes_etapes_b1": ["depot_revision_premiere_instance"],
    },
    "situation_mre_dossier": {
        "libelles_i18n": {
            "fr": "Constitution de dossier factuel MRE",
            "ar": "إعداد الملف الوقائعي للمغاربة المقيمين بالخارج",
            "dar": "إعداد الملف الوقائعي للمغاربة المقيمين بالخارج",
            "en": "MRE factual case file preparation",
        },
        "cles_points_controle": ["e0", "p0"],
        "codes_etapes_b1": [],
    },
}


def extraire_categories_attendues(
    type_situation,
    controles_f10=None,
    etapes_catalogue_b1=None,
    langue="fr",
):
    """Retourne la liste ordonnee et dedoublonnee des categories attendues
    pour un type de situation donne, sans fabrication pour les etapes B1 vides.

    Chaque entree contient :
    - code_categorie : identifiant stable
    - libelle : libelle documentaire en langage clair
    - source_origine : "point_controle_f10" ou "catalogue_b1"
    - reference_origine : cle (ex. "p0") ou code_etape B1
    """
    config = CORRESPONDANCE_SITUATIONS.get(type_situation)
    if not config:
        return []

    controles_par_cle = {
        item["cle"]: item for item in (controles_f10 or []) if item.get("cle")
    }
    etapes_par_code = {
        etape["code_etape"]: etape
        for etape in (etapes_catalogue_b1 or [])
        if etape.get("code_etape")
    }

    categories = []
    cles_vues = set()

    # 1. Points de controle issus des points 4 et 5 du corpus
    for cle in config.get("cles_points_controle", []):
        ctrl = controles_par_cle.get(cle)
        if not ctrl:
            continue
        texte = (ctrl.get("texte") or "").strip()
        if not texte:
            continue
        code_cat = f"f10:{cle}"
        if code_cat in cles_vues:
            continue
        cles_vues.add(code_cat)
        categories.append(
            {
                "code_categorie": code_cat,
                "libelle": texte,
                "source_origine": "point_controle_f10",
                "reference_origine": cle,
            }
        )

    # 2. Categories issues du champ "pieces" des etapes du catalogue B1
    # Une etape B1 dont "pieces" est vide ne produit aucune categorie.
    for code_etape in config.get("codes_etapes_b1", []):
        etape = etapes_par_code.get(code_etape)
        if not etape:
            continue
        pieces_etape = etape.get("pieces") or []
        if not pieces_etape:
            continue
        libelles_etape = etape.get("libelles_i18n") or {}
        prefixe_etape = (
            libelles_etape.get(langue)
            or libelles_etape.get("fr")
            or code_etape
        )
        for idx, piece_item in enumerate(pieces_etape):
            if isinstance(piece_item, dict):
                nom_piece = (
                    piece_item.get("libelle")
                    or piece_item.get("nom")
                    or piece_item.get("code")
                    or ""
                ).strip()
            else:
                nom_piece = str(piece_item or "").strip()
            if not nom_piece:
                continue
            code_cat = f"b1:{code_etape}:{idx}"
            if code_cat in cles_vues:
                continue
            cles_vues.add(code_cat)
            categories.append(
                {
                    "code_categorie": code_cat,
                    "libelle": f"{nom_piece} ({prefixe_etape})",
                    "source_origine": "catalogue_b1",
                    "reference_origine": code_etape,
                }
            )

    return categories
