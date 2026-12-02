"""Tests du modele Tribunal (Lot 2, GPS tribunal)."""
from django.test import TestCase

from tribunal.models import Tribunal


class TribunalModeleTests(TestCase):
    def test_base_demarrage_vide(self):
        """La base demarre vide : aucun tribunal ne preexiste."""
        self.assertEqual(Tribunal.objects.count(), 0)

    def test_tribunal_sans_adresse_non_verifie(self):
        """Une adresse absente reste vide, jamais remplie par defaut."""
        tribunal = Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_TPI,
            ville="Casablanca",
            source_verification="Decret de carte judiciaire, a preciser.",
        )
        self.assertEqual(tribunal.adresse, "")
        self.assertFalse(tribunal.verifie)
        self.assertEqual(
            tribunal.adresse_affichee,
            "adresse non verifiee, donnee manquante signalee",
        )

    def test_tribunal_verifie_avec_adresse_et_source(self):
        """Adresse et source renseignees : le tribunal est verifie."""
        tribunal = Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_TPI,
            ville="Rabat",
            adresse="Adresse fournie par l'admin, a verifier.",
            telephone="0537000000",
            source_verification="Site du ministere de la Justice, "
            "verifie le 2026-11-18.",
        )
        self.assertTrue(tribunal.verifie)
        self.assertEqual(
            tribunal.adresse_affichee,
            "Adresse fournie par l'admin, a verifier.",
        )

    def test_tribunal_sans_source_reste_non_verifie(self):
        """Une adresse sans source de verification ne vaut pas preuve."""
        tribunal = Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_COMMERCE,
            ville="Tanger",
            adresse="Adresse fournie par l'admin, a verifier.",
        )
        self.assertFalse(tribunal.verifie)

    def test_unicite_type_ville(self):
        """Un seul enregistrement par (type, ville)."""
        Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_TPI, ville="Fes"
        )
        with self.assertRaises(Exception):
            Tribunal.objects.create(
                type_tribunal=Tribunal.TYPE_TPI, ville="Fes"
            )
