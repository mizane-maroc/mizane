"""Parametres communs a tous les environnements de la plateforme Mizane.

La configuration specifique a chaque environnement vit dans
``settings_dev.py`` (developpement local, SQLite) et ``settings_prod.py``
(production au Maroc, PostgreSQL). Aucun secret n'est ecrit en dur ici.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "communs",
    "comptes",
    "corpus",
    "dossiers",
    "paiements",
    "communaute",
    "journal",
    "moteur",
    "recherche",
    "voix",
    "parcours",
    "alertes",
    "calculateurs",
    "tribunal",
    "coffre",
    "mre",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "communs.middleware_langue.LanguePersistanteMiddleware",
    "communs.middleware_traductions.TraductionInterfaceMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "config.middleware_site_ferme.SitePublicFermeMiddleware",
    "comptes.middleware.SessionRevocationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "communs.context_processors.langue_globale",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

AUTH_USER_MODEL = "comptes.Utilisateur"

AUTHENTICATION_BACKENDS = [
    "comptes.backends.EmailOrPhoneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Casablanca"
USE_I18N = True
USE_TZ = True

# Quatre langues de la plateforme : francais, arabe, darija, anglais.
# Le code "dar" designe la darija (arabe marocain). Les traductions darija
# sont a fournir par le circuit de traduction valide ; en leur absence,
# l'interface retombe sur le francais et le signale.
LANGUAGES = [
    ("fr", "Francais"),
    ("ar", "Arabe"),
    ("dar", "Darija"),
    ("en", "English"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Sessions : duree par defaut de 2 semaines. La duree exacte par
# role est appliquee a la connexion dans comptes/views.py
# (decision Lot 1 n. 8 tranchee le 18 novembre 2026) : citoyen
# 2 semaines, avocat 1 semaine, admin 8 heures.
SESSION_COOKIE_AGE = 1209600
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

# Lien de reinitialisation du mot de passe valable 24 heures
# (decision Lot 1 n. 8 tranchee le 18 novembre 2026 ; defaut
# Django : 3 jours).
PASSWORD_RESET_TIMEOUT = 86400

LOGIN_URL = "/comptes/se-connecter/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# Tarifs verifies, stockes en configuration et non en dur dans le code
# (architecture, section 3.3). Un lot ulterieur les deplacera vers une
# configuration en base de donnees modifiable depuis le back-office.
# Tous les montants monetaires sont TTC en dirhams : aucune TVA ne
# s'ajoute au prix affiche ni au montant envoye au paiement.
MIZANE_ACCES_OUVERT = True

# Fermeture temporaire du site public (decision de Moulay du
# 19 decembre 2026) : faux par defaut, active en production par la
# variable d'environnement MIZANE_SITE_PUBLIC_FERME.
MIZANE_SITE_PUBLIC_FERME = False

MIZANE_TARIFS = {
    "citoyen_mensuel_ttc_dh": 149,
    "citoyen_annuel_ttc_dh": 1499,
    "pro_palier_1_mensuel_ttc_dh": 499,
    "pro_palier_2_mensuel_ttc_dh": 999,
    "pro_palier_3_mensuel_ttc_dh": 1999,
    "pro_palier_1_trimestriel_ttc_dh": 1379,
    "pro_palier_2_trimestriel_ttc_dh": 2759,
    "pro_palier_3_trimestriel_ttc_dh": 5519,
    "pro_palier_1_annuel_ttc_dh": 4999,
    "pro_palier_2_annuel_ttc_dh": 9999,
    "pro_palier_3_annuel_ttc_dh": 19999,
    "frais_entree_avocat_ttc_dh": 999,
    "pilote_duree_jours": 30,
    "pilote_palier": 2,
}

# Secrets des webhooks de paiement (CMI et Mobile Money). Vides par
# defaut : ils seront definis par variable d'environnement apres la
# creation de la societe et l'affiliation CMI. Sans secret configure,
# les webhooks refusent toute confirmation (SECRET_NON_CONFIGURE).
# Aucune cle de test ne sert jamais de repli.
MIZANE_CMI_SECRET = os.environ.get("MIZANE_CMI_SECRET", "")
MIZANE_MOBILE_MONEY_SECRET = os.environ.get(
    "MIZANE_MOBILE_MONEY_SECRET", ""
)

# AdaSMS (SMS transactionnels, rappels J-3) : parametres lus par
# paiements/services_sms.py (PasserelleSMSAdaSMS). Vides par
# defaut : ils seront definis par variable d'environnement apres
# la creation de la societe (compte AdaSMS, cle API, credits).
# Sans URL ni cle configurees, aucun SMS n'est envoye : la
# passerelle refuse proprement et la fabrique retombe sur la
# passerelle abstraite. Aucune cle de test ne sert jamais de
# repli. Documentation officielle : https://www.adasms.ma/docs/
# URL de base de l'API : https://api.adasms.ma/v1
# (POST /v1/messages, en-tete X-API-Key, corps JSON avec les
# champs to, text, from facultatif et type).
# MIZANE_ADASMS_EXPEDITEUR est le Sender ID valide (nom
# d'expediteur) : facultatif tant qu'aucun Sender ID n'est
# valide, obligatoire des qu'au moins un l'est. Sans Sender ID
# valide, l'expediteur partage est utilise pour un nombre
# limite d'envois de decouverte.
MIZANE_ADASMS_URL = os.environ.get("MIZANE_ADASMS_URL", "")
MIZANE_ADASMS_CLE_API = os.environ.get("MIZANE_ADASMS_CLE_API", "")
MIZANE_ADASMS_EXPEDITEUR = os.environ.get(
    "MIZANE_ADASMS_EXPEDITEUR", ""
)

# URL de l'agregateur de paiement. Schema PROVISOIRE, bac a sable
# seulement : jamais en production. Le vrai agregateur sera branche
# apres la creation de la societe.
MIZANE_URL_AGREGATEUR_PAIEMENT = (
    "https://sandbox.aggregator.example/pay"
)

# WhatsApp Cloud API (Meta) : rappels J-3 et messages inities par
# la plateforme. Vides par defaut : ils seront definis par variable
# d'environnement apres la creation de la societe, la verification
# business Meta et l'obtention d'un numero WhatsApp Business.
# MIZANE_WHATSAPP_TOKEN : jeton d'acces permanent (System User),
# jamais le jeton temporaire du tableau de bord (moins de 24 h).
# MIZANE_WHATSAPP_NUMERO_ID : identifiant du numero de telephone
# (Phone Number ID) dans le tableau de bord Meta, pas le numero.
# MIZANE_WHATSAPP_TEMPLATE : nom du template approuve par Meta.
# Sans token configure, la passerelle refuse l'envoi proprement.
# Aucun token de test ne sert jamais de repli.
MIZANE_WHATSAPP_TOKEN = os.environ.get("MIZANE_WHATSAPP_TOKEN", "")
MIZANE_WHATSAPP_NUMERO_ID = os.environ.get(
    "MIZANE_WHATSAPP_NUMERO_ID", ""
)
MIZANE_WHATSAPP_TEMPLATE = os.environ.get(
    "MIZANE_WHATSAPP_TEMPLATE", ""
)

# Moteur deterministe : seuil de score de correspondance. Valeur par
# defaut a confirmer par un test sur des questions reelles avant le
# lancement (architecture, section 6.2, etape 4).
MOTEUR_SEUIL_SCORE = 0.5

# Delais du compteur F8, en heures (compteur 72h, rappels a 24h et 48h).
MIZANE_F8_COMPTEUR_HEURES = 72
MIZANE_F8_RAPPELS_HEURES = [24, 48]

# Avertissement permanent, affiche sur chaque reponse. Les versions
# arabe, darija et anglaise sont des traductions de l'interface a faire
# valider avant le lancement.
MIZANE_AVERTISSEMENT = {
    "fr": (
        "Information juridique générale. Elle ne remplace pas la "
        "consultation d'un avocat inscrit à un barreau marocain "
        "pour un cas précis."
    ),
    "ar": (
        "معلومة قانونية عامة. وهي لا تغني عن استشارة محام مسجل "
        "في هيئة محامين مغربية بخصوص حالة محددة."
    ),
    "dar": (
        "هادي معلومة قانونية عامة. ما كتعوضش استشارة "
        "مع محامي مسجل في هيئة المحامين في المغرب "
        "على حالة معينة."
    ),
    "en": (
        "General legal information. It does not replace consulting "
        "a lawyer registered with a Moroccan bar for a specific case."
    ),
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}

MIZANE_CMI_ACTIF = False
MIZANE_WHATSAPP_BUSINESS_ACTIF = False
MIZANE_VEILLE_BO_SERVEUR_MAROC = False
