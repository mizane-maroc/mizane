"""Tests du parcours guide WhatsApp en simulation (paquet 3).

Livraison de dev3, integree telle quelle le 21 novembre 2026 :
elle passe contre le service corrige (reprise d'un fil abandonne,
noms d'URL reels derriere le mock de reverse).
"""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from moteur.models import SessionDiagnostic
from parcours.models import FilWhatsAppGuide, TraceEnvoiWhatsAppGuide
from parcours.services_whatsapp_guide import (
    PasserelleWhatsAppSimulation,
    abandonner_fil,
    basculer_vers_web_mobile,
    obtenir_ou_reprendre_fil,
    reculer_etape,
    reprendre_fil,
    traiter_etape_whatsapp,
)
from paiements.services_whatsapp import PasserelleWhatsAppCloud

Utilisateur = get_user_model()


class PasserelleBidonSimulation(PasserelleWhatsAppSimulation):
    pass


class ParcoursWhatsAppGuideTests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="whatsapp.guide@mizane.ma",
            password="MotDePasseTest123!",
            telephone="+212600000000",
        )

    def test_parcours_darija_avec_retour_et_reprise(self):
        passerelle = PasserelleBidonSimulation()
        fil = obtenir_ou_reprendre_fil(self.utilisateur)
        traiter_etape_whatsapp(fil, "3", passerelle)
        self.assertEqual(fil.langue, "dar")
        reculer_etape(fil)
        self.assertEqual(
            fil.etape_courante, FilWhatsAppGuide.ETAPE_ACCUEIL_LANGUE
        )
        traiter_etape_whatsapp(fil, "dar", passerelle)
        self.assertEqual(fil.langue, "dar")

        abandonner_fil(fil)
        fil_repris = obtenir_ou_reprendre_fil(self.utilisateur)
        self.assertEqual(fil_repris.pk, fil.pk)
        reprendre_fil(fil_repris)
        self.assertEqual(fil_repris.statut, FilWhatsAppGuide.STATUT_EN_COURS)
        self.assertGreaterEqual(
            TraceEnvoiWhatsAppGuide.objects.filter(fil=fil).count(), 2
        )

    def test_aucun_appel_reel_meta_sans_token(self):
        passerelle_cloud = PasserelleWhatsAppCloud()
        with patch(
            "paiements.services_whatsapp.urllib.request.urlopen"
        ) as mock_urlopen:
            fil = obtenir_ou_reprendre_fil(self.utilisateur)
            traiter_etape_whatsapp(fil, "fr", passerelle_cloud)
            mock_urlopen.assert_not_called()
        self.assertEqual(
            TraceEnvoiWhatsAppGuide.objects.filter(fil=fil).count(), 1
        )
        self.assertEqual(SessionDiagnostic.objects.count(), 1)

    @patch("parcours.services_whatsapp_guide.reverse")
    def test_bascule_web_mobile_lien_coffre(self, mock_reverse):
        mock_reverse.return_value = "/coffre/"
        passerelle = PasserelleBidonSimulation()
        fil = obtenir_ou_reprendre_fil(self.utilisateur)
        res = basculer_vers_web_mobile(fil, passerelle, "coffre")
        self.assertTrue(res["succes"])
        self.assertEqual(res["url"], "/coffre/")
        self.assertEqual(fil.statut, FilWhatsAppGuide.STATUT_BASCULE_WEB)
