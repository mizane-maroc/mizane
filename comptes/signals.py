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
