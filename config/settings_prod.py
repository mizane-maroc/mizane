"""Parametres de production.

Serveur au Maroc, base PostgreSQL, aucun secret en dur : tout passe par
les variables d'environnement. Le deploiement exige DJANGO_SECRET_KEY et
DATABASE_URL, sinon le demarrage echoue avec une erreur explicite.
"""
import os
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

from .settings_base import *  # noqa: F401,F403

DEBUG = False

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY est obligatoire en production."
    )

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("ALLOWED_HOSTS", "").split(",")
    if h.strip()
]
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "ALLOWED_HOSTS est obligatoire en production."
    )

DATABASE_URL = os.environ.get("DATABASE_URL", "")
if not DATABASE_URL:
    raise ImproperlyConfigured("DATABASE_URL est obligatoire en production.")

_url = urlparse(DATABASE_URL)
if _url.scheme not in ("postgres", "postgresql"):
    raise ImproperlyConfigured(
        "DATABASE_URL doit designer une base PostgreSQL."
    )

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _url.path.lstrip("/"),
        "USER": _url.username,
        "PASSWORD": _url.password,
        "HOST": _url.hostname,
        "PORT": _url.port or "",
        "CONN_MAX_AGE": 60,
    }
}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
] + [
    m for m in MIDDLEWARE
    if m != "django.middleware.security.SecurityMiddleware"
]
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"
    },
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage"
    },
}

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = "DENY"

# Reglages adoptes du Lot 7 (analyse Lot 7, 18 novembre 2026).
# - SECURE_CONTENT_TYPE_NOSNIFF : empeche le navigateur de deviner
#   le type MIME d'une reponse (en-tete X-Content-Type-Options).
# - CSRF_COOKIE_HTTPONLY : le cookie CSRF n'est pas lisible par
#   JavaScript. Aucun JavaScript de la plateforme ne le lit (les
#   gabarits utilisent {% csrf_token %} dans les formulaires).
# - SESSION_COOKIE_SAMESITE = "Strict" : le cookie de session n'est
#   pas envoye sur une navigation depuis un site externe. Un
#   utilisateur qui arrive par un lien externe (courriel par
#   exemple) parait deconnecte au premier chargement, puis sa
#   session reprend des qu'il navigue dans le site. Les liens de
#   reinitialisation de mot de passe ne dependent pas de la session.
#   Decision tranchee par Moulay le 18 novembre 2026.
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"

# Courriels : API HTTPS Brevo si BREVO_API_KEY est presente (Render
# gratuit bloque le SMTP sortant, ports 25, 465, 587), sinon SMTP
# classique. Decision de Moulay le 12 decembre 2026 : Brevo gratuit.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
if BREVO_API_KEY:
    EMAIL_BACKEND = "config.email_backend_brevo.BrevoEmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = True
# Delai maximal de la connexion SMTP : un echec courriel ne doit
# plus bloquer un worker jusqu'a expiration.
EMAIL_TIMEOUT = 10
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "noreply@mizane-maroc.ma"
)

# Fermeture temporaire du site public (decision de Moulay du
# 19 decembre 2026) : reversible par variable d'environnement,
# aucune donnee supprimee, les comptes connectes gardent l'acces.
MIZANE_SITE_PUBLIC_FERME = os.environ.get(
    "MIZANE_SITE_PUBLIC_FERME", ""
).strip().lower() in ("1", "true", "oui")
