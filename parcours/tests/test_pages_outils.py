"""Tests des pages autonomes diagnostic, WhatsApp, alerte impact et preuves."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Citoyen
from corpus.models import AbonnementDomaineVeille, Domaine
from dossiers.models_passeport_preuves import FaitChronologique, PasseportPreuves
from parcours.models import FilWhatsAppGuide

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


class PagesOutilsTests(TestCase):
    def setUp(self):
        self.user = Utilisateur(email="citoyen.outils@example.ma", role="citoyen")
        self.user.set_password(MOT_DE_PASSE)
        self.user.save()
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user, nom_complet="Citoyen Outils"
        )
        self.domaine = Domaine.objects.create(slug="travail-outils", nom="Travail Outils")

    def test_pages_publiques_200(self):
        for nom, texte in [
            ("parcours:page_diagnostic", "Diagnostic unifié"),
            ("parcours:page_whatsapp", "WhatsApp guidée"),
            ("parcours:page_alerte_impact", "Alerte d'impact"),
            ("dossiers:page_passeport_preuves", "Passeport de preuves"),
        ]:
            reponse = self.client.get(reverse(nom))
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, texte)

    def test_whatsapp_connecte_traite_etape(self):
        self.client.force_login(self.user)
        reponse = self.client.post(reverse("parcours:page_whatsapp"), {"entree": "fr"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(FilWhatsAppGuide.objects.count(), 1)

    def test_alerte_impact_connecte_active_suivi(self):
        self.client.force_login(self.user)
        reponse = self.client.post(
            reverse("parcours:page_alerte_impact"),
            {"domaine_id": str(self.domaine.pk), "actif": "1"},
        )
        self.assertEqual(reponse.status_code, 200)
        abonnement = AbonnementDomaineVeille.objects.get()
        self.assertTrue(abonnement.actif)

    def test_passeport_preuves_cree_et_ajoute_fait(self):
        self.client.force_login(self.user)
        reponse = self.client.post(
            reverse("dossiers:page_passeport_preuves"),
            {
                "action": "creer",
                "titre": "Dossier test",
                "type_situation": "travail",
                "domaine_id": str(self.domaine.pk),
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        passeport = PasseportPreuves.objects.get()
        reponse = self.client.post(
            reverse("dossiers:page_passeport_preuves"),
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "2026-11-25",
                "intitule": "Premier fait",
                "description": "Description factuelle",
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(FaitChronologique.objects.count(), 1)
