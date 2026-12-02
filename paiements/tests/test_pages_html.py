"""Tests des pages HTML de paiement : checkout, confirmation,
echec et lien direct vers le recu PDF confirme."""
from django.test import TestCase
from django.urls import reverse

from paiements.models import Paiement
from paiements.services import confirmer_paiement, initier_paiement
from paiements.tests.test_services_lot5 import creer_utilisateur


class PagesPaiementHtmlTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.client.force_login(self.citoyen)

    def test_checkout_affiche_recapitulatif(self):
        reponse = self.client.get(
            reverse("paiements:page_checkout"),
            {"type_abonnement": "citoyen_mensuel"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Recapitulatif du paiement")
        self.assertContains(reponse, "149")

    def test_checkout_cree_paiement_en_attente(self):
        reponse = self.client.post(
            reverse("paiements:page_checkout"),
            {
                "type_abonnement": "citoyen_mensuel",
                "moyen": "especes",
            },
        )
        paiement = Paiement.objects.get(utilisateur=self.citoyen)
        self.assertRedirects(
            reponse,
            reverse(
                "paiements:page_confirmation",
                args=[paiement.id],
            ),
        )
        self.assertEqual(paiement.statut, "en_attente")

    def test_confirmation_confirmee_affiche_lien_recu(self):
        resultat = initier_paiement(
            self.citoyen, "citoyen_mensuel", "CMI"
        )
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        confirmer_paiement(paiement, "CMI-REF-HTML-1")
        reponse = self.client.get(
            reverse(
                "paiements:page_confirmation",
                args=[paiement.id],
            )
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            reverse(
                "paiements:recu_paiement_pdf",
                args=[paiement.id],
            ),
        )
        recu = self.client.get(
            reverse(
                "paiements:recu_paiement_pdf",
                args=[paiement.id],
            )
        )
        self.assertEqual(recu.status_code, 200)
        self.assertEqual(recu["Content-Type"], "application/pdf")

    def test_echec_relie_abonnement(self):
        reponse = self.client.get(reverse("paiements:page_echec"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse, reverse("parcours:abonnement")
        )
