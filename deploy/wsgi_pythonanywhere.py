"""Modele WSGI PythonAnywhere pour l'environnement de test Mizane.

Remplacer USERNAME et A_REMPLACER dans le fichier WSGI du compte
PythonAnywhere. Ne jamais versionner la cle reelle.
"""
import os
import sys

PROJECT_HOME = "/home/USERNAME/mizane-test/plateforme"
if PROJECT_HOME not in sys.path:
    sys.path.insert(0, PROJECT_HOME)

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_test"
os.environ["DJANGO_SECRET_KEY"] = "A_REMPLACER"
os.environ["ALLOWED_HOSTS"] = "USERNAME.pythonanywhere.com"
os.environ["CSRF_TRUSTED_ORIGINS"] = "https://USERNAME.pythonanywhere.com"

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
