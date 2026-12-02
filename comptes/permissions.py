"""Permissions par role et par palier (architecture, section 5).

Decorateurs pour les vues fonctions, mixins pour les vues classes,
et utilitaire ``peut_recevoir_f8``. Les refus renvoient du JSON
(401 si non connecte, 403 si role ou palier insuffisant), sans
rediriger vers une page de connexion, car l'API parle en JSON.
"""
from functools import wraps

from django.conf import settings
from django.http import JsonResponse

from communs.constantes import (
    PALIER_2,
    ROLE_ADMIN,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)

REPONSE_NON_CONNECTE = {"detail": "Connexion requise."}


def _reponse_non_connecte():
    return JsonResponse(REPONSE_NON_CONNECTE, status=401)


def _reponse_refusee(message):
    return JsonResponse({"detail": message}, status=403)


def connexion_requise(vue):
    """Decorateur : refuse l'acces aux utilisateurs non connectes."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _reponse_non_connecte()
        return vue(request, *args, **kwargs)

    return enveloppe


def role_requis(*roles):
    """Decorateur : refuse l'acces si le role n'est pas dans ``roles``."""

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return _reponse_non_connecte()
            if request.user.role not in roles:
                return _reponse_refusee(
                    "Acces refuse : ce contenu exige le role "
                    + " ou ".join(roles)
                    + "."
                )
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur


# Raccourcis par role, construits sur role_requis.
citoyen_requis = role_requis(ROLE_CITOYEN)
avocat_requis = role_requis(ROLE_AVOCAT)
admin_requis = role_requis(ROLE_ADMIN)


def _palier_utilisateur(utilisateur):
    """Renvoie le palier d'un avocat, ou None si pas de profil avocat."""
    if utilisateur is None or not getattr(
        utilisateur, "is_authenticated", False
    ):
        return None
    if utilisateur.role != ROLE_AVOCAT:
        return None
    profil = getattr(utilisateur, "profil_avocat", None)
    if profil is None:
        return None
    if getattr(settings, "MIZANE_ACCES_OUVERT", False):
        return 3
    return profil.palier


def palier_minimum_requis(palier_min):
    """Decorateur : exige un avocat dont le palier vaut au moins
    ``palier_min``. Un avocat de palier 1 est donc refuse pour une
    fonction qui exige le palier 2 ou 3."""

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return _reponse_non_connecte()
            palier = _palier_utilisateur(request.user)
            if palier is None:
                return _reponse_refusee(
                    "Acces refuse : cette fonction est reservee aux avocats."
                )
            if palier < palier_min:
                return _reponse_refusee(
                    "Acces refuse : cette fonction exige le palier "
                    + str(palier_min)
                    + " ou plus."
                )
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur


def acces_f8_requis(vue):
    """Decorateur : exige un avocat de palier 2 ou 3, seuls habilites
    a recevoir un dossier F8 (architecture, section 5.1)."""
    return palier_minimum_requis(PALIER_2)(vue)


def peut_recevoir_f8(utilisateur):
    """Renvoie vrai si l'utilisateur est un avocat de palier 2 ou 3,
    donc habilite a recevoir un dossier F8. Faux dans tous les autres
    cas (citoyen, admin, anonyme, avocat de palier 1, sans profil)."""
    if utilisateur is None or not getattr(
        utilisateur, "is_authenticated", False
    ):
        return False
    if utilisateur.role != ROLE_AVOCAT:
        return False
    profil = getattr(utilisateur, "profil_avocat", None)
    if profil is None:
        return False
    return profil.peut_recevoir_f8()


class ConnexionRequiseMixin:
    """Mixin : refuse l'acces aux utilisateurs non connectes."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _reponse_non_connecte()
        return super().dispatch(request, *args, **kwargs)


class RoleRequisMixin(ConnexionRequiseMixin):
    """Mixin : exige l'un des roles listes dans ``roles_requis``."""

    roles_requis = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _reponse_non_connecte()
        if request.user.role not in self.roles_requis:
            return _reponse_refusee(
                "Acces refuse : ce contenu exige le role "
                + " ou ".join(self.roles_requis)
                + "."
            )
        return super().dispatch(request, *args, **kwargs)


class PalierMinimumRequisMixin(ConnexionRequiseMixin):
    """Mixin : exige un avocat dont le palier vaut au moins
    ``palier_minimum`` (2 par defaut, pour les fonctions F8)."""

    palier_minimum = PALIER_2

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _reponse_non_connecte()
        palier = _palier_utilisateur(request.user)
        if palier is None:
            return _reponse_refusee(
                "Acces refuse : cette fonction est reservee aux avocats."
            )
        if palier < self.palier_minimum:
            return _reponse_refusee(
                "Acces refuse : cette fonction exige le palier "
                + str(self.palier_minimum)
                + " ou plus."
            )
        return super().dispatch(request, *args, **kwargs)
