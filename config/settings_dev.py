"""Parametres de developpement local.

Base SQLite, DEBUG actif, cle secrete de developpement uniquement.
Ne jamais utiliser ces parametres en production.
"""
import os

from .settings_base import *  # noqa: F401,F403

DEBUG = True
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me"
)
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",  # noqa: F405
    }
}

# Courriels affiches dans la console en developpement, jamais envoyes.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
