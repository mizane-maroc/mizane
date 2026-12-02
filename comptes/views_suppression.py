"""API de suppression de compte (loi 09-08, Lot 7).

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. La route est a cabler dans
comptes/urls.py (voir le rapport d'integration du Lot 7) :

    path(
        "supprimer-compte/",
        views_suppression.api_supprimer_compte,
        name="api_supprimer_compte",
    )

Seul le titulaire du compte peut le supprimer, ou un admin pour
n'importe quel compte. La suppression est irreversible : une
confirmation explicite est exigee dans le corps de la requete.
"""
import json

from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from comptes.jeton_api import jeton_api_requis
from comptes.services_suppression import supprimer_compte

Utilisateur = get_user_model()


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
def api_supprimer_compte(request):
    """POST JSON : {"confirmation": true} pour son propre compte,
    ou {"confirmation": true, "utilisateur_id": 12} pour un admin
    qui supprime le compte d'un autre utilisateur.

    Reponses : 200 avec la synthese de la suppression, 400 si la
    confirmation manque ou si le compte est deja supprime, 403 si
    un non-admin vise un autre compte, 404 si le compte vise
    n'existe pas.
    """
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    if donnees.get("confirmation") is not True:
        return JsonResponse(
            {
                "erreur": "La suppression est irreversible : "
                "confirmez avec {\"confirmation\": true}."
            },
            status=400,
        )
    cible_id = donnees.get("utilisateur_id")
    if cible_id is None:
        cible = request.user
        acteur = None
    else:
        if request.user.role != "admin":
            return JsonResponse(
                {
                    "erreur": "Seul un admin peut supprimer le "
                    "compte d'un autre utilisateur."
                },
                status=403,
            )
        try:
            cible = Utilisateur.objects.get(pk=int(cible_id))
        except (Utilisateur.DoesNotExist, TypeError, ValueError):
            return JsonResponse(
                {"erreur": "Compte introuvable."}, status=404
            )
        acteur = request.user
    try:
        synthese = supprimer_compte(cible, acteur=acteur)
    except ValueError as exc:
        return JsonResponse({"erreur": str(exc)}, status=400)
    return JsonResponse(
        {
            "statut": synthese["statut"],
            "message": "Votre compte a ete supprime conformement "
            "a la loi 09-08. Les journaux legaux obligatoires "
            "sont conserves.",
            "utilisateur_id": synthese["utilisateur_id"],
            "email_anonymise": synthese["email_anonymise"],
            "date_suppression": synthese["date_suppression"],
            "suppressions": synthese["suppressions"],
            "conserves": synthese["conserves"],
        }
    )
