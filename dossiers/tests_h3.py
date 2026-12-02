"""Tests du service H3 (export PDF du Passeport en 4 langues et rendu RTL)."""
from unittest.mock import patch

from django.test import TestCase

from communs.constantes import (
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
    ROLE_CITOYEN,
)
from comptes.models import Citoyen, Utilisateur
from dossiers.models import Passeport
from dossiers.services_h3 import exporter_passeport_pdf_h3


class ExportPasseportPdfH3Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="mre.h3@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Youssef El Amrani",
            est_mre=True,
        )
        self.passeport = Passeport.objects.create(
            citoyen=self.citoyen,
            personne_confiance_nom="Khadija El Amrani",
            personne_confiance_contact="+212600000055",
            inventaire_patrimoine=[{"bien": "Terrain Agadir"}],
            membres_famille=[{"nom": "Khadija El Amrani", "lien": "epouse"}],
            statut=Passeport.STATUT_PRET,
        )

    def test_export_quatre_langues_fr_en_ar_dar(self):
        for langue in (LANGUE_FR, LANGUE_EN, LANGUE_AR, LANGUE_DARIJA):
            res = exporter_passeport_pdf_h3(self.passeport, langue=langue)
            self.assertEqual(res["langue"], langue)
            self.assertTrue(res["pdf_bytes"].startswith(b"%PDF-"))
            self.assertTrue(res["controle_visuel"]["valide"])
            self.assertEqual(
                res["controle_visuel"]["lignes_rendues"], 8
            )

    @patch("dossiers.services_h3.formater_paragraphe_arabe_pdf")
    @patch("dossiers.services_h3.formater_texte_arabe_pdf")
    def test_rendu_arabe_rtl_appelle_pdf_arabe_et_controle_visuel(
        self, mock_fmt_texte, mock_fmt_para
    ):
        mock_fmt_texte.side_effect = lambda t: t
        mock_fmt_para.side_effect = lambda t, **kwargs: t

        res = exporter_passeport_pdf_h3(self.passeport, langue=LANGUE_AR)
        self.assertTrue(res["rtl"])
        self.assertEqual(res["controle_visuel"]["direction_visuelle"], "RTL")
        self.assertEqual(res["controle_visuel"]["alignement_attendu"], "TA_RIGHT")
        self.assertTrue(mock_fmt_para.called)

    def test_langue_invalide_levee_value_error(self):
        with self.assertRaises(ValueError):
            exporter_passeport_pdf_h3(self.passeport, langue="es")
