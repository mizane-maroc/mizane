"""Tests du point D1 (checklist documents depuis l'etranger et consulat, lot D, P1)."""

import re

from django.test import TestCase

from communs.constantes import LANGUE_AR, LANGUE_DARIJA, LANGUE_EN, LANGUE_FR, ROLE_CITOYEN
from comptes.models import Citoyen, Utilisateur
from mre.services_documents_etranger_d1 import (
    DATE_REFERENCE_SOURCE_D1,
    SOURCE_CONSULAIRE_PUBLIQUE,
    construire_checklist_documents_etranger,
)


class TestChecklistDocumentsEtrangerD1(TestCase):
    """Verifie l'usage de pays_residence, la source consulat.ma, la date, l'absence de promesse et les 4 langues."""

    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="mre.d1@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user,
            nom_complet="Salma Bennani",
            est_mre=True,
            pays_residence="Belgique",
        )

    def test_checklist_depuis_profil_citoyen_et_quatre_langues(self):
        for code_langue in (LANGUE_FR, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN):
            res = construire_checklist_documents_etranger(
                langue=code_langue,
                citoyen=self.citoyen,
            )
            self.assertEqual(res["pays_residence"], "Belgique")
            self.assertEqual(res["source"], SOURCE_CONSULAIRE_PUBLIQUE)
            self.assertEqual(res["date_source"], DATE_REFERENCE_SOURCE_D1)
            self.assertFalse(res["promesse_rendez_vous_consulaire"])
            self.assertFalse(res["conseil_personnalise_certain"])
            self.assertEqual(len(res["elements"]), 3)
            if code_langue == LANGUE_DARIJA:
                self.assertTrue(re.search(r"[؀-ۿ]", res["avertissement"]))
                self.assertTrue(
                    re.search(r"[؀-ۿ]", res["elements"][0]["titre"])
                )
