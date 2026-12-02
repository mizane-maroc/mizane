"""Tests du point C1 (badges de statut sur chaque question MRE, lot C, P1)."""

from datetime import date

from django.test import TestCase

from communs.constantes import ARTICLE_EN_VIGUEUR, LANGUE_FR
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from mre.services_statuts_c1 import construire_badges_question_mre


class TestBadgesQuestionMreC1(TestCase):
    """Verifie les badges BO/Pacte, darija et audio ainsi que les mentions honnetes."""

    def setUp(self):
        self.domaine_mre = Domaine.objects.create(
            slug="mre",
            nom="Marocains residences a l'etranger",
        )
        self.article_bo = ArticleBO.objects.create(
            loi_numero="Loi 70-03",
            loi_nom="Code de la famille",
            article_numero="14",
            bo_numero="5184",
            bo_date=date(2004, 2, 5),
            bo_page="418",
            statut=ARTICLE_EN_VIGUEUR,
            date_verification=date(2026, 11, 15),
        )

        self.q_complete = QuestionVerifiee.objects.create(
            domaine=self.domaine_mre,
            numero=1,
            intitule="Mariage mixte ou consulaire MRE",
            intitule_i18n={"dar": "Zwaj dyal MRE f l-kharij"},
            points={"1": {"fr": "Point 1 FR", "dar": "Point 1 Darija"}},
        )
        self.q_complete.articles.add(self.article_bo)

        self.q_incomplet = QuestionVerifiee.objects.create(
            domaine=self.domaine_mre,
            numero=2,
            intitule="Question MRE sans BO ni darija",
            intitule_i18n={},
            points={"1": {"fr": "Point 1 FR seulement"}},
        )

    def test_question_complete_avec_audio(self):
        badges = construire_badges_question_mre(
            self.q_complete,
            langue=LANGUE_FR,
            questions_avec_audio_ids={self.q_complete.id},
        )
        self.assertTrue(badges["bo_lie"]["actif"])
        self.assertTrue(badges["bo_lie"]["pacte_generable"])
        self.assertIsNone(badges["bo_lie"]["mention"])
        self.assertTrue(badges["traduction_darija"]["disponible"])
        self.assertTrue(badges["audio"]["disponible"])

    def test_question_sans_bo_ni_darija_ni_audio_affiche_mentions_honnetes(self):
        badges = construire_badges_question_mre(
            self.q_incomplet,
            langue=LANGUE_FR,
            questions_avec_audio_ids=set(),
        )
        self.assertFalse(badges["bo_lie"]["actif"])
        self.assertFalse(badges["bo_lie"]["pacte_generable"])
        self.assertIsNotNone(badges["bo_lie"]["mention"])
        self.assertFalse(badges["traduction_darija"]["disponible"])
        self.assertIsNotNone(badges["traduction_darija"]["mention"])
        self.assertFalse(badges["audio"]["disponible"])
        self.assertIsNotNone(badges["audio"]["mention"])
