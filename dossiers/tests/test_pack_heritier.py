from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from comptes.models import Citoyen
from dossiers.models import Passeport


class PackHeritierTests(TestCase):
    def test_pack_et_export(self):
        utilisateur = get_user_model().objects.create_user(email="c@test.ma", password="x")
        citoyen = Citoyen.objects.create(utilisateur=utilisateur)
        Passeport.objects.create(citoyen=citoyen, personne_confiance_nom="Amina")
        self.client.force_login(utilisateur)
        reponse = self.client.get(reverse("dossiers:page_pack_heritier"))
        self.assertEqual(reponse.status_code, 200)
        reponse = self.client.get(reverse("dossiers:export_passeport"), {"langue": "en"})
        self.assertContains(reponse, "Legal passport")
        reponse = self.client.get(reverse("dossiers:page_reception_mre"))
        self.assertEqual(reponse.status_code, 200)

    def test_pack_lit_fichier_avant_enregistrement(self):
        utilisateur = get_user_model().objects.create_user(email="f@test.ma", password="x")
        citoyen = Citoyen.objects.create(utilisateur=utilisateur)
        self.client.force_login(utilisateur)
        fichier = SimpleUploadedFile(
            "titre.txt",
            "Titre de propriete numero 123.".encode("utf-8"),
            content_type="text/plain",
        )
        reponse = self.client.post(
            reverse("dossiers:page_pack_heritier"),
            {"action": "extraire", "fichier": fichier},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Titre de propriete numero 123")
        self.assertContains(reponse, "Je confirme que le texte lu est correct")
        self.assertFalse(Passeport.objects.filter(citoyen=citoyen).exists())

        reponse = self.client.post(
            reverse("dossiers:page_pack_heritier"),
            {
                "action": "enregistrer",
                "personne_confiance_nom": "Amina",
                "personne_confiance_contact": "0600",
                "dossier_prepare": "Document joint : titre.txt\nTitre de propriete numero 123.",
                "extraction_en_cours": "1",
                "confirmer_texte": "1",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        passeport = Passeport.objects.get(citoyen=citoyen)
        self.assertIn("Titre de propriete numero 123", passeport.dossier_prepare)


class PagesLegalesTests(TestCase):
    def test_pages(self):
        for nom in ("parcours:page_mentions_legales", "parcours:page_premier_pas", "parcours:page_radar_delais", "parcours:page_checklist_mre"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)
