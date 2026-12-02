"""API paiements (lot 5, section 4.13) : initier un paiement,
confirmer un paiement (back-office, confirmation manuelle),
utiliser un bon prepaye.

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. La confirmation est reservee
aux administrateurs : c'est une confirmation manuelle, journalisee
comme non verifiee, en attendant le webhook agregateur (apres la
creation de la societe).
"""
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from communs.constantes import (
    MOYEN_MOBILE_MONEY,
    PAIEMENT_CONFIRME,
    PAIEMENT_EN_ATTENTE,
    ROLE_ADMIN,
)
from comptes.jeton_api import jeton_api_requis
from paiements.models import Paiement
from paiements.services import (
    confirmer_paiement,
    initier_paiement,
    utiliser_bon_prepaye,
)
from paiements.services_mobile_money import (
    generer_lien_paiement_mobile_money,
    generer_qr_svg,
)
from paiements.services_recu import assurer_recu
from paiements.services_webhook import traiter_confirmation_webhook


def _corps_json(request):
    """Corps JSON de la requete, ou (None, reponse 400)."""
    try:
        return json.loads(request.body or b"{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse(
            {"erreur": "Corps JSON invalide."}, status=400
        )


def _est_admin(request):
    """Vrai si l'utilisateur du jeton est administrateur."""
    return getattr(request.user, "role", None) == ROLE_ADMIN


@csrf_exempt
@jeton_api_requis
@require_POST
def api_initier_paiement(request):
    """POST JSON : {"type_abonnement": "citoyen_mensuel",
    "moyen": "especes"}.

    Cree un abonnement en attente et son paiement pour
    l'utilisateur du jeton. Formule pro reservee aux avocats avec
    justificatif verifie. Un abonnement actif existant refuse.
    Le moyen bon_prepaye passe par l'endpoint dedie."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    resultat = initier_paiement(
        request.user,
        donnees.get("type_abonnement", ""),
        donnees.get("moyen", ""),
    )
    if resultat["statut"] == "ERREUR":
        return JsonResponse(
            {"erreur": resultat["message"]}, status=400
        )
    return JsonResponse(resultat, status=201)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_confirmer_paiement(request):
    """POST JSON : {"paiement_id": 1,
    "reference_aggregateur": "CASHPLUS_998877"}.

    Reserve aux administrateurs (confirmation manuelle du
    back-office). Reference agregateur obligatoire et non vide.
    Code especes expire : 400 avec le statut CODE_EXPIRE."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    if not _est_admin(request):
        return JsonResponse(
            {"erreur": "Reserve aux administrateurs."}, status=403
        )
    paiement = Paiement.objects.filter(
        pk=donnees.get("paiement_id")
    ).first()
    if paiement is None:
        return JsonResponse(
            {"erreur": "Paiement introuvable."}, status=404
        )
    resultat = confirmer_paiement(
        paiement,
        donnees.get("reference_aggregateur", ""),
        confirme_par=request.user,
    )
    if resultat["statut"] == "ERREUR":
        return JsonResponse(
            {"erreur": resultat["message"]}, status=400
        )
    if resultat["statut"] == "CODE_EXPIRE":
        return JsonResponse(resultat, status=400)
    return JsonResponse(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_utiliser_bon(request):
    """POST JSON : {"code_secret": "MIZANE2027"}.

    Active la formule cible du bon pour l'utilisateur du jeton,
    une seule fois. Un bon deja utilise ou une formule non
    autorisee pour ce compte refuse, sans consommer le bon."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    resultat = utiliser_bon_prepaye(
        request.user, donnees.get("code_secret", "")
    )
    if resultat["statut"] in ("ERREUR", "REFUSE"):
        return JsonResponse(
            {"erreur": resultat["message"]}, status=400
        )
    return JsonResponse(resultat)


def _reponse_webhook(request, canal, nom_secret):
    """Traite un webhook : secret lu dans les settings, signature
    dans l'en-tete X-Signature, corps brut tel quel."""
    secret = getattr(settings, nom_secret, "")
    resultat = traiter_confirmation_webhook(
        canal=canal,
        corps_brut=request.body,
        signature=request.headers.get("X-Signature", ""),
        secret=secret,
    )
    return JsonResponse(
        {"code": resultat.code}, status=resultat.http_status
    )


@csrf_exempt
@require_POST
def api_webhook_cmi(request):
    """Webhook CMI : confirmation signee par l'agregateur, sans
    authentification par jeton. Le secret vient des settings."""
    return _reponse_webhook(request, "cmi", "MIZANE_CMI_SECRET")


@csrf_exempt
@require_POST
def api_webhook_mobile_money(request):
    """Webhook Mobile Money : meme schema que le webhook CMI,
    avec le secret Mobile Money."""
    return _reponse_webhook(
        request, "mobile_money", "MIZANE_MOBILE_MONEY_SECRET"
    )


@login_required
@require_GET
def telecharger_recu_pdf(request, paiement_id):
    """GET : telecharge le recu PDF du paiement, proprietaire
    seulement, paiement confirme seulement. Regenere le PDF si
    le fichier manque."""
    paiement = Paiement.objects.filter(
        pk=paiement_id, utilisateur=request.user
    ).first()
    if paiement is None or paiement.statut != PAIEMENT_CONFIRME:
        raise Http404("Recu introuvable.")
    recu = assurer_recu(paiement)
    return FileResponse(
        recu.pdf.open("rb"),
        content_type="application/pdf",
        filename=recu.numero + ".pdf",
    )


def _paiement_mobile_money(request, paiement_id):
    """Paiement Mobile Money en attente du proprietaire du jeton,
    ou une reponse d'erreur JSON."""
    paiement = Paiement.objects.filter(
        pk=paiement_id, utilisateur=request.user
    ).first()
    if paiement is None:
        return JsonResponse(
            {"erreur": "Paiement introuvable."}, status=404
        )
    if paiement.moyen != MOYEN_MOBILE_MONEY:
        return JsonResponse(
            {"erreur": "Ce paiement n'est pas un paiement "
            "Mobile Money."},
            status=400,
        )
    if paiement.statut != PAIEMENT_EN_ATTENTE:
        return JsonResponse(
            {"erreur": "Ce paiement n'est plus en attente."},
            status=400,
        )
    return paiement


@csrf_exempt
@jeton_api_requis
@require_GET
def api_mobile_money_lien(request, paiement_id):
    """GET : lien de paiement Mobile Money et URL du QR SVG,
    proprietaire seulement, paiement en attente."""
    paiement = _paiement_mobile_money(request, paiement_id)
    if isinstance(paiement, JsonResponse):
        return paiement
    lien = generer_lien_paiement_mobile_money(paiement)
    return JsonResponse(
        {
            "paiement_id": paiement.id,
            "montant_dh": float(paiement.montant),
            "lien_paiement": lien,
            "qr_svg_url": reverse(
                "paiements:mobile_money_qr", args=[paiement.id]
            ),
        }
    )


@csrf_exempt
@jeton_api_requis
@require_GET
def api_mobile_money_qr(request, paiement_id):
    """GET : QR code SVG du lien de paiement Mobile Money,
    proprietaire seulement, paiement en attente."""
    paiement = _paiement_mobile_money(request, paiement_id)
    if isinstance(paiement, JsonResponse):
        return paiement
    lien = generer_lien_paiement_mobile_money(paiement)
    return HttpResponse(
        generer_qr_svg(lien), content_type="image/svg+xml"
    )


def _formules_checkout(utilisateur):
    """Formules proposables au checkout selon le role connecte."""
    from paiements.models import Abonnement

    formules = []
    for type_abonnement, libelle in Abonnement.TYPES:
        pro = type_abonnement.startswith("pro_")
        if getattr(utilisateur, "role", "") == "avocat" and not pro:
            continue
        if getattr(utilisateur, "role", "") == "citoyen" and pro:
            continue
        montant = Abonnement(
            type_abonnement=type_abonnement
        ).montant_reference()
        formules.append(
            {
                "type": type_abonnement,
                "libelle": libelle,
                "montant": montant,
                "pro": pro,
            }
        )
    return formules


@login_required
def page_checkout(request):
    """Page HTML de paiement : recapitulatif puis creation du
    paiement en attente. Aucun paiement confirme n'est simule."""
    formules = _formules_checkout(request.user)
    type_choisi = (
        request.POST.get("type_abonnement")
        or request.GET.get("type_abonnement")
        or (formules[0]["type"] if formules else "")
    )
    formule_choisie = next(
        (f for f in formules if f["type"] == type_choisi),
        formules[0] if formules else None,
    )
    erreur = ""
    if request.method == "POST":
        resultat = initier_paiement(
            request.user,
            type_choisi,
            request.POST.get("moyen") or "especes",
        )
        if resultat.get("statut") == "ERREUR":
            erreur = resultat.get("message") or "Paiement refuse."
        else:
            return redirect(
                "paiements:page_confirmation",
                paiement_id=resultat["paiement_id"],
            )
    return render(
        request,
        "paiements/checkout.html",
        {
            "formules": formules,
            "formule_choisie": formule_choisie,
            "type_choisi": type_choisi,
            "erreur": erreur,
        },
    )


@login_required
@require_GET
def page_confirmation(request, paiement_id):
    """Page de confirmation : statut reel du paiement et lien
    direct vers le recu PDF seulement si le paiement est
    confirme."""
    paiement = get_object_or_404(
        Paiement, pk=paiement_id, utilisateur=request.user
    )
    recu_url = ""
    if paiement.statut == PAIEMENT_CONFIRME:
        recu_url = reverse(
            "paiements:recu_paiement_pdf", args=[paiement.id]
        )
    return render(
        request,
        "paiements/confirmation.html",
        {"paiement": paiement, "recu_url": recu_url},
    )


@login_required
@require_GET
def page_echec(request):
    """Page d echec ou d annulation, reliee a l abonnement."""
    return render(request, "paiements/echec.html", {})
