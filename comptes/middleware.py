"""Middleware de revocation de session.

A chaque requete d'un utilisateur connecte, verifie que la session
Django courante n'a pas ete revoquee (SessionUtilisateur.active faux).
Si elle a ete revoquee, l'utilisateur est deconnecte. Si aucune ligne
de suivi n'existe pour la session (sessions anciennes ou creees hors
connexion classique), la requete passe : seule une revocation explicite
bloque.
"""
from django.contrib.auth import logout

from .models import SessionUtilisateur


class SessionRevocationMiddleware:
    """Deconnecte les sessions revoquees par l'admin ou l'utilisateur."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            cle = request.session.session_key
            if cle:
                revoquee = SessionUtilisateur.objects.filter(
                    utilisateur=request.user,
                    cle_session=cle,
                    active=False,
                ).exists()
                if revoquee:
                    logout(request)
        return self.get_response(request)
