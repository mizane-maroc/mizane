"""Tests du point A3 (signalement d'un nouveau BO par les avocats pilotes, lot A, P0)."""

import json
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from communs.constantes import ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Utilisateur
from corpus.models import VeilleBO
from journal.models import JournalHorodate


class TestSignalementBoA3(TestCase):
    """Verifie l'acces pilote, le signalement, la detection de doublon et la journalisation."""

    def setUp(self):
        self.avocat_pilote = Utilisateur.objects.create_user(
            email="avocat.pilote.a3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=self.avocat_pilote,
            est_pilote=True,
        )

        self.avocat_non_pilote = Utilisateur.objects.create_user(
            email="avocat.nonpilote.a3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=self.avocat_non_pilote,
            est_pilote=False,
        )

        self.citoyen = Utilisateur.objects.create_user(
            email="citoyen.a3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )

    def test_citoyen_ne_peut_pas_signaler_bo(self):
        self.client.force_login(self.citoyen)
        reponse = self.client.post(
            reverse("corpus:signaler_bo"),
            data=json.dumps({"numero": "7700", "annee": 2026, "langue": "ar"}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 403)

    def test_avocat_non_pilote_refuse_403(self):
        self.client.force_login(self.avocat_non_pilote)
        reponse = self.client.post(
            reverse("corpus:signaler_bo"),
            data=json.dumps({"numero": "7700", "annee": 2026, "langue": "ar"}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 403)

    @patch("corpus.services_signalement_bo.bo_deja_connu")
    def test_doublon_detecte_et_journalise(self, mock_connu):
        mock_connu.return_value = True
        self.client.force_login(self.avocat_pilote)

        reponse = self.client.post(
            reverse("corpus:signaler_bo"),
            data=json.dumps({"numero": "7701", "annee": 2026, "langue": "ar"}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertTrue(donnees["doublon"])
        self.assertEqual(donnees["statut"], "DOUBLON")
        self.assertFalse(donnees["publication_automatique"])

        entree = JournalHorodate.objects.filter(
            evenement=JournalHorodate.EVENEMENT_SIGNALEMENT_BO,
            acteur=self.avocat_pilote,
        ).first()
        self.assertIsNotNone(entree)
        self.assertEqual(entree.details.get("bo_numero"), "7701")
        self.assertTrue(entree.details.get("doublon_detecte"))

    @patch("corpus.services_signalement_bo.proposer_brouillons_bo")
    @patch("corpus.services_signalement_bo.extraire_articles_bo_pdf")
    @patch("corpus.services_signalement_bo.telecharger_bo_pdf")
    @patch("corpus.services_signalement_bo.bo_deja_connu")
    def test_nouveau_bo_enchaine_telechargement_extraction_diff_et_brouillons_detecte(
        self,
        mock_connu,
        mock_dl,
        mock_extract,
        mock_proposer,
    ):
        mock_connu.return_value = False
        mock_dl.return_value = {
            "statut": "TELECHARGE",
            "chemin": "/tmp/bo-7702-ar.pdf",
            "erreurs": [],
        }
        mock_extract.return_value = [
            {
                "loi_numero": "Loi 10-20",
                "article_numero": "5",
                "texte": "Contenu article 5",
                "traduction_fr": "",
            }
        ]
        brouillon = VeilleBO.objects.create(
            bo_numero_detecte="7702",
            loi_numero="Loi 10-20",
            article_numero="5",
            nature_changement="AJOUTE",
            texte_arabe_nouveau="Contenu article 5",
            statut="detecte",
        )
        mock_proposer.return_value = {
            "brouillons": [brouillon],
            "ajoutes": 1,
            "modifies": 0,
            "abroges": 0,
            "ignores_sans_loi": [],
        }

        self.client.force_login(self.avocat_pilote)
        reponse = self.client.post(
            reverse("corpus:signaler_bo"),
            data=json.dumps({"numero": "7702", "annee": 2026, "langue": "ar"}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "BROUILLONS_CREES")
        self.assertEqual(donnees["brouillons_crees"], 1)
        self.assertFalse(donnees["publication_automatique"])

        brouillon.refresh_from_db()
        self.assertEqual(brouillon.statut, "detecte")
        self.assertIsNone(brouillon.date_publication)
