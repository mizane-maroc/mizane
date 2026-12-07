"""Signaux des comptes : suivi des sessions a chaque connexion."""
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import timezone

from .models import SessionUtilisateur


@receiver(user_logged_in)
def enregistrer_session(sender, request, user, **kwargs):
    """Enregistre la session Django dans le suivi des sessions."""
    if request is None or not request.session.session_key:
        return
    date_expiration = timezone.now() + timezone.timedelta(
        seconds=request.session.get_expiry_age()
    )
    SessionUtilisateur.objects.update_or_create(
        cle_session=request.session.session_key,
        defaults={
            "utilisateur": user,
            "appareil": request.META.get("HTTP_USER_AGENT", "")[:200],
            "date_expiration": date_expiration,
            "active": True,
        },
    )


@receiver(user_logged_in)
def enregistrer_alerte_connexion(sender, request, user, **kwargs):
    """Enregistre une alerte quand la connexion vient d'un appareil
    ou d'une adresse IP nouvelle pour le compte (page Securite,
    lots 5 et 6). Sans nouvel appareil ni nouvelle adresse, rien
    n'est enregistre."""
    if request is None:
        return
    from .services_securite import enregistrer_alerte_connexion

    enregistrer_alerte_connexion(user, request)
