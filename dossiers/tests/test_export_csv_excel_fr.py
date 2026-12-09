"""Export CSV lisible par Excel en locale francaise (point-virgule + BOM).

Contexte : l'export du cockpit avocat s'ouvrait dans Excel en une seule
colonne, la cellule A1 contenant « dossier,statut,ville,specialite,
date_envoi » d'un bloc. Cause : separateur virgule alors qu'Excel
francais decoupe sur le point-virgule, et pas de BOM UTF-8.
"""

import csv
import io

from django.test import TestCase
from django.utils import timezone

from communs.constantes import DOSSIER_ACCEPTE, PALIER_3, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Specialite, Utilisateur
from dossiers.models import AlerteDelai, DossierF8
from dossiers.services_palier3 import (
    exporter_calendrier_ics_palier3,
    exporter_dossiers_csv_palier3,
)


class TestExportCsvExcelFrancais(TestCase):
    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.csvfr@example.com", password="MotDePasseTest123!", role=ROLE_CITOYEN
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen, nom_complet="Citoyen CsvFr", ville="Casablanca"
        )
        self.specialite = Specialite.objects.create(nom="Baux")
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.csvfr@example.com", password="MotDePasseTest123!", role=ROLE_AVOCAT
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Avocat CsvFr",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_3,
            justificatif_barreau_verifie=True,
        )
        self.avocat.specialites.add(self.specialite)
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            specialite=self.specialite,
            titre="Dossier CsvFr",
            ville="Casablanca",
            faits_resumes="Faits.",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )

    def test_csv_commence_par_bom_utf8(self):
        contenu = exporter_dossiers_csv_palier3(self.avocat)
        self.assertTrue(contenu.startswith("\ufeff"))

    def test_csv_separateur_point_virgule_et_5_colonnes(self):
        contenu = exporter_dossiers_csv_palier3(self.avocat)
        self.assertNotIn("dossier,statut,ville,specialite,date_envoi", contenu)
        lignes = list(csv.reader(io.StringIO(contenu.lstrip("\ufeff")), delimiter=";"))
        self.assertEqual(
            lignes[0], ["dossier", "statut", "ville", "specialite", "date_envoi"]
        )
        self.assertEqual(len(lignes), 2)
        for ligne in lignes:
            self.assertEqual(len(ligne), 5)
        self.assertEqual(lignes[1][0], str(self.dossier.id))
        self.assertEqual(lignes[1][2], "Casablanca")
        self.assertEqual(lignes[1][3], "Baux")

    def test_csv_vide_garde_en_tete_en_5_colonnes(self):
        DossierF8.objects.all().delete()
        contenu = exporter_dossiers_csv_palier3(self.avocat)
        lignes = list(csv.reader(io.StringIO(contenu.lstrip("\ufeff")), delimiter=";"))
        self.assertEqual(len(lignes), 1)
        self.assertEqual(
            lignes[0], ["dossier", "statut", "ville", "specialite", "date_envoi"]
        )

    def test_ics_reste_correct(self):
        AlerteDelai.objects.create(
            avocat=self.avocat,
            dossier=self.dossier,
            libelle="Audience",
            date_limite=timezone.now() + timezone.timedelta(days=2),
        )
        contenu = exporter_calendrier_ics_palier3(self.avocat)
        self.assertTrue(contenu.startswith("BEGIN:VCALENDAR"))
        self.assertIn("BEGIN:VEVENT", contenu)
        self.assertIn("END:VEVENT", contenu)
        self.assertTrue(contenu.rstrip("\r\n").endswith("END:VCALENDAR"))
        self.assertIn("\r\n", contenu)
