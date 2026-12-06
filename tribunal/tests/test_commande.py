"""Tests de la commande d'import admin des tribunaux."""
import os
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from tribunal.models import Tribunal

EN_TETE = (
    "type_tribunal,ville,adresse,telephone,source_verification\n"
)


class ImporterTribunauxTests(TestCase):
    def _fichier_csv(self, contenu):
        fichier = tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        )
        fichier.write(contenu)
        fichier.close()
        self.addCleanup(os.unlink, fichier.name)
        return fichier.name

    def test_import_valide_cree_tribunal_verifie(self):
        chemin = self._fichier_csv(
            EN_TETE
            + "tpi,Rabat,Adresse fournie par l'admin,0537000000,"
            "Site du ministere de la Justice, verifie le 2026-11-18.\n"
        )
        call_command("importer_tribunaux", fichier=chemin)
        tribunal = Tribunal.objects.get(ville="Rabat")
        self.assertTrue(tribunal.verifie)
        self.assertEqual(
            tribunal.adresse, "Adresse fournie par l'admin"
        )

    def test_import_sans_source_refuse(self):
        """Aucune donnee non verifiee n'entre dans la base."""
        chemin = self._fichier_csv(
            EN_TETE + "tpi,Casablanca,Une adresse,0522000000,\n"
        )
        call_command("importer_tribunaux", fichier=chemin)
        self.assertEqual(Tribunal.objects.count(), 0)

    def test_import_adresse_vide_acceptee_mais_non_verifiee(self):
        """Adresse vide admise, affichee comme donnee manquante."""
        chemin = self._fichier_csv(
            EN_TETE
            + "commerce,Tanger,,0522000000,"
            "Decret de carte judiciaire, verifie le 2026-11-18.\n"
        )
        call_command("importer_tribunaux", fichier=chemin)
        tribunal = Tribunal.objects.get(ville="Tanger")
        self.assertEqual(tribunal.adresse, "")
        self.assertFalse(tribunal.verifie)
        self.assertEqual(
            tribunal.adresse_affichee,
            "adresse non verifiee, donnee manquante signalee",
        )

    def test_import_idempotent(self):
        chemin = self._fichier_csv(
            EN_TETE
            + "tpi,Fes,Adresse fournie par l'admin,,"
            "Site du ministere de la Justice, verifie le 2026-11-18.\n"
        )
        call_command("importer_tribunaux", fichier=chemin)
        call_command("importer_tribunaux", fichier=chemin)
        self.assertEqual(Tribunal.objects.count(), 1)

    def test_import_type_inconnu_refuse(self):
        chemin = self._fichier_csv(
            EN_TETE
            + "supreme,Casablanca,Adresse,,"
            "Site du ministere de la Justice.\n"
        )
        call_command("importer_tribunaux", fichier=chemin)
        self.assertEqual(Tribunal.objects.count(), 0)

    def test_import_en_tete_invalide_refuse(self):
        chemin = self._fichier_csv("type,ville\ntpi,Rabat\n")
        with self.assertRaises(Exception):
            call_command("importer_tribunaux", fichier=chemin)
        self.assertEqual(Tribunal.objects.count(), 0)

    def test_brouillon_carte_judiciaire_importable_sans_adresse(self):
        chemin = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "tribunaux-carte-judiciaire-brouillon.csv"
        )
        call_command("importer_tribunaux", fichier=str(chemin))
        self.assertEqual(Tribunal.objects.count(), 142)
        self.assertEqual(
            Tribunal.objects.filter(type_tribunal="tpi").count(), 87
        )
        self.assertEqual(
            Tribunal.objects.filter(type_tribunal="cour_appel").count(), 24
        )
        self.assertEqual(
            Tribunal.objects.filter(type_tribunal="commerce").count(), 10
        )
        self.assertEqual(
            Tribunal.objects.filter(type_tribunal="administratif").count(), 10
        )
        self.assertEqual(Tribunal.objects.exclude(adresse="").count(), 110)
        self.assertFalse(Tribunal.objects.exclude(telephone="").exists())
        self.assertEqual(Tribunal.objects.filter(verifie=True).count(), 110)
