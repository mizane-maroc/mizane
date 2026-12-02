"""Tests du point C3 (passerelle calculateur successoral vers le Passeport, lot C, P1)."""

from django.core.exceptions import ValidationError
from django.test import TestCase

from communs.constantes import PALIER_2, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Utilisateur
from dossiers.models import Passeport
from dossiers.services_passerelle_succession_c3 import (
    COMMISSION_TRANSMISSION_DH,
    preparer_dossier_succession_passeport,
)
from dossiers.services_succession import ETIQUETTE_HYPOTHESE_SUCCESSION


class TestPasserelleSuccessionPasseportC3(TestCase):
    """Verifie la reprise des hypotheses (mere_vivante), l'etiquette theorique, le cycle et le verrouillage."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.c3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.profil_citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Youssef El Mansouri",
            est_mre=True,
            pays_residence="France",
        )

        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.p2.c3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.profil_avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            palier=PALIER_2,
            est_pilote=True,
        )

        self.hypotheses = {
            "epouse_survivante": True,
            "pere_vivant": False,
            "mere_vivante": True,
            "nb_fils": 1,
            "nb_filles": 1,
        }

    def test_brouillon_pret_puis_transmis_et_verrouille_avec_champs_reels(self):
        passeport = preparer_dossier_succession_passeport(
            citoyen=self.user_citoyen,
            hypotheses_ou_calcul=self.hypotheses,
        )
        self.assertEqual(passeport.citoyen, self.profil_citoyen)
        self.assertEqual(passeport.statut, Passeport.STATUT_BROUILLON)
        self.assertEqual(COMMISSION_TRANSMISSION_DH, 0)
        self.assertEqual(
            passeport.situation_familiale["etiquette_theorique"],
            ETIQUETTE_HYPOTHESE_SUCCESSION,
        )
        self.assertEqual(
            passeport.situation_familiale["hypotheses"],
            self.hypotheses,
        )
        self.assertTrue(passeport.situation_familiale["hypotheses"]["mere_vivante"])
        self.assertIn("mere_vivante", passeport.dossier_prepare)

        passeport_pret = preparer_dossier_succession_passeport(
            citoyen=self.profil_citoyen,
            hypotheses_ou_calcul=self.hypotheses,
            marquer_pret=True,
        )
        self.assertEqual(passeport_pret.statut, Passeport.STATUT_PRET)

        passeport_transmis = preparer_dossier_succession_passeport(
            citoyen=self.profil_citoyen,
            hypotheses_ou_calcul=self.hypotheses,
            avocat_cible=self.profil_avocat,
            marquer_pret=True,
            transmettre_maintenant=True,
        )
        self.assertEqual(passeport_transmis.statut, Passeport.STATUT_TRANSMIS)
        self.assertEqual(passeport_transmis.avocat, self.profil_avocat)
        self.assertEqual(Passeport.objects.filter(citoyen=self.profil_citoyen).count(), 1)

        with self.assertRaises(ValidationError):
            preparer_dossier_succession_passeport(
                citoyen=self.profil_citoyen,
                hypotheses_ou_calcul=self.hypotheses,
            )

        self.assertEqual(Passeport.objects.filter(citoyen=self.profil_citoyen).count(), 1)
