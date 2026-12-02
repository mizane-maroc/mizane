"""Tests du service H1 (preparation structuree succession dans Passeport)."""
from django.core.exceptions import ValidationError
from django.test import TestCase

from comptes.models import Citoyen, Utilisateur
from dossiers.models import Coffre, Passeport
from dossiers.services_h1 import (
    RAPPEL_VALIDATION_AVOCAT_OU_ADOUL,
    preparer_succession_passeport_h1,
)
from dossiers.services_succession import ETIQUETTE_HYPOTHESE_SUCCESSION


class PreparationSuccessionPasseportH1Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="mre.h1@mizane.ma",
            password="MotDePasseValide123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Karim Tazi",
            est_mre=True,
        )
        self.coffre = Coffre.objects.create(citoyen=self.citoyen)

    def test_preparation_structuree_enregistre_champs_et_rappels(self):
        res = preparer_succession_passeport_h1(
            citoyen=self.citoyen,
            inventaire_patrimoine=[
                {
                    "reference": "Appartement Rabat",
                    "justificatifs": ["Titre foncier"],
                }
            ],
            membres_famille=[
                {
                    "nom_complet": "Nadia Tazi",
                    "lien": "epouse",
                    "justificatifs": ["Acte de mariage"],
                }
            ],
            personne_confiance_nom="Omar Tazi",
            personne_confiance_contact="+212600000099",
            contrats=[
                {
                    "intitule": "Assurance vie",
                    "justificatifs": ["Contrat souscrit"],
                }
            ],
            hypotheses_succession={
                "epouse_survivante": True,
                "pere_vivant": False,
                "mere_vivante": False,
                "nb_fils": 1,
                "nb_filles": 1,
            },
            coffre=self.coffre,
            marquer_pret=True,
        )

        passeport = res["passeport"]
        self.assertEqual(passeport.statut, Passeport.STATUT_PRET)
        self.assertEqual(passeport.personne_confiance_nom, "Omar Tazi")
        self.assertEqual(passeport.coffre, self.coffre)
        self.assertEqual(
            res["etiquette_theorique"], ETIQUETTE_HYPOTHESE_SUCCESSION
        )
        self.assertEqual(
            res["rappel_validation"], RAPPEL_VALIDATION_AVOCAT_OU_ADOUL
        )
        self.assertEqual(
            len(res["checklist_justificatifs"]["par_bien"]), 1
        )
        self.assertEqual(
            len(res["checklist_justificatifs"]["par_membre"]), 1
        )
        self.assertEqual(
            len(res["checklist_justificatifs"]["par_contrat"]), 1
        )
        self.assertEqual(
            res["calcul_theorique"]["statut"], "HYPOTHESE_CALCULEE"
        )

    def test_passeport_transmis_reste_verrouille(self):
        Passeport.objects.create(
            citoyen=self.citoyen,
            personne_confiance_nom="Omar Tazi",
            inventaire_patrimoine=[{"reference": "Bien 1"}],
            statut=Passeport.STATUT_TRANSMIS,
        )
        with self.assertRaises(ValidationError):
            preparer_succession_passeport_h1(
                citoyen=self.citoyen,
                inventaire_patrimoine=[{"reference": "Bien 2"}],
            )
