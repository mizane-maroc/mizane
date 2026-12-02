"""API F8 : transmission, consultation, acceptation et refus d'un
dossier (lot 4, section 4.7 du cahier des charges).

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. Les routes sont a cabler dans
dossiers/urls.py (voir le rapport d'integration du lot 4).
"""
import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from comptes.jeton_api import jeton_api_requis
from dossiers.models import DossierF8
from dossiers.services_f8 import (
    accepter_dossier_f8,
    presenter_dossier_pour_avocat,
    refuser_dossier_f8,
    transmettre_dossier_f8,
)


def _dossier_ou_rien(dossier_id):
    """Dossier F8 avec ses profils, ou None si introuvable."""
    return (
        DossierF8.objects.select_related(
            "citoyen__utilisateur",
            "avocat__utilisateur",
            "specialite",
        )
        .filter(pk=dossier_id)
        .first()
    )


def _profil_citoyen(request):
    """Profil Citoyen de l'utilisateur, ou None."""
    return getattr(request.user, "profil_citoyen", None)


def _profil_avocat(request):
    """Profil Avocat de l'utilisateur, ou None."""
    return getattr(request.user, "profil_avocat", None)


def _corps_json(request):
    """Corps JSON de la requete, ou (None, reponse 400)."""
    try:
        return json.loads(request.body or b"{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse(
            {"erreur": "Corps JSON invalide."}, status=400
        )


@csrf_exempt
@jeton_api_requis
@require_POST
def api_transmettre_f8(request):
    """POST JSON : {"dossier_id": 1, "avocat_id": 2,
    "consentement": true}.

    Reserve au citoyen proprietaire du dossier. Consentement
    explicite obligatoire. Palier 1 refuse (403). Dossier deja
    en attente chez un avocat : 400 (un seul destinataire a
    la fois)."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    citoyen = _profil_citoyen(request)
    if citoyen is None:
        return JsonResponse(
            {"erreur": "Reserve aux citoyens."}, status=403
        )
    if donnees.get("consentement") is not True:
        return JsonResponse(
            {
                "erreur": "Le consentement explicite du citoyen "
                "est obligatoire avant transmission."
            },
            status=400,
        )
    dossier = _dossier_ou_rien(donnees.get("dossier_id"))
    if dossier is None:
        return JsonResponse(
            {"erreur": "Dossier introuvable."}, status=404
        )
    if dossier.citoyen_id != citoyen.pk:
        return JsonResponse(
            {
                "erreur": "Seul le citoyen proprietaire du "
                "dossier peut le transmettre."
            },
            status=403,
        )
    from comptes.models import Avocat

    avocat = (
        Avocat.objects.select_related("utilisateur")
        .filter(pk=donnees.get("avocat_id"))
        .first()
    )
    if avocat is None:
        return JsonResponse(
            {"erreur": "Avocat introuvable."}, status=404
        )
    resultat = transmettre_dossier_f8(
        dossier, avocat, citoyen, consentement_explicite=True
    )
    if resultat["statut"] == "TRANSMIS":
        return JsonResponse(resultat)
    if resultat["statut"] == "REFUSE_PALIER_1":
        return JsonResponse(resultat, status=403)
    return JsonResponse(resultat, status=400)


@jeton_api_requis
@require_GET
def api_voir_dossier_f8(request, dossier_id):
    """GET : dossier vu par son destinataire avocat (identite du
    citoyen masquee tant que le dossier n'est pas accepte) ou
    par le citoyen proprietaire (ses propres donnees)."""
    dossier = _dossier_ou_rien(dossier_id)
    if dossier is None:
        return JsonResponse(
            {"erreur": "Dossier introuvable."}, status=404
        )
    citoyen = _profil_citoyen(request)
    if citoyen is not None and dossier.citoyen_id == citoyen.pk:
        return JsonResponse(
            presenter_dossier_pour_avocat(
                dossier, pour_proprietaire=True
            )
        )
    avocat = _profil_avocat(request)
    if avocat is not None and dossier.avocat_id == avocat.pk:
        return JsonResponse(
            presenter_dossier_pour_avocat(dossier, avocat)
        )
    return JsonResponse(
        {"erreur": "Accès refusé à ce dossier."}, status=403
    )


@csrf_exempt
@jeton_api_requis
@require_POST
def api_accepter_f8(request):
    """POST JSON : {"dossier_id": 1}. Reserve a l'avocat
    destinataire du dossier. Debloque les coordonnees du
    citoyen et prouve le consentement au journal horodate
    (loi 66-23 art. 143)."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    avocat = _profil_avocat(request)
    if avocat is None:
        return JsonResponse(
            {"erreur": "Reserve aux avocats."}, status=403
        )
    dossier = _dossier_ou_rien(donnees.get("dossier_id"))
    if dossier is None:
        return JsonResponse(
            {"erreur": "Dossier introuvable."}, status=404
        )
    resultat = accepter_dossier_f8(dossier, avocat)
    if resultat["statut"] in ("ACCEPTE", "EXPIRE"):
        return JsonResponse(resultat)
    return JsonResponse(resultat, status=400)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_refuser_f8(request):
    """POST JSON : {"dossier_id": 1}. Reserve a l'avocat
    destinataire du dossier. Libere le dossier sans penalite
    puis le repropose a un seul autre avocat."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    avocat = _profil_avocat(request)
    if avocat is None:
        return JsonResponse(
            {"erreur": "Reserve aux avocats."}, status=403
        )
    dossier = _dossier_ou_rien(donnees.get("dossier_id"))
    if dossier is None:
        return JsonResponse(
            {"erreur": "Dossier introuvable."}, status=404
        )
    resultat = refuser_dossier_f8(dossier, avocat)
    if resultat["statut"] == "LIBERE":
        return JsonResponse(resultat)
    return JsonResponse(resultat, status=400)
