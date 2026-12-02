"""Tests du point F0 (lecture des documents deposes avant F1, lot F, P2)."""

from pathlib import Path
import tempfile
from unittest.mock import patch

from django.test import TestCase
from PIL import Image

from communs.constantes import ROLE_CITOYEN
from comptes.models import Utilisateur
from dossiers.services_lecture_document_f0 import (
    LANGUES_OCR_TESSERACT,
    MESSAGE_CONFIRMATION_REQUISE_F0,
    MESSAGE_ECHEC_EXTRACTION_F0,
    extraire_texte_document_f0,
    valider_texte_pour_chainage_f1,
)


class TestLectureDocumentF0(TestCase):
    """Verifie l'extraction PDF/OCR, le blocage F1 sans confirmation et le repli manuel."""

    def setUp(self):
        self.citoyen = Utilisateur.objects.create_user(
            email="citoyen.f0@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )

    def test_extraction_pdf_numerique_et_blocage_f1_avant_confirmation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            chemin_pdf = Path(tmpdir) / "acte_vente.pdf"
            chemin_pdf.write_bytes(b"%PDF-1.4\n%%EOF")

            class _FakePage:
                def extract_text(self):
                    return "Contrat de vente immobilier - Article 1"

            class _FakeReader:
                def __init__(self, _path):
                    self.pages = [_FakePage()]

            with patch("pypdf.PdfReader", _FakeReader):
                res = extraire_texte_document_f0(
                    chemin_fichier=chemin_pdf,
                    nom_fichier="acte_vente.pdf",
                )

            self.assertTrue(res["succes"])
            self.assertEqual(res["methode"], "pypdf")
            self.assertIn("Contrat de vente immobilier", res["texte_extrait"])
            self.assertTrue(res["confirmation_requise"])
            self.assertFalse(res["autorise_chainage_f1"])

            validation_non_confirmee = valider_texte_pour_chainage_f1(
                res,
                utilisateur_a_confirme=False,
            )
            self.assertFalse(validation_non_confirmee["autorise_chainage_f1"])
            self.assertEqual(
                validation_non_confirmee["message"],
                MESSAGE_CONFIRMATION_REQUISE_F0,
            )

            validation_confirmee = valider_texte_pour_chainage_f1(
                res,
                texte_utilisateur_confirme="Contrat de vente immobilier - Article 1 corrige",
                utilisateur_a_confirme=True,
            )
            self.assertTrue(validation_confirmee["autorise_chainage_f1"])
            self.assertEqual(
                validation_confirmee["texte_a_traduire"],
                "Contrat de vente immobilier - Article 1 corrige",
            )

    def test_extraction_image_ocr_fra_ara_et_echec_avec_repli_manuel(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            chemin_img = Path(tmpdir) / "scan_acte.png"
            Image.new("RGB", (20, 20), color=(255, 255, 255)).save(chemin_img)

            class _ProcOk:
                returncode = 0
                stdout = "عقد وكالة - Procuration"

            with patch(
                "dossiers.services_lecture_document_f0.subprocess.run",
                return_value=_ProcOk(),
            ) as mock_run:
                res_ok = extraire_texte_document_f0(
                    chemin_fichier=chemin_img,
                    nom_fichier="scan_acte.png",
                )
                self.assertTrue(res_ok["succes"])
                self.assertEqual(res_ok["methode"], "tesseract_ocr")
                self.assertIn(LANGUES_OCR_TESSERACT, mock_run.call_args[0][0])

            class _ProcVide:
                returncode = 0
                stdout = ""

            with patch(
                "dossiers.services_lecture_document_f0.subprocess.run",
                return_value=_ProcVide(),
            ):
                res_vide = extraire_texte_document_f0(
                    chemin_fichier=chemin_img,
                    nom_fichier="scan_acte.png",
                )
                self.assertFalse(res_vide["succes"])
                self.assertTrue(res_vide["saisie_manuelle_proposee"])
                self.assertFalse(res_vide["autorise_chainage_f1"])
                self.assertEqual(res_vide["message"], MESSAGE_ECHEC_EXTRACTION_F0)
