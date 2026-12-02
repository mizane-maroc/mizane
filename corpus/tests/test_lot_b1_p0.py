"""Tests du point B1 (simulateur de frais de procedure base sur le BO, lot B, P0)."""

from datetime import date

from django.test import TestCase

from communs.constantes import (
    ARTICLE_ABROGE,
    ARTICLE_EN_VIGUEUR,
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
)
from corpus.models import ArticleBO
from corpus.services_frais_procedure import simuler_frais_procedure


class TestSimulateurFraisProcedureB1(TestCase):
    """Verifie la reference BO obligatoire, l'exclusion des frais non references, l'etiquette et les 4 langues."""

    def setUp(self):
        self.article_valide = ArticleBO.objects.create(
            loi_numero="Loi 22-01",
            loi_nom="Code de procedure penale",
            article_numero="41",
            bo_numero="4980",
            bo_date=date(2002, 11, 7),
            bo_page="1102",
            statut=ARTICLE_EN_VIGUEUR,
            date_verification=date(2026, 11, 1),
        )
        self.article_abroge = ArticleBO.objects.create(
            loi_numero="Loi 00-99",
            loi_nom="Ancien texte",
            article_numero="9",
            bo_numero="4100",
            bo_date=date(1995, 1, 1),
            bo_page="10",
            statut=ARTICLE_ABROGE,
            date_verification=date(2025, 1, 1),
        )

    def test_exclut_frais_sans_reference_bo_verifiee_ou_abroge(self):
        etapes = [
            {
                "code_etape": "depot_requete",
                "libelles_i18n": {
                    "fr": "Depot de la requete",
                    "ar": "إيداع المقال",
                    "dar": "Depot dyal talab",
                    "en": "Filing the request",
                },
                "pieces": ["Piece 1", "Piece 2"],
                "montant_dh": "150.00",
                "reference_bo": {
                    "loi_numero": "Loi 22-01",
                    "article_numero": "41",
                    "bo_numero": "4980",
                },
            },
            {
                "code_etape": "frais_sans_bo",
                "libelles_i18n": {"fr": "Frais non references"},
                "pieces": ["Piece 3"],
                "montant_dh": "200.00",
                "reference_bo": None,
            },
            {
                "code_etape": "frais_abroge",
                "libelles_i18n": {"fr": "Frais article abroge"},
                "pieces": ["Piece 4"],
                "montant_dh": "300.00",
                "reference_bo": {
                    "loi_numero": "Loi 00-99",
                    "article_numero": "9",
                    "bo_numero": "4100",
                },
            },
        ]

        resultat = simuler_frais_procedure(etapes, langue=LANGUE_FR)
        self.assertFalse(resultat["prediction_resultat"])
        self.assertEqual(resultat["etiquette"], "estimation")
        self.assertEqual(resultat["total_estime_dh"], "150.00")
        self.assertEqual(len(resultat["etapes"]), 1)
        self.assertEqual(resultat["etapes"][0]["code_etape"], "depot_requete")
        self.assertEqual(
            resultat["etapes"][0]["reference_bo"]["bo_numero"], "4980"
        )
        self.assertIn("frais_sans_bo", resultat["etapes_sans_reference_verifiee"])
        self.assertIn("frais_abroge", resultat["etapes_sans_reference_verifiee"])

    def test_quatre_langues_et_etiquette_estimation(self):
        etapes = [
            {
                "code_etape": "enregistrement",
                "libelles_i18n": {
                    "fr": "Enregistrement de l'acte",
                    "ar": "تسجيل الوثيقة",
                    "dar": "Tasjil dyal lwatika",
                    "en": "Document registration",
                },
                "pieces": ["Copie acte"],
                "montant_dh": "50.00",
                "reference_bo": {
                    "loi_numero": "Loi 22-01",
                    "article_numero": "41",
                    "bo_numero": "4980",
                },
            }
        ]

        for code_langue in (LANGUE_FR, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN):
            res = simuler_frais_procedure(etapes, langue=code_langue)
            self.assertEqual(res["langue"], code_langue)
            self.assertEqual(len(res["etapes"]), 1)
            self.assertTrue(bool(res["etiquette"]))
            self.assertTrue(bool(res["etapes"][0]["etiquette"]))
