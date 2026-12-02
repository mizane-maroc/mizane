"""Tests Mobile Money P0 : lien bien forme, QR SVG, decodage
reel du QR avec zxingcpp, endpoints lien et QR.
"""
import io
import json
import xml.etree.ElementTree as ET

import qrcode
import zxingcpp
from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from comptes.models import JetonAPI
from paiements.models import Paiement
from paiements.services import confirmer_paiement, initier_paiement
from paiements.services_mobile_money import (
    generer_lien_paiement_mobile_money,
    generer_qr_svg,
)
from paiements.tests.test_services_lot5 import creer_utilisateur


class BaseMobileMoneyTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )

    def _paiement(self, utilisateur=None, moyen="mobile_money"):
        """Paiement en attente, formule citoyen mensuel, 149 DH."""
        resultat = initier_paiement(
            utilisateur or self.citoyen,
            "citoyen_mensuel",
            moyen,
        )
        self.assertEqual(resultat["statut"], "EN_ATTENTE")
        return Paiement.objects.get(id=resultat["paiement_id"])

    def _jeton(self, utilisateur=None):
        _, cle = JetonAPI.emettre(
            utilisateur or self.citoyen, nom="test"
        )
        return cle


class LienEtQrTests(BaseMobileMoneyTests):
    def test_lien_bien_forme_montant_exact(self):
        paiement = self._paiement()
        lien = generer_lien_paiement_mobile_money(paiement)
        base = settings.MIZANE_URL_AGREGATEUR_PAIEMENT
        self.assertTrue(lien.startswith(base + "?"))
        self.assertIn("?", lien)
        self.assertIn("commande=%s" % paiement.id, lien)
        self.assertIn(
            "montant=%s" % paiement.montant, lien
        )
        self.assertIn("devise=MAD", lien)

    def test_lien_base_vide_erreur_explicite(self):
        paiement = self._paiement()
        with override_settings(
            MIZANE_URL_AGREGATEUR_PAIEMENT=""
        ):
            with self.assertRaises(ValueError):
                generer_lien_paiement_mobile_money(paiement)

    def test_qr_svg_valide_xml(self):
        paiement = self._paiement()
        lien = generer_lien_paiement_mobile_money(paiement)
        svg = generer_qr_svg(lien)
        texte = svg if isinstance(svg, str) else svg.decode("utf-8")
        self.assertTrue(texte.strip())
        self.assertIn("<svg", texte)
        ET.fromstring(texte)

    def test_qr_decode_reel_zxingcpp(self):
        paiement = self._paiement()
        lien = generer_lien_paiement_mobile_money(paiement)
        image = qrcode.make(lien)
        tampon = io.BytesIO()
        image.save(tampon, format="PNG")
        tampon.seek(0)
        resultat = zxingcpp.read_barcode(Image.open(tampon))
        self.assertIsNotNone(resultat)
        self.assertEqual(resultat.text, lien)


class MobileMoneyEndpointsTests(BaseMobileMoneyTests):
    def test_endpoint_lien_200(self):
        paiement = self._paiement()
        url = reverse(
            "paiements:mobile_money_lien", args=[paiement.id]
        )
        reponse = self.client.get(
            url,
            HTTP_AUTHORIZATION="Token %s" % self._jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["paiement_id"], paiement.id)
        self.assertEqual(contenu["montant_dh"], 149.0)
        self.assertEqual(
            contenu["lien_paiement"],
            generer_lien_paiement_mobile_money(paiement),
        )
        self.assertTrue(
            contenu["qr_svg_url"].endswith("/qr.svg")
        )

    def test_endpoint_qr_200_svg(self):
        paiement = self._paiement()
        url = reverse(
            "paiements:mobile_money_qr", args=[paiement.id]
        )
        reponse = self.client.get(
            url,
            HTTP_AUTHORIZATION="Token %s" % self._jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse["Content-Type"], "image/svg+xml"
        )
        ET.fromstring(reponse.content)

    def test_endpoint_sans_jeton_401(self):
        paiement = self._paiement()
        url = reverse(
            "paiements:mobile_money_lien", args=[paiement.id]
        )
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 401)

    def test_endpoint_non_proprietaire_404(self):
        paiement = self._paiement()
        autre = creer_utilisateur("autre@example.com", "citoyen")
        url = reverse(
            "paiements:mobile_money_lien", args=[paiement.id]
        )
        reponse = self.client.get(
            url,
            HTTP_AUTHORIZATION="Token %s" % self._jeton(autre),
        )
        self.assertEqual(reponse.status_code, 404)

    def test_endpoint_mauvais_moyen_400(self):
        paiement = self._paiement(moyen="CMI")
        url = reverse(
            "paiements:mobile_money_lien", args=[paiement.id]
        )
        reponse = self.client.get(
            url,
            HTTP_AUTHORIZATION="Token %s" % self._jeton(),
        )
        self.assertEqual(reponse.status_code, 400)

    def test_endpoint_paiement_confirme_400(self):
        paiement = self._paiement()
        confirmer_paiement(paiement, "MM-REF-1")
        url = reverse(
            "paiements:mobile_money_lien", args=[paiement.id]
        )
        reponse = self.client.get(
            url,
            HTTP_AUTHORIZATION="Token %s" % self._jeton(),
        )
        self.assertEqual(reponse.status_code, 400)
