"""Tests de la passerelle WhatsApp Cloud (Meta).

Aucun envoi reel : HTTP est simule avec unittest.mock.
Le token de test "TOKEN-TEST" est une chaine factice locale,
jamais un vrai secret, jamais envoyee nulle part.
"""
import io
import json
import urllib.error
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from paiements.services_rappels import PasserelleWhatsApp
from paiements.services_whatsapp import (
    TEMPLATE_DEFAUT,
    PasserelleWhatsAppCloud,
    passerelle_whatsapp_configuree,
)

REGLAGES_CONFIGURES = {
    "MIZANE_WHATSAPP_TOKEN": "TOKEN-TEST",
    "MIZANE_WHATSAPP_NUMERO_ID": "123456789012345",
    "MIZANE_WHATSAPP_TEMPLATE": "mizane_rappel_j3",
}
MESSAGE_RAPPEL = (
    "Votre abonnement Mizane expire dans 3 jours."
)


def _reponse_succes():
    """Reponse simulee Meta : HTTP 200 avec identifiant wamid."""
    reponse = MagicMock()
    reponse.status = 200
    reponse.read.return_value = json.dumps(
        {"messages": [{"id": "wamid.TEST123"}]}
    ).encode("utf-8")
    reponse.__enter__.return_value = reponse
    return reponse


class PasserelleWhatsAppCloudTests(SimpleTestCase):
    @override_settings(**REGLAGES_CONFIGURES)
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_succes_simule_envoie_template(self, urlopen_simule):
        urlopen_simule.return_value = _reponse_succes()
        passerelle = PasserelleWhatsAppCloud()
        succes, erreur = passerelle.envoyer(
            "+212 6 12 34 56 78", MESSAGE_RAPPEL
        )
        self.assertTrue(succes)
        self.assertEqual(erreur, "")
        requete = urlopen_simule.call_args[0][0]
        self.assertEqual(
            requete.full_url,
            "https://graph.facebook.com/v26.0/"
            "123456789012345/messages",
        )
        self.assertEqual(
            requete.get_header("Authorization"),
            "Bearer TOKEN-TEST",
        )
        corps = json.loads(requete.data.decode("utf-8"))
        self.assertEqual(corps["messaging_product"], "whatsapp")
        self.assertEqual(corps["to"], "212612345678")
        self.assertEqual(corps["type"], "template")
        self.assertEqual(
            corps["template"]["name"], "mizane_rappel_j3"
        )
        self.assertEqual(
            corps["template"]["language"]["code"], "fr"
        )
        parametres = corps["template"]["components"][0][
            "parameters"
        ]
        self.assertEqual(
            parametres, [{"type": "text", "text": MESSAGE_RAPPEL}]
        )

    @override_settings(**REGLAGES_CONFIGURES)
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_succes_sans_identifiant_refuse(self, urlopen_simule):
        reponse = MagicMock()
        reponse.status = 200
        reponse.read.return_value = b"{}"
        reponse.__enter__.return_value = reponse
        urlopen_simule.return_value = reponse
        succes, erreur = PasserelleWhatsAppCloud().envoyer(
            "212612345678", MESSAGE_RAPPEL
        )
        self.assertFalse(succes)
        self.assertIn("sans identifiant", erreur)

    @override_settings(**REGLAGES_CONFIGURES)
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_erreur_meta_http(self, urlopen_simule):
        corps_erreur = json.dumps(
            {
                "error": {
                    "message": "Template does not exist",
                    "code": 132001,
                }
            }
        ).encode("utf-8")
        urlopen_simule.side_effect = urllib.error.HTTPError(
            "https://graph.facebook.com",
            400,
            "Bad Request",
            None,
            io.BytesIO(corps_erreur),
        )
        succes, erreur = PasserelleWhatsAppCloud().envoyer(
            "212612345678", MESSAGE_RAPPEL
        )
        self.assertFalse(succes)
        self.assertIn("400", erreur)
        self.assertIn("Template does not exist", erreur)

    @override_settings(**REGLAGES_CONFIGURES)
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_erreur_reseau(self, urlopen_simule):
        urlopen_simule.side_effect = urllib.error.URLError(
            "connexion echouee"
        )
        succes, erreur = PasserelleWhatsAppCloud().envoyer(
            "212612345678", MESSAGE_RAPPEL
        )
        self.assertFalse(succes)
        self.assertIn("reseau", erreur)

    @override_settings(
        MIZANE_WHATSAPP_TOKEN="",
        MIZANE_WHATSAPP_NUMERO_ID="123456789012345",
        MIZANE_WHATSAPP_TEMPLATE="mizane_rappel_j3",
    )
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_token_absent_refus_propre(self, urlopen_simule):
        succes, erreur = PasserelleWhatsAppCloud().envoyer(
            "212612345678", MESSAGE_RAPPEL
        )
        self.assertFalse(succes)
        self.assertIn("MIZANE_WHATSAPP_TOKEN", erreur)
        urlopen_simule.assert_not_called()

    @override_settings(
        MIZANE_WHATSAPP_TOKEN="TOKEN-TEST",
        MIZANE_WHATSAPP_NUMERO_ID="",
        MIZANE_WHATSAPP_TEMPLATE="mizane_rappel_j3",
    )
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_numero_absent_refus_propre(self, urlopen_simule):
        succes, erreur = PasserelleWhatsAppCloud().envoyer(
            "212612345678", MESSAGE_RAPPEL
        )
        self.assertFalse(succes)
        self.assertIn("MIZANE_WHATSAPP_NUMERO_ID", erreur)
        urlopen_simule.assert_not_called()

    @override_settings(**REGLAGES_CONFIGURES)
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_destinataire_invalide_refus_propre(
        self, urlopen_simule
    ):
        for destinataire in ("", "   ", "abc"):
            succes, erreur = PasserelleWhatsAppCloud().envoyer(
                destinataire, MESSAGE_RAPPEL
            )
            self.assertFalse(succes)
            self.assertTrue(erreur)
        urlopen_simule.assert_not_called()

    @override_settings(**REGLAGES_CONFIGURES)
    @patch("paiements.services_whatsapp.urllib.request.urlopen")
    def test_template_par_defaut_documente(self, urlopen_simule):
        urlopen_simule.return_value = _reponse_succes()
        with override_settings(MIZANE_WHATSAPP_TEMPLATE=""):
            succes, _ = PasserelleWhatsAppCloud().envoyer(
                "212612345678", MESSAGE_RAPPEL
            )
        self.assertTrue(succes)
        requete = urlopen_simule.call_args[0][0]
        corps = json.loads(requete.data.decode("utf-8"))
        self.assertEqual(corps["template"]["name"], TEMPLATE_DEFAUT)
        self.assertEqual(TEMPLATE_DEFAUT, "mizane_rappel_j3")

    def test_est_sous_classe_passerelle_whatsapp(self):
        self.assertTrue(
            issubclass(
                PasserelleWhatsAppCloud, PasserelleWhatsApp
            )
        )


class FabriqueWhatsAppTests(SimpleTestCase):
    @override_settings(**REGLAGES_CONFIGURES)
    def test_fabrique_avec_token_retourne_cloud(self):
        passerelle = passerelle_whatsapp_configuree()
        self.assertIsInstance(passerelle, PasserelleWhatsAppCloud)

    @override_settings(
        MIZANE_WHATSAPP_TOKEN="",
        MIZANE_WHATSAPP_NUMERO_ID="123456789012345",
        MIZANE_WHATSAPP_TEMPLATE="mizane_rappel_j3",
    )
    def test_fabrique_sans_token_retourne_abstraite(self):
        passerelle = passerelle_whatsapp_configuree()
        self.assertIsInstance(passerelle, PasserelleWhatsApp)
        self.assertNotIsInstance(
            passerelle, PasserelleWhatsAppCloud
        )
