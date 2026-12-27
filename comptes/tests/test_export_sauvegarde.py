"""Export temporaire de sauvegarde, protege par jeton (27 dec. 2026)."""
import gzip
import json
import os
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

URL = "/export-sauvegarde-2026-12-27/"
JETON_TEST = "jeton-de-test-local"


class ExportSauvegardeTests(TestCase):
    def test_sans_variable_refuse(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MIZANE_EXPORT_TOKEN", None)
            reponse = self.client.get(
                URL, HTTP_X_MIZANE_EXPORT_TOKEN=JETON_TEST
            )
        self.assertEqual(reponse.status_code, 404)

    def test_sans_jeton_refuse(self):
        with mock.patch.dict(
            os.environ, {"MIZANE_EXPORT_TOKEN": JETON_TEST}
        ):
            reponse = self.client.get(URL)
        self.assertEqual(reponse.status_code, 404)

    def test_mauvais_jeton_refuse(self):
        with mock.patch.dict(
            os.environ, {"MIZANE_EXPORT_TOKEN": JETON_TEST}
        ):
            reponse = self.client.get(
                URL, HTTP_X_MIZANE_EXPORT_TOKEN="mauvais"
            )
        self.assertEqual(reponse.status_code, 404)

    def test_bon_jeton_exporte_avec_manifeste(self):
        get_user_model().objects.create_user(
            email="export-test@example.com",
            password="motdepasse-test-123",
        )
        with mock.patch.dict(
            os.environ, {"MIZANE_EXPORT_TOKEN": JETON_TEST}
        ):
            manifeste = self.client.get(
                URL + "?partie=manifeste",
                HTTP_X_MIZANE_EXPORT_TOKEN=JETON_TEST,
            )
            reponse = self.client.get(
                URL + "?partie=comptes",
                HTTP_X_MIZANE_EXPORT_TOKEN=JETON_TEST,
            )
            inconnue = self.client.get(
                URL + "?partie=inconnue",
                HTTP_X_MIZANE_EXPORT_TOKEN=JETON_TEST,
            )
        self.assertEqual(manifeste.status_code, 200)
        charge_manifeste = manifeste.json()
        self.assertEqual(
            charge_manifeste["manifeste"]["comptes.utilisateur"], 1
        )
        self.assertIn("comptes", charge_manifeste["applications"])
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(gzip.decompress(reponse.content))
        etiquettes = {objet["model"] for objet in donnees}
        self.assertIn("comptes.utilisateur", etiquettes)
        self.assertNotIn("sessions.session", etiquettes)
        self.assertNotIn("contenttypes.contenttype", etiquettes)
        self.assertEqual(inconnue.status_code, 404)

    @override_settings(MIZANE_SITE_PUBLIC_FERME=True)
    def test_site_ferme_export_reste_protege_par_jeton(self):
        with mock.patch.dict(
            os.environ, {"MIZANE_EXPORT_TOKEN": JETON_TEST}
        ):
            refuse = self.client.get(URL)
            accepte = self.client.get(
                URL + "?partie=manifeste",
                HTTP_X_MIZANE_EXPORT_TOKEN=JETON_TEST,
            )
        self.assertEqual(refuse.status_code, 404)
        self.assertEqual(accepte.status_code, 200)
