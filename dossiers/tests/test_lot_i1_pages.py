"""Tests du point I1 (page de depot F0 avec confirmation du texte avant analyse, lot I)."""

from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from communs.constantes import ROLE_CITOYEN
from comptes.models import Utilisateur


class TestPageDepotF0I1(TestCase):
    """Verifie l'affichage, l'extraction, le blocage sans confirmation et la confirmation."""

    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="citoyen.i1@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.url = reverse("dossiers:page_depot_f0")

    def test_get_page_depot_f0(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Depot de document (F0)")

    def test_extraction_puis_blocage_sans_confirmation_puis_confirmation(self):
        fichier = SimpleUploadedFile(
            "contrat_test.txt",
            b"Clause de solidarite entre les parties.",
            content_type="text/plain",
        )
        reponse_ext = self.client.post(
            self.url,
            {"action": "extraire", "fichier": fichier},
        )
        self.assertEqual(reponse_ext.status_code, 200)
        self.assertContains(reponse_ext, "Clause de solidarite entre les parties.")

        # Sans case cochee, le passage vers le Traducteur n'est pas valide
        reponse_sans_conf = self.client.post(
            self.url,
            {
                "action": "confirmer",
                "texte_extrait": "Clause de solidarite entre les parties.",
                "extraction_succes": "1",
                "extraction_methode": "texte_brut",
                "extraction_extension": "txt",
            },
        )
        self.assertEqual(reponse_sans_conf.status_code, 200)
        self.assertFalse(self.client.session.get("f0_texte_confirme_valide", False))

        # Avec confirmation explicite, redirection et texte confirme disponible
        reponse_conf = self.client.post(
            self.url,
            {
                "action": "confirmer",
                "texte_extrait": "Clause de solidarite entre les parties.",
                "confirmer_texte": "1",
                "extraction_succes": "1",
                "extraction_methode": "texte_brut",
                "extraction_extension": "txt",
            },
        )
        self.assertEqual(reponse_conf.status_code, 302)
        self.assertTrue(self.client.session.get("f0_texte_confirme_valide"))
        self.assertEqual(
            self.client.session.get("f0_texte_confirme"),
            "Clause de solidarite entre les parties.",
        )

    def test_echec_extraction_affiche_message_repli_manuel(self):
        with patch(
            "dossiers.views_f0_i1.extraire_texte_document_f0",
            return_value={
                "succes": False,
                "methode": "pypdf",
                "extension": "pdf",
                "texte_extrait": "",
                "confirmation_requise": True,
                "autorise_chainage_f1": False,
                "saisie_manuelle_proposee": True,
                "erreur_code": "texte_pdf_vide",
                "message": "L'extraction automatique du texte a echoue ou n'a retourne aucun texte exploitable.",
            },
        ):
            fichier = SimpleUploadedFile("vide.pdf", b"%PDF-1.4", content_type="application/pdf")
            reponse = self.client.post(
                self.url,
                {"action": "extraire", "fichier": fichier},
            )
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, "saisie manuelle")
