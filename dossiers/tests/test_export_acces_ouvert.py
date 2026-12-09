"""Export CSV/ICS du cockpit avocat : porte d'acces en acces ouvert.

Contexte : en production, le compte avocat de Moulay (« hamza », palier 1,
non verifie) recevait « Acces reserve aux avocats palier 3 verifies » sur
l'export CSV, alors que l'acces ouvert affiche « toutes les sections sont
visibles, quel que soit le palier ». En acces ouvert, tout avocat connecte
doit pouvoir exporter ; hors acces ouvert, la regle palier 3 verifie reste.
"""

from django.test import TestCase, override_settings
from django.urls import reverse

from communs.constantes import PALIER_1, ROLE_AVOCAT
from comptes.models import Avocat, Utilisateur


class TestExportAccesOuvert(TestCase):
    def setUp(self):
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.export.ouvert@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Avocat Export Ouvert",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_1,
            justificatif_barreau_verifie=False,
        )
        self.client.force_login(self.user_avocat)

    def test_csv_palier1_non_verifie_acces_ouvert_200(self):
        reponse = self.client.get(reverse("dossiers:export_dossiers_palier3"))
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.content.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"dossier;statut;ville;specialite;date_envoi", reponse.content)

    def test_ics_palier1_non_verifie_acces_ouvert_200(self):
        reponse = self.client.get(reverse("dossiers:export_calendrier_palier3"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(b"BEGIN:VCALENDAR", reponse.content)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_csv_palier1_non_verifie_hors_acces_ouvert_403(self):
        reponse = self.client.get(reverse("dossiers:export_dossiers_palier3"))
        self.assertEqual(reponse.status_code, 403)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_ics_palier1_non_verifie_hors_acces_ouvert_403(self):
        reponse = self.client.get(reverse("dossiers:export_calendrier_palier3"))
        self.assertEqual(reponse.status_code, 403)
