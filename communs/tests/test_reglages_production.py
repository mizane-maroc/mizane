"""Tests des reglages de production adoptes du Lot 7.

Les 3 reglages vivent dans config/settings_prod.py (la base
definit SESSION_COOKIE_SAMESITE = "Lax" ; la production le
remplace par "Strict"). Le test de presence relit le module de
production avec les variables d'environnement exigees.
Le test de cookie prouve l'effet reel de Strict : apres une
connexion, le cookie de session porte SameSite=Strict.
"""
import importlib
import json
import os
import sys
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

Utilisateur = get_user_model()

ENV_PROD = {
    "DJANGO_SECRET_KEY": "cle-test-production",
    "ALLOWED_HOSTS": "mizane.ma,www.mizane.ma",
    "DATABASE_URL": "postgres://mizane:secret@db.mizane.ma:5432/mizane",
}


class TestsReglagesProduction(TestCase):
    def test_reglages_production_presents(self):
        with mock.patch.dict(os.environ, ENV_PROD, clear=False):
            sys.modules.pop("config.settings_prod", None)
            prod = importlib.import_module("config.settings_prod")
            self.assertTrue(prod.SECURE_CONTENT_TYPE_NOSNIFF)
            self.assertTrue(prod.CSRF_COOKIE_HTTPONLY)
            self.assertEqual(prod.SESSION_COOKIE_SAMESITE, "Strict")
            self.assertFalse(prod.DEBUG)

    def test_base_garde_lax_en_developpement(self):
        from django.conf import settings

        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")

    def test_cookie_session_strict_apres_connexion(self):
        utilisateur = Utilisateur(email="citoyen@example.com")
        utilisateur.set_password("motdepasse123")
        utilisateur.save()
        with override_settings(SESSION_COOKIE_SAMESITE="Strict"):
            reponse = self.client.post(
                "/comptes/connexion/",
                data=json.dumps(
                    {
                        "identifiant": "citoyen@example.com",
                        "mot_de_passe": "motdepasse123",
                    }
                ),
                content_type="application/json",
            )
        self.assertEqual(reponse.status_code, 200)
        cookie = reponse.cookies.get("sessionid")
        self.assertIsNotNone(cookie)
        self.assertEqual(cookie["samesite"], "Strict")

    def test_cookie_session_lax_par_defaut(self):
        utilisateur = Utilisateur(email="citoyen@example.com")
        utilisateur.set_password("motdepasse123")
        utilisateur.save()
        reponse = self.client.post(
            "/comptes/connexion/",
            data=json.dumps(
                {
                    "identifiant": "citoyen@example.com",
                    "mot_de_passe": "motdepasse123",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        cookie = reponse.cookies.get("sessionid")
        self.assertIsNotNone(cookie)
        self.assertEqual(cookie["samesite"], "Lax")

    def test_cookie_csrf_httponly_en_production(self):
        with override_settings(CSRF_COOKIE_HTTPONLY=True):
            reponse = self.client.get("/comptes/mot-de-passe-oublie/")
        self.assertEqual(reponse.status_code, 200)
        cookie = reponse.cookies.get("csrftoken")
        self.assertIsNotNone(cookie)
        self.assertTrue(cookie["httponly"])
