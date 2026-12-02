"""Point d'entree ASGI de la plateforme Mizane."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_dev")

application = get_asgi_application()
