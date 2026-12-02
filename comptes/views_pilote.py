"""API back-office du pilote avocat (lot 4, section 4.11
critere 4 du cahier des charges).

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. Reserve aux administrateurs.
La route est a cabler dans comptes/urls.py (voir le rapport
d'integration du lot 4).
"""
import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from comptes.jeton_api import jeton_api_requis
from comptes.models import Avocat
from comptes.services_pilote import (
    activer_pilote_avocat,
    statut_pilote,
)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_activer_pilote(request):
    """POST JSON : {"avocat_id": 2}. Reserve aux administrateurs.
    Active le pilote 1 mois : palier 2 offert, frais d'entree
    0 DH, un seul pilote par avocat."""
    if request.user.role != "admin":
        return JsonResponse(
            {"erreur": "Reserve aux administrateurs."}, status=403
        )
    try:
        donnees = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse(
            {"erreur": "Corps JSON invalide."}, status=400
        )
    avocat = (
        Avocat.objects.select_related(
            "utilisateur", "convention_pilote"
        )
        .filter(pk=donnees.get("avocat_id"))
        .first()
    )
    if avocat is None:
        return JsonResponse(
            {"erreur": "Avocat introuvable."}, status=404
        )
    resultat = activer_pilote_avocat(avocat, request.user)
    if resultat["statut"] == "ACTIF":
        return JsonResponse(resultat)
    return JsonResponse(resultat, status=400)


@jeton_api_requis
@require_GET
def api_statut_pilote(request, avocat_id):
    """GET : statut du pilote d'un avocat (actif, expire ou
    aucun). Reserve aux administrateurs et a l'avocat lui-meme."""
    avocat = (
        Avocat.objects.select_related("utilisateur")
        .filter(pk=avocat_id)
        .first()
    )
    if avocat is None:
        return JsonResponse(
            {"erreur": "Avocat introuvable."}, status=404
        )
    profil = getattr(request.user, "profil_avocat", None)
    if request.user.role != "admin" and (
        profil is None or profil.pk != avocat.pk
    ):
        return JsonResponse(
            {"erreur": "Accès refusé."}, status=403
        )
    convention = getattr(avocat, "convention_pilote", None)
    return JsonResponse(
        {
            "avocat_id": str(avocat.pk),
            "statut_pilote": statut_pilote(avocat),
            "est_pilote": avocat.est_pilote,
            "palier": avocat.palier,
            "date_activation": (
                convention.date_activation.isoformat()
                if convention and convention.date_activation
                else None
            ),
            "date_fin": (
                convention.date_fin.isoformat()
                if convention and convention.date_fin
                else None
            ),
        }
    )
