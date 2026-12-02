"""Tests de la passerelle SMS AdaSMS (chantier 2) : succes
simule, erreur fournisseur, identifiants absents (refus propre)
et fabrique. Les appels HTTP sont simules avec unittest.mock :
aucun envoi reel n'a lieu ici."""
import io
import json
import urllib.error
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from paiements.services_rappels import PasserelleSMS
from paiements.services_sms import (
    PasserelleSMSAdaSMS,
    passerelle_sms_configuree,
)

URL_TEST = "https://api.adasms.ma/v1"
CLE_TEST = "cle-simulee-pour-les-tests"
DESTINATAIRE = "+212600000001"
MESSAGE = "Votre abonnement Mizane expire dans 3 jours."


class ReponseSimulee:
    """Reponse HTTP simulee, utilisable en gestionnaire de
    contexte comme l'objet renvoye par urllib.request.urlopen."""

    def __init__(self, statut_http, corps):
        self.status = statut_http
        self._corps = corps

    def read(self):
        return self._corps

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _corps_succes():
    return json.dumps(
        {
            "success": True,
            "messageId": "3f6c2a91-5b7e-4d0a-9c1e-2b8f4e6d7a10",
            "status": "sent",
            "cost": "0.4900",
            "segments": 1,
            "encoding": "GSM7",
        }
    ).encode("utf-8")


class PasserelleSMSAdaSMSTests(SimpleTestCase):
    def _passerelle(self):
        return PasserelleSMSAdaSMS(
            url=URL_TEST, cle_api=CLE_TEST
        )

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_succes_simule(self, urlopen_simule):
        urlopen_simule.return_value = ReponseSimulee(
            202, _corps_succes()
        )
        succes, erreur = self._passerelle().envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertTrue(succes)
        self.assertEqual(erreur, "")
        requete = urlopen_simule.call_args.args[0]
        self.assertEqual(
            requete.full_url, URL_TEST + "/messages"
        )
        self.assertEqual(requete.method, "POST")
        self.assertEqual(
            requete.headers.get("X-api-key"), CLE_TEST
        )
        corps_envoye = json.loads(requete.data.decode("utf-8"))
        self.assertEqual(corps_envoye["to"], DESTINATAIRE)
        self.assertEqual(corps_envoye["text"], MESSAGE)
        self.assertEqual(corps_envoye["type"], "transactional")
        self.assertNotIn("from", corps_envoye)

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_succes_queued_accepte(self, urlopen_simule):
        corps = json.dumps(
            {"success": True, "status": "queued"}
        ).encode("utf-8")
        urlopen_simule.return_value = ReponseSimulee(202, corps)
        succes, erreur = self._passerelle().envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertTrue(succes)
        self.assertEqual(erreur, "")

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_expediteur_envoye_quand_configure(
        self, urlopen_simule
    ):
        urlopen_simule.return_value = ReponseSimulee(
            202, _corps_succes()
        )
        passerelle = PasserelleSMSAdaSMS(
            url=URL_TEST, cle_api=CLE_TEST, expediteur="Mizane"
        )
        succes, _ = passerelle.envoyer(DESTINATAIRE, MESSAGE)
        self.assertTrue(succes)
        corps_envoye = json.loads(
            urlopen_simule.call_args.args[0].data.decode("utf-8")
        )
        self.assertEqual(corps_envoye["from"], "Mizane")

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_erreur_fournisseur_credit_insuffisant(
        self, urlopen_simule
    ):
        corps = json.dumps(
            {
                "success": False,
                "message": "Solde insuffisant",
                "code": "INSUFFICIENT_CREDIT",
            }
        ).encode("utf-8")
        urlopen_simule.side_effect = urllib.error.HTTPError(
            URL_TEST + "/messages",
            402,
            "Payment Required",
            {},
            io.BytesIO(corps),
        )
        succes, erreur = self._passerelle().envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertFalse(succes)
        self.assertIn("402", erreur)
        self.assertIn("INSUFFICIENT_CREDIT", erreur)
        self.assertIn("Solde insuffisant", erreur)

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_erreur_fournisseur_sans_code_http(
        self, urlopen_simule
    ):
        corps = json.dumps(
            {
                "success": False,
                "message": "Numero hors Maroc",
                "code": "NON_MOROCCAN_NUMBER",
            }
        ).encode("utf-8")
        urlopen_simule.return_value = ReponseSimulee(200, corps)
        succes, erreur = self._passerelle().envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertFalse(succes)
        self.assertIn("NON_MOROCCAN_NUMBER", erreur)

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_reponse_non_json_refusee(self, urlopen_simule):
        urlopen_simule.return_value = ReponseSimulee(
            202, b"pas du json"
        )
        succes, erreur = self._passerelle().envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertFalse(succes)
        self.assertIn("AdaSMS", erreur)

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_erreur_reseau_sans_lever(self, urlopen_simule):
        urlopen_simule.side_effect = urllib.error.URLError(
            "connexion impossible"
        )
        succes, erreur = self._passerelle().envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertFalse(succes)
        self.assertIn("AdaSMS", erreur)

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_identifiants_absents_refus_propre(
        self, urlopen_simule
    ):
        passerelle = PasserelleSMSAdaSMS(url="", cle_api="")
        succes, erreur = passerelle.envoyer(
            DESTINATAIRE, MESSAGE
        )
        self.assertFalse(succes)
        self.assertIn("non configure", erreur)
        urlopen_simule.assert_not_called()

    @patch("paiements.services_sms.urllib.request.urlopen")
    def test_destinataire_ou_message_vide_refuse(
        self, urlopen_simule
    ):
        passerelle = self._passerelle()
        self.assertFalse(passerelle.envoyer("", MESSAGE)[0])
        self.assertFalse(passerelle.envoyer(DESTINATAIRE, "")[0])
        self.assertFalse(
            passerelle.envoyer(DESTINATAIRE, "   ")[0]
        )
        urlopen_simule.assert_not_called()


class FabriqueSMSTests(SimpleTestCase):
    @override_settings(
        MIZANE_ADASMS_URL=URL_TEST, MIZANE_ADASMS_CLE_API=CLE_TEST
    )
    def test_fabrique_retourne_adasms_si_configuree(self):
        passerelle = passerelle_sms_configuree()
        self.assertIsInstance(passerelle, PasserelleSMSAdaSMS)
        self.assertTrue(passerelle.est_configuree)

    @override_settings(
        MIZANE_ADASMS_URL="", MIZANE_ADASMS_CLE_API=""
    )
    def test_fabrique_retourne_abstraite_si_absente(self):
        passerelle = passerelle_sms_configuree()
        self.assertIsInstance(passerelle, PasserelleSMS)
        self.assertNotIsInstance(passerelle, PasserelleSMSAdaSMS)

    @override_settings(
        MIZANE_ADASMS_URL=URL_TEST, MIZANE_ADASMS_CLE_API=""
    )
    def test_fabrique_cle_absente_seule_refusee(self):
        passerelle = passerelle_sms_configuree()
        self.assertNotIsInstance(passerelle, PasserelleSMSAdaSMS)
