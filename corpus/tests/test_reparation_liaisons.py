"""Tests de la reparation sure des liaisons corpus."""

from datetime import date

from django.core.management import call_command
from django.test import TestCase

from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from corpus.services_reparation_liaisons import reparer_liaisons_corpus


class TestReparationLiaisonsCorpus(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="famille", nom="Famille", nombre_questions=4
        )
        self.article_protege = ArticleBO.objects.create(
            loi_numero="70-3",
            loi_nom="Code de la famille",
            article_numero="202",
            bo_numero="5184",
            bo_page="",
            date_verification=date(2026, 11, 20),
            domaine=self.domaine,
        )
        self.article_protege_2 = ArticleBO.objects.create(
            loi_numero="70-3",
            loi_nom="Code de la famille",
            article_numero="316",
            bo_numero="5184",
            bo_page="",
            date_verification=date(2026, 11, 22),
            domaine=self.domaine,
        )
        self.article_non_protege = ArticleBO.objects.create(
            loi_numero="70-3",
            loi_nom="Code de la famille",
            article_numero="999",
            bo_numero="",
            bo_page="",
            date_verification=None,
            domaine=self.domaine,
        )

    def _question(self, numero, point2="Loi 70-03, art. 202.", date_verif=None):
        return QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=numero,
            intitule=f"Question {numero}",
            points={"2": {"fr": point2}},
            statut_verification="publie",
            date_derniere_verification=date_verif,
        )

    def test_simulation_necrit_rien(self):
        question = self._question(1)
        rapport = reparer_liaisons_corpus(appliquer=False)
        question.refresh_from_db()
        self.assertEqual(question.articles.count(), 0)
        self.assertIsNone(question.date_derniere_verification)
        self.assertEqual(rapport["liaisons"]["liaisons_a_ajouter"], 1)
        self.assertEqual(rapport["liaisons"]["liaisons_ajoutees"], 0)

    def test_application_ajoute_liaison_protegee_sans_creer_article(self):
        question = self._question(1, point2="Loi 70-03, art. 202 et art. 203.")
        avant = ArticleBO.objects.count()
        rapport = reparer_liaisons_corpus(appliquer=True)
        question.refresh_from_db()
        self.assertEqual(ArticleBO.objects.count(), avant)
        self.assertEqual(list(question.articles.all()), [self.article_protege])
        self.assertEqual(rapport["liaisons"]["liaisons_ajoutees"], 1)
        self.assertEqual(rapport["liaisons"]["references_ignorees"], 1)

    def test_date_synchronisee_si_tous_articles_lies_proteges(self):
        question = self._question(1)
        question.articles.add(self.article_protege, self.article_protege_2)
        rapport = reparer_liaisons_corpus(appliquer=True)
        question.refresh_from_db()
        self.assertEqual(question.date_derniere_verification, date(2026, 11, 22))
        self.assertEqual(rapport["dates"]["dates_synchronisees"], 1)

    def test_date_non_synchronisee_si_article_non_protege(self):
        question = self._question(1)
        question.articles.add(self.article_protege, self.article_non_protege)
        rapport = reparer_liaisons_corpus(appliquer=True)
        question.refresh_from_db()
        self.assertIsNone(question.date_derniere_verification)
        self.assertEqual(rapport["dates"]["dates_synchronisees"], 0)

    def test_commande_simulation(self):
        self._question(1)
        call_command("reparer_liaisons_corpus")
        self.assertEqual(QuestionVerifiee.objects.get(numero=1).articles.count(), 0)
