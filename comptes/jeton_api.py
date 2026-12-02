"""Authentification des API JSON par jeton (decision Lot 1 n. 9).

Les endpoints JSON proteges exigent l'en-tete :
Authorization: Token <cle>
Sans jeton valable : 401 avec un message clair. Les pages HTML
gardent l'authentification par session et ne passent pas par ce
decorateur.

Le jeton authentifie l'utilisateur pour la requete seulement :
request.user est pose sur le proprietaire du jeton, sans creer
de session Django. La date de derniere utilisation du jeton est
mise a jour a chaque appel valable.
"""
from functools import wraps

from django.http import JsonResponse

from .models import JetonAPI

MESSAGE_JETON_MANQUANT = (
    "Jeton API manquant ou invalide. Ajoutez l'en-tete "
    "Authorization: Token <cle>."
)


def utilisateur_par_jeton(request):
    """Utilisateur proprietaire du jeton de la requete, ou None."""
    autorisation = request.META.get("HTTP_AUTHORIZATION", "")
    if not autorisation.startswith("Token "):
        return None
    cle_brute = autorisation[len("Token ") :].strip()
    if not cle_brute:
        return None
    jeton = JetonAPI.par_cle(cle_brute)
    if jeton is None:
        return None
    jeton.marquer_utilise()
    request.jeton_api = jeton
    return jeton.utilisateur


def jeton_api_requis(vue):
    """Decorateur : refuse (401) tout appel sans jeton valable."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        utilisateur = utilisateur_par_jeton(request)
        if utilisateur is None:
            return JsonResponse(
                {"detail": MESSAGE_JETON_MANQUANT}, status=401
            )
        request.user = utilisateur
        return vue(request, *args, **kwargs)

    return enveloppe
