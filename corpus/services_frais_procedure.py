"""Simulateur deterministe de frais de procedure base sur le BO (lot B, B1)."""

from decimal import Decimal

from communs.constantes import (
    ARTICLE_ABROGE,
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
)
from corpus.models import ArticleBO

LANGUES_SUPPORTEES = (LANGUE_FR, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN)

LIBELLES_ESTIMATION = {
    LANGUE_FR: "estimation",
    LANGUE_AR: "تقدير",
    LANGUE_DARIJA: "estimation",
    LANGUE_EN: "estimate",
}


def _normaliser_langue_b1(langue):
    """Normalise le code langue vers fr, ar, dar ou en avec repli sur fr."""
    code = (langue or "").strip().lower()
    if code in ("darija", "dar"):
        return LANGUE_DARIJA
    if code in LANGUES_SUPPORTEES:
        return code
    return LANGUE_FR


def _article_bo_verifie(reference_bo):
    """Retourne un ArticleBO verifie non abroge correspondant a la reference, ou None."""
    if not isinstance(reference_bo, dict):
        return None
    loi_numero = (reference_bo.get("loi_numero") or "").strip()
    article_numero = (reference_bo.get("article_numero") or "").strip()
    bo_numero = (reference_bo.get("bo_numero") or "").strip()

    if not loi_numero or not article_numero or not bo_numero:
        return None

    article = (
        ArticleBO.objects.filter(
            loi_numero=loi_numero,
            article_numero=article_numero,
        )
        .exclude(bo_numero="")
        .exclude(statut=ARTICLE_ABROGE)
        .first()
    )
    if article is None:
        return None

    bo_effectif = (article.bo_numero or "").strip()
    if not bo_effectif or bo_effectif != bo_numero:
        return None

    return article


def simuler_frais_procedure(etapes_config, langue=LANGUE_FR):
    """Calcule une estimation deterministe des frais par etape a partir de references BO verifiees.

    Chaque element de etapes_config est un dict contenant :
    - code_etape : str
    - libelles_i18n : dict (cles fr, ar, dar, en)
    - pieces : list[str]
    - montant_dh : int | float | str | Decimal
    - reference_bo : dict (loi_numero, article_numero, bo_numero)
    """
    langue_norm = _normaliser_langue_b1(langue)
    etapes_retenues = []
    etapes_ignorees = []
    total_dh = Decimal("0.00")

    for element in etapes_config or []:
        if not isinstance(element, dict):
            continue

        ref_bo = element.get("reference_bo")
        article = _article_bo_verifie(ref_bo)
        if article is None:
            etapes_ignorees.append(element.get("code_etape") or "")
            continue

        montant_brut = element.get("montant_dh")
        try:
            montant = Decimal(str(montant_brut)).quantize(Decimal("0.01"))
        except Exception:
            etapes_ignorees.append(element.get("code_etape") or "")
            continue

        if montant < Decimal("0.00"):
            etapes_ignorees.append(element.get("code_etape") or "")
            continue

        libelles = element.get("libelles_i18n") if isinstance(
            element.get("libelles_i18n"), dict
        ) else {}
        libelle_etape = (
            libelles.get(langue_norm)
            or libelles.get(LANGUE_FR)
            or element.get("code_etape")
            or ""
        )

        pieces_brutes = element.get("pieces")
        pieces = [str(p) for p in pieces_brutes] if isinstance(pieces_brutes, list) else []

        total_dh += montant
        etapes_retenues.append(
            {
                "code_etape": element.get("code_etape") or "",
                "libelle": libelle_etape,
                "pieces": pieces,
                "montant_dh": f"{montant:.2f}",
                "etiquette": LIBELLES_ESTIMATION[langue_norm],
                "reference_bo": {
                    "loi_numero": article.loi_numero,
                    "loi_nom": article.loi_nom,
                    "article_numero": article.article_numero,
                    "bo_numero": article.bo_numero,
                    "bo_date": article.bo_date.isoformat() if article.bo_date else None,
                    "bo_page": article.bo_page,
                },
            }
        )

    return {
        "langue": langue_norm,
        "etiquette": LIBELLES_ESTIMATION[langue_norm],
        "prediction_resultat": False,
        "total_estime_dh": f"{total_dh:.2f}",
        "etapes": etapes_retenues,
        "etapes_sans_reference_verifiee": etapes_ignorees,
    }
