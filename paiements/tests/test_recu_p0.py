"""Tests du recu PDF unique P0 : unicite, contenu lisible,
rejeu par l'endpoint si le fichier manque.
"""
import io
import re

from django.test import TestCase
from django.urls import reverse
from pypdf import PdfReader

from paiements.models import Paiement, RecuPaiement
from paiements.services import confirmer_paiement, initier_paiement
from paiements.services_recu import assurer_recu
from paiements.tests.test_services_lot5 import creer_utilisateur


class BaseRecuTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )

    def _paiement_confirme(self, utilisateur=None):
        """Paiement citoyen mensuel confirme, 149 DH."""
        resultat = initier_paiement(
            utilisateur or self.citoyen, "citoyen_mensuel", "CMI"
        )
        self.assertEqual(resultat["statut"], "EN_ATTENTE")
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        confirme = confirmer_paiement(paiement, "CMI-REF-REC-1")
        self.assertEqual(confirme["statut"], "ACTIF")
        paiement.refresh_from_db()
        return paiement


class AssurerRecuTests(BaseRecuTests):
    def test_unicite_deux_appels_meme_recu(self):
        paiement = self._paiement_confirme()
        premier = assurer_recu(paiement)
        deuxieme = assurer_recu(paiement)
        self.assertEqual(premier.pk, deuxieme.pk)
        self.assertEqual(premier.numero, deuxieme.numero)
        self.assertEqual(
            RecuPaiement.objects.filter(
                paiement=paiement
            ).count(),
            1,
        )

    def test_numero_format_date_confirmation_et_id(self):
        paiement = self._paiement_confirme()
        recu = assurer_recu(paiement)
        date_attendue = paiement.confirme_le.strftime("%Y%m%d")
        attendu = "R-%s-%08d" % (date_attendue, paiement.id)
        self.assertEqual(recu.numero, attendu)
        self.assertTrue(
            re.match(r"^R-\d{8}-\d{8}$", recu.numero)
        )

    def test_pdf_lisible_contenu_sans_tiret(self):
        paiement = self._paiement_confirme()
        recu = assurer_recu(paiement)
        with recu.pdf.open("rb") as fichier:
            donnees = fichier.read()
        self.assertTrue(donnees.startswith(b"%PDF"))
        lecteur = PdfReader(io.BytesIO(donnees))
        texte = "\n".join(
            page.extract_text() or ""
            for page in lecteur.pages
        )
        self.assertIn(recu.numero, texte)
        self.assertIn(str(paiement.montant), texte)
        self.assertIn("Recu de paiement Mizane", texte)
        self.assertNotIn("\u2014", texte)
        self.assertNotIn("\u2013", texte)


class RecuEndpointTests(BaseRecuTests):
    def test_endpoint_rejeu_si_fichier_supprime(self):
        paiement = self._paiement_confirme()
        recu = assurer_recu(paiement)
        url = reverse(
            "paiements:recu_paiement_pdf", args=[paiement.id]
        )
        self.client.force_login(self.citoyen)
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse["Content-Type"], "application/pdf"
        )
        stockage = recu.pdf.storage
        numero = recu.numero
        stockage.delete(recu.pdf.name)
        self.assertFalse(stockage.exists(recu.pdf.name))
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        recu.refresh_from_db()
        self.assertEqual(recu.numero, numero)
        self.assertTrue(stockage.exists(recu.pdf.name))
        self.assertEqual(
            RecuPaiement.objects.filter(
                paiement=paiement
            ).count(),
            1,
        )

    def test_endpoint_non_proprietaire_404(self):
        paiement = self._paiement_confirme()
        assurer_recu(paiement)
        autre = creer_utilisateur("autre@example.com", "citoyen")
        self.client.force_login(autre)
        url = reverse(
            "paiements:recu_paiement_pdf", args=[paiement.id]
        )
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 404)

    def test_endpoint_paiement_non_confirme_404(self):
        resultat = initier_paiement(
            self.citoyen, "citoyen_mensuel", "CMI"
        )
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        self.client.force_login(self.citoyen)
        url = reverse(
            "paiements:recu_paiement_pdf", args=[paiement.id]
        )
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 404)
