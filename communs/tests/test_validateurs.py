"""Tests des validateurs centraux P1.5 et de audit_zero_tiret.

Les tirets interdits sont ecrits en echappement Unicode pour que
ce fichier lui-meme ne les contienne pas.
"""
import tempfile
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from communs.validateurs import (
    verifier_url_bo_officielle,
    verifier_zero_tiret_json,
    verifier_zero_tiret_texte,
)

TIRET_CADRATIN = "\u2014"
TIRET_DEMI_CADRATIN = "\u2013"

URL_BO_VALIDE = "https://sgg.gov.ma/BO/2026/bo_7400_fr.pdf"


def _ecrire(dossier, nom, contenu):
    chemin = Path(dossier) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


class TestsVerifierZeroTiretTexte(TestCase):
    def test_texte_propre_passe(self):
        self.assertEqual(
            verifier_zero_tiret_texte("Texte simple, sans tiret."),
            "Texte simple, sans tiret.",
        )

    def test_tiret_simple_autorise(self):
        self.assertEqual(
            verifier_zero_tiret_texte("mot - mot"), "mot - mot"
        )

    def test_none_passe(self):
        self.assertIsNone(verifier_zero_tiret_texte(None))

    def test_tiret_cadratin_refuse(self):
        with self.assertRaises(ValidationError):
            verifier_zero_tiret_texte("a " + TIRET_CADRATIN + " b")

    def test_demi_cadratin_refuse(self):
        with self.assertRaises(ValidationError):
            verifier_zero_tiret_texte("a " + TIRET_DEMI_CADRATIN + " b")


class TestsVerifierZeroTiretJson(TestCase):
    def test_json_propre_passe(self):
        valeur = {"titre": "Texte", "items": ["un", "deux"], "n": 3}
        self.assertEqual(verifier_zero_tiret_json(valeur), valeur)

    def test_tiret_refuse_dans_json_imbrique(self):
        valeur = {
            "domaine": {
                "questions": [
                    {"texte": "Question " + TIRET_CADRATIN + " suite"}
                ]
            }
        }
        with self.assertRaises(ValidationError):
            verifier_zero_tiret_json(valeur)

    def test_tiret_refuse_dans_cle_json(self):
        valeur = {"cle" + TIRET_DEMI_CADRATIN + "cle": "valeur"}
        with self.assertRaises(ValidationError):
            verifier_zero_tiret_json(valeur)

    def test_tiret_refuse_dans_liste_json(self):
        valeur = ["propre", "sale " + TIRET_CADRATIN]
        with self.assertRaises(ValidationError):
            verifier_zero_tiret_json(valeur)


class TestsVerifierUrlBoOfficielle(TestCase):
    def test_url_bo_acceptee(self):
        self.assertEqual(
            verifier_url_bo_officielle(URL_BO_VALIDE), URL_BO_VALIDE
        )

    def test_url_bo_http_acceptee(self):
        url = "http://sgg.gov.ma/BO/2026/bo_7400_fr.pdf"
        self.assertEqual(verifier_url_bo_officielle(url), url)

    def test_url_bo_www_acceptee(self):
        url = "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5210_Ar.pdf"
        self.assertEqual(verifier_url_bo_officielle(url), url)

    def test_url_piege_www_en_suffixe_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "https://www.sgg.gov.ma.evil.com/BO/2026/bo_7400_fr.pdf"
            )

    def test_url_piege_hote_avec_suffixe_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "https://sgg.gov.ma2004/BO/2026/bo_7400_fr.pdf"
            )

    def test_url_piege_sous_domaine_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "https://fake-sgg.gov.ma/BO/2026/bo_7400_fr.pdf"
            )

    def test_url_piege_hote_en_suffixe_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "https://sgg.gov.ma.evil.com/BO/2026/bo_7400_fr.pdf"
            )

    def test_url_autre_domaine_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "https://mizane-maroc.ma/BO/2026/bo_7400_fr.pdf"
            )

    def test_url_vide_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle("")

    def test_url_sans_schema_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "sgg.gov.ma/BO/2026/bo_7400_fr.pdf"
            )

    def test_url_avec_tiret_refusee(self):
        with self.assertRaises(ValidationError):
            verifier_url_bo_officielle(
                "https://sgg.gov.ma/BO/2026/bo_7400" + TIRET_CADRATIN + ".pdf"
            )


class TestsAuditZeroTiret(TestCase):
    def test_repertoire_propre_passe(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                _ecrire(tmp, "code.py", "x = 1\n")
                _ecrire(tmp, "page.html", "<p>Bonjour</p>\n")
                _ecrire(tmp, "notes.md", "# Titre\n")
                call_command("audit_zero_tiret")

    def test_repertoire_sale_leve_command_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                _ecrire(tmp, "code.py", "x = 'a " + TIRET_CADRATIN + " b'\n")
                with self.assertRaises(CommandError):
                    call_command("audit_zero_tiret")

    def test_demi_cadratin_leve_command_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                _ecrire(tmp, "contenu.md", "titre " + TIRET_DEMI_CADRATIN + " suite\n")
                with self.assertRaises(CommandError):
                    call_command("audit_zero_tiret")

    def test_chemin_sous_dossier_propre_passe(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                _ecrire(tmp, "propre/code.py", "x = 1\n")
                _ecrire(tmp, "sale/code.py", "x = 'a " + TIRET_CADRATIN + " b'\n")
                call_command("audit_zero_tiret", chemin="propre")

    def test_chemin_sous_dossier_sale_leve_command_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                _ecrire(tmp, "sale/code.py", "x = 'a " + TIRET_CADRATIN + " b'\n")
                with self.assertRaises(CommandError):
                    call_command("audit_zero_tiret", chemin="sale")

    def test_chemin_hors_base_dir_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                with self.assertRaises(CommandError):
                    call_command("audit_zero_tiret", chemin="../hors_base")

    def test_dossier_ignore_non_scanne(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                _ecrire(tmp, "code.py", "x = 1\n")
                _ecrire(
                    tmp,
                    "__pycache__/cache.py",
                    "x = 'a " + TIRET_CADRATIN + " b'\n",
                )
                call_command("audit_zero_tiret")
