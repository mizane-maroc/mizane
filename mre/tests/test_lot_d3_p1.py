"""Tests du point D3 (Fenetre de sejour au Maroc liee aux alertes F4, lot D, P1)."""

from datetime import date

from django.test import TestCase

from corpus.models import Domaine, QuestionVerifiee
from mre.services_sejour_maroc_d3 import (
    LIBELLE_PAS_DE_VOYAGE_NI_RDV_D3,
    MENTION_DELAI_ABSENT_CORPUS,
    analyser_fenetre_sejour_f4,
)


class TestFenetreSejourMarocD3(TestCase):
    """Verifie le calcul sur date de reference, l'usage strict des delais de la question liee et la mention."""

    def setUp(self):
        self.domaine_mre = Domaine.objects.create(
            slug="mre-d3",
            nom="MRE D3",
        )
        self.q_avec_delai = QuestionVerifiee.objects.create(
            domaine=self.domaine_mre,
            numero=1,
            intitule="Formalite avec un delai de 15 jours apres notification",
            points={"1": {"fr": "Delai prevu : 15 jours."}},
        )
        self.q_sans_delai = QuestionVerifiee.objects.create(
            domaine=self.domaine_mre,
            numero=2,
            intitule="Formalite sans delai chiffre dans le texte",
            points={"1": {"fr": "Aucune duree chiffree mentionnee."}},
        )

    def test_calcul_delai_present_sur_question_liee_et_libelle_obligatoire(self):
        res = analyser_fenetre_sejour_f4(
            date_arrivee="2026-11-20",
            date_depart="2026-12-10",
            alertes_f4=[
                {
                    "code": "alerte_convocation",
                    "question_id": self.q_avec_delai.id,
                }
            ],
            questions_corpus=QuestionVerifiee.objects.filter(
                pk__in=[self.q_avec_delai.pk, self.q_sans_delai.pk]
            ),
            date_reference=date(2026, 11, 19),
        )
        self.assertEqual(res["date_reference"], "2026-11-19")
        self.assertEqual(res["fenetre_sejour"]["duree_jours"], 21)
        self.assertFalse(res["organise_voyage_ou_rdv"])
        self.assertEqual(res["mention_obligatoire"], LIBELLE_PAS_DE_VOYAGE_NI_RDV_D3)

        alerte = res["alertes_f4"][0]
        self.assertEqual(alerte["delai_jours"], 15)
        self.assertTrue(alerte["delai_source_corpus"])
        self.assertEqual(alerte["date_echeance"], "2026-12-04")
        self.assertTrue(alerte["couverture_fenetre_sejour"])

    def test_alerte_sans_delai_sur_sa_propre_question_ne_prend_pas_un_autre_delai(self):
        res = analyser_fenetre_sejour_f4(
            date_arrivee="2026-11-20",
            date_depart="2026-12-10",
            alertes_f4=[
                {
                    "code": "alerte_sans_delai_propre",
                    "question_id": self.q_sans_delai.id,
                }
            ],
            questions_corpus=QuestionVerifiee.objects.filter(
                pk__in=[self.q_avec_delai.pk, self.q_sans_delai.pk]
            ),
            date_reference=date(2026, 11, 19),
        )
        alerte = res["alertes_f4"][0]
        self.assertIsNone(alerte["date_echeance"])
        self.assertFalse(alerte["delai_source_corpus"])
        self.assertEqual(alerte["mention_delai"], MENTION_DELAI_ABSENT_CORPUS)
