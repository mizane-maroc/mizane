"""Service deterministe de verification publique QR BO et QR sur documents sortants (lot F, F2)."""

from django.http import JsonResponse

from communs.validateurs import verifier_url_bo_officielle
from corpus.models import ArticleBO
from dossiers.pdf_bundle import obtenir_liste_pieces_ordonnee
from dossiers.services_pacte import (
    _image_qr,
    extraire_reference_bo,
    reference_bo_pour_question,
    url_bo_pdf,
)


def verifier_qr_reference_bo(
    bo_numero="",
    bo_date=None,
    loi_numero="",
    article_numero="",
    url_bo="",
):
    """Verifie publiquement une reference BO et retourne les informations de verification."""
    numero_nettoye = str(bo_numero or "").strip()
    date_obj = bo_date
    loi_nettoyee = str(loi_numero or "").strip()
    article_nettoye = str(article_numero or "").strip()

    article = None
    if numero_nettoye and date_obj is not None:
        if loi_nettoyee and article_nettoye:
            article = ArticleBO.objects.filter(
                bo_numero=numero_nettoye,
                bo_date=date_obj,
                loi_numero=loi_nettoyee,
                article_numero=article_nettoye,
            ).first()
        elif article_nettoye:
            article = ArticleBO.objects.filter(
                bo_numero=numero_nettoye,
                bo_date=date_obj,
                article_numero=article_nettoye,
            ).first()
        else:
            article = ArticleBO.objects.filter(
                bo_numero=numero_nettoye,
                bo_date=date_obj,
            ).first()

    if article is not None:
        if not loi_nettoyee:
            loi_nettoyee = article.loi_numero
        if not article_nettoye:
            article_nettoye = article.article_numero

    url_cible = str(url_bo or "").strip()
    if not url_cible and numero_nettoye and date_obj is not None:
        url_cible = url_bo_pdf(numero_nettoye, date_obj.year)

    url_valide = False
    if url_cible:
        try:
            verifier_url_bo_officielle(url_cible)
            url_valide = True
        except Exception:
            url_valide = False

    reference_complete = bool(numero_nettoye and date_obj is not None and url_valide)
    qr_buffer = _image_qr(url_cible) if reference_complete else None

    return {
        "valide": reference_complete,
        "bo_numero": numero_nettoye or None,
        "bo_date": date_obj.isoformat() if date_obj is not None else None,
        "loi_numero": loi_nettoyee or None,
        "article_numero": article_nettoye or None,
        "statut_article": article.statut if article is not None else None,
        "date_verification": (
            article.date_verification.isoformat()
            if article is not None and article.date_verification is not None
            else None
        ),
        "url_bo": url_cible if url_valide else None,
        "qr_png_octets": qr_buffer.getvalue() if qr_buffer is not None else None,
        "motif_refus": (
            None
            if reference_complete
            else "Reference BO incomplete (numero et date requis) ou URL BO non valide."
        ),
    }


def vue_publique_verification_qr_bo(request):
    """Point d'entree public de verification d'un QR code ou d'une reference BO."""
    bo_numero = (request.GET.get("bo_numero") or "").strip()
    date_str = (request.GET.get("bo_date") or "").strip()
    loi_numero = (request.GET.get("loi_numero") or "").strip()
    article_numero = (request.GET.get("article_numero") or "").strip()
    url_bo = (request.GET.get("url_bo") or "").strip()

    date_parsed = None
    if date_str:
        extrait = extraire_reference_bo(date_str)
        if extrait is not None:
            _, date_parsed = extrait
        else:
            from datetime import date

            try:
                date_parsed = date.fromisoformat(date_str)
            except ValueError:
                return JsonResponse(
                    {"erreur": "Format de date BO invalide."},
                    status=400,
                )

    resultat = verifier_qr_reference_bo(
        bo_numero=bo_numero,
        bo_date=date_parsed,
        loi_numero=loi_numero,
        article_numero=article_numero,
        url_bo=url_bo,
    )
    payload = {k: v for k, v in resultat.items() if k != "qr_png_octets"}
    payload["qr_disponible"] = resultat["qr_png_octets"] is not None
    statut_http = 200 if resultat["valide"] else 400
    return JsonResponse(payload, status=statut_http)


def construire_qr_document_sortant(
    type_document,
    question=None,
    dossier=None,
    bo_numero="",
    bo_date=None,
    url_bo="",
):
    """Genere les informations et l'image QR pour un document sortant (pacte, bordereau, bundle)."""
    doc_type = str(type_document or "").strip().lower()
    if doc_type not in ("pacte", "bordereau", "bundle", "document"):
        raise ValueError("Type de document sortant non pris en charge.")

    num_effectif = str(bo_numero or "").strip()
    date_effective = bo_date
    url_effective = str(url_bo or "").strip()
    metadata = {"type_document": doc_type}

    if question is not None and (not num_effectif or date_effective is None):
        ref = reference_bo_pour_question(question)
        if ref is not None:
            num_effectif = num_effectif or str(ref["bo_numero"])
            date_effective = date_effective or ref["bo_date"]
            metadata["loi_numero"] = ref["article"].loi_numero
            metadata["article_numero"] = ref["article"].article_numero

    if dossier is not None:
        liste_pieces = obtenir_liste_pieces_ordonnee(dossier)
        metadata["dossier_id"] = dossier.id
        metadata["total_pieces"] = len(liste_pieces)
        if not num_effectif or date_effective is None:
            for item in liste_pieces:
                piece = item["piece_obj"]
                extrait = extraire_reference_bo(
                    " ".join(filter(None, [piece.nom_fichier, piece.nature]))
                )
                if extrait is not None:
                    num_effectif = num_effectif or extrait[0]
                    date_effective = date_effective or extrait[1]
                    break

    verification = verifier_qr_reference_bo(
        bo_numero=num_effectif,
        bo_date=date_effective,
        loi_numero=metadata.get("loi_numero", ""),
        article_numero=metadata.get("article_numero", ""),
        url_bo=url_effective,
    )

    if not verification["valide"]:
        return {
            "valide": False,
            "type_document": doc_type,
            "url_bo": None,
            "qr_png_octets": None,
            "metadata": metadata,
            "motif_refus": verification["motif_refus"],
        }

    return {
        "valide": True,
        "type_document": doc_type,
        "bo_numero": verification["bo_numero"],
        "bo_date": verification["bo_date"],
        "url_bo": verification["url_bo"],
        "qr_png_octets": verification["qr_png_octets"],
        "metadata": metadata,
        "motif_refus": None,
    }
