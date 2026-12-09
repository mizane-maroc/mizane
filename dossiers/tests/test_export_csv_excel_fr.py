"""Export CSV lisible par Excel en locale francaise (point-virgule + BOM).

Contexte : l'export du cockpit avocat s'ouvrait dans Excel en une seule
colonne, la cellule A1 contenant « dossier,statut,ville,specialite,
date_envoi » d'un bloc. Cause : separateur virgule alors qu'Excel
francais decoupe sur le point-virgule, et pas de BOM UTF-8.
"""

import csv
import io
from datetime import timezone as fuseau_utc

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

    def test_ics_dossier_accepte_produit_vevent_avec_bonne_date(self):
        # Cause du defaut 4 (9 decembre 2026) : le cockpit affichait
        # la limite F8 du dossier accepte, mais l'export ICS ne
        # listait que les AlerteDelai : calendrier vide (77 octets).
        self.dossier.refresh_from_db()
        self.assertIsNotNone(self.dossier.date_limite_acceptation)
        contenu = exporter_calendrier_ics_palier3(self.avocat)
        debut_attendu = self.dossier.date_limite_acceptation.astimezone(
            fuseau_utc.utc
        ).strftime("%Y%m%dT%H%M%SZ")
        self.assertIn(f"UID:mizane-dossier-{self.dossier.id}@mizane", contenu)
        self.assertIn(f"DTSTART:{debut_attendu}", contenu)
        self.assertIn("DTEND:", contenu)
        self.assertIn("SUMMARY:Limite d'acceptation : Dossier CsvFr", contenu)
        self.assertIn(
            "DESCRIPTION:Dossier Mizane : Dossier CsvFr (Accepte)",
            contenu,
        )

    def test_ics_dossier_en_attente_aussi_inclus(self):
        DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            specialite=self.specialite,
            titre="Dossier en attente",
            ville="Rabat",
            faits_resumes="Faits.",
            statut="nouveau",
            consentement=True,
        )
        contenu = exporter_calendrier_ics_palier3(self.avocat)
        self.assertIn("SUMMARY:Limite d'acceptation : Dossier en attente", contenu)

    def test_ics_alertes_actives_toujours_presentes(self):
        alerte = AlerteDelai.objects.create(
            avocat=self.avocat,
            dossier=self.dossier,
            libelle="Audience, salle 3 ; confirmer",
            date_limite=timezone.now() + timezone.timedelta(days=2),
        )
        contenu = exporter_calendrier_ics_palier3(self.avocat)
        self.assertIn(f"UID:mizane-alerte-{alerte.id}@mizane", contenu)
        self.assertIn("SUMMARY:Audience\\, salle 3 \\; confirmer", contenu)
        self.assertEqual(contenu.count("BEGIN:VEVENT"), 2)

    def test_ics_summary_echappe_sans_casser_la_structure(self):
        DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            specialite=self.specialite,
            titre="Dossier, test ; urgent \\ relance",
            ville="Casablanca",
            faits_resumes="Faits.",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )
        contenu = exporter_calendrier_ics_palier3(self.avocat)
        self.assertIn(
            "SUMMARY:Limite d'acceptation : Dossier\\, test \\; urgent "
            "\\\\ relance",
            contenu,
        )
        for ligne in contenu.split("\r\n"):
            if not ligne.startswith("SUMMARY:"):
                continue
            corps = ligne[len("SUMMARY:"):]
            corps = (
                corps.replace("\\\\", "").replace("\\,", "").replace("\\;", "")
            )
            self.assertNotIn(",", corps)
            self.assertNotIn(";", corps)

    def test_ics_vide_quand_rien_a_signaler(self):
        DossierF8.objects.all().delete()
        AlerteDelai.objects.all().delete()
        contenu = exporter_calendrier_ics_palier3(self.avocat)
        self.assertTrue(contenu.startswith("BEGIN:VCALENDAR"))
        self.assertNotIn("BEGIN:VEVENT", contenu)
        self.assertTrue(contenu.rstrip("\r\n").endswith("END:VCALENDAR"))
