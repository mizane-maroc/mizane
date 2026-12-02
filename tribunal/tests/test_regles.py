"""Tests des regles de competence du GPS tribunal.

Chaque regle est verifiee avec sa reference exacte, tiree du corpus
Tribunal ou de la maquette. Aucune regle n'est testee sans reference.
"""
from django.test import TestCase

from tribunal.models import Tribunal
from tribunal.regles import tribunal_competent


class ReglesCompetenceTests(TestCase):
    def test_litige_particuliers_vers_tpi(self):
        donnees = tribunal_competent("particulier", 20000, "Casablanca")
        self.assertEqual(donnees["type_tribunal"], Tribunal.TYPE_TPI)
        self.assertEqual(donnees["reference"], "Loi 38-15, art. 1er")
        self.assertIsNone(donnees["tribunal"])
        self.assertIsNone(donnees["erreur"])

    def test_litige_commercial_vers_tribunal_commerce(self):
        donnees = tribunal_competent("commercial", 50000, "Casablanca")
        self.assertEqual(donnees["type_tribunal"], Tribunal.TYPE_COMMERCE)
        self.assertIn("Loi 38-15, art. 1er", donnees["reference"])
        self.assertIn("loi 58-25, art. 70", donnees["reference"])
        self.assertTrue(
            any("80 000 DH" in note for note in donnees["notes"])
        )

    def test_litige_administratif_vers_tribunal_administratif(self):
        donnees = tribunal_competent("administratif", None, "Rabat")
        self.assertEqual(
            donnees["type_tribunal"], Tribunal.TYPE_ADMINISTRATIF
        )
        self.assertIn("loi 58-25, art. 71", donnees["reference"])

    def test_bail_vers_tpi_lieu_du_local(self):
        donnees = tribunal_competent("bail", None, "Marrakech")
        self.assertEqual(donnees["type_tribunal"], Tribunal.TYPE_TPI)
        self.assertEqual(donnees["reference"], "Loi 67-12, art. 71")

    def test_petit_montant_vers_proximite(self):
        """5 000 DH ou moins, entre particuliers : proximite."""
        donnees = tribunal_competent("particulier", 5000, "Casablanca")
        self.assertEqual(donnees["type_tribunal"], Tribunal.TYPE_PROXIMITE)
        self.assertIn("Loi 42-10, art. 10", donnees["reference"])
        self.assertIn("loi 58-25, art. 328 a 334", donnees["reference"])

    def test_montant_5001_pas_proximite(self):
        donnees = tribunal_competent("particulier", 5001, "Casablanca")
        self.assertEqual(donnees["type_tribunal"], Tribunal.TYPE_TPI)

    def test_seuil_tpi_10000_premier_dernier_ressort(self):
        donnees = tribunal_competent("particulier", 10000, "Casablanca")
        self.assertTrue(
            any("10 000 DH" in note for note in donnees["notes"])
        )
        self.assertTrue(
            any("loi 58-25, art. 30" in note for note in donnees["notes"])
        )

    def test_rappels_territorial_et_appel_toujours_presents(self):
        donnees = tribunal_competent("famille", None, "Fes")
        self.assertTrue(
            any("loi 58-25, art. 66" in r for r in donnees["rappels"])
        )
        self.assertTrue(
            any("30 jours" in r for r in donnees["rappels"])
        )
        self.assertTrue(
            any("loi 58-25, art. 204" in r for r in donnees["rappels"])
        )

    def test_nature_inconnue_signalee(self):
        donnees = tribunal_competent("inconnue", None, None)
        self.assertIsNotNone(donnees["erreur"])
        self.assertIsNone(donnees["type_tribunal"])

    def test_tribunal_en_base_retrouve_par_type_et_ville(self):
        Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_TPI,
            ville="Casablanca",
            adresse="Adresse fournie par l'admin, a verifier.",
            source_verification="Site du ministere de la Justice, "
            "verifie le 2026-11-18.",
        )
        donnees = tribunal_competent("particulier", 20000, "casablanca")
        self.assertIsNotNone(donnees["tribunal"])
        self.assertEqual(donnees["tribunal"].ville, "Casablanca")

    def test_aucune_adresse_inventee_sans_tribunal_en_base(self):
        """Sans tribunal en base, le GPS ne renvoie aucune adresse."""
        donnees = tribunal_competent("particulier", 20000, "Oujda")
        self.assertIsNone(donnees["tribunal"])
