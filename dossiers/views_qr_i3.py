"""Vue publique HTML de verification du QR code BO (lot I, I3)."""

import base64
from datetime import date

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_GET

from communs.constantes import LANGUES, LANGUE_FR
from dossiers.services_pacte import extraire_reference_bo
from dossiers.services_qr_documents_f2 import verifier_qr_reference_bo


def _texte_ui_i3():
    """Libelles simples en francais pour la page publique de verification QR."""
    return {
        "titre": "Verification QR code BO (F2)",
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


def _parser_date_bo(date_str):
    """Parse une date ISO AAAA-MM-JJ ou une mention de date BO en objet date."""
    texte = str(date_str or "").strip()
    if not texte:
        return None, None
    extrait = extraire_reference_bo(texte)
    if extrait is not None:
        return extrait[1], None
    try:
        return date.fromisoformat(texte), None
    except ValueError:
        return None, "Format de date BO invalide (attendu : AAAA-MM-JJ)."


@require_GET
def page_publique_qr_bo(request):
    """Page publique HTML de verification d'une reference BO / QR code (sans identite ni dossier)."""
    langue = (request.GET.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )

    bo_numero = (request.GET.get("bo_numero") or "").strip()
    bo_date_str = (request.GET.get("bo_date") or "").strip()
    loi_numero = (request.GET.get("loi_numero") or "").strip()
    article_numero = (request.GET.get("article_numero") or "").strip()
    url_bo = (request.GET.get("url_bo") or "").strip()

    a_recherche = any(
        bool(val)
        for val in (bo_numero, bo_date_str, loi_numero, article_numero, url_bo)
    )

    erreur_date = None
    resultat = None
    qr_image_base64 = None

    if a_recherche:
        date_parsed, erreur_date = _parser_date_bo(bo_date_str)
        if erreur_date is None:
            resultat = verifier_qr_reference_bo(
                bo_numero=bo_numero,
                bo_date=date_parsed,
                loi_numero=loi_numero,
                article_numero=article_numero,
                url_bo=url_bo,
            )
            if resultat.get("qr_png_octets"):
                qr_image_base64 = base64.b64encode(
                    resultat["qr_png_octets"]
                ).decode("ascii")

    contexte = {
        "t": _texte_ui_i3(),
        "langue": langue,
        "langues": LANGUES,
        "avertissement": avertissement,
        "a_recherche": a_recherche,
        "erreur_date": erreur_date,
        "bo_numero": bo_numero,
        "bo_date": bo_date_str,
        "loi_numero": loi_numero,
        "article_numero": article_numero,
        "url_bo": url_bo,
        "resultat": resultat,
        "qr_image_base64": qr_image_base64,
    }
    return render(request, "dossiers/verification_qr_public.html", contexte)
