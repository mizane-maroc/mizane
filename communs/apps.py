"""Application communs : base et constantes partagees."""
from django.apps import AppConfig


class CommunsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "communs"
    verbose_name = "Communs"
