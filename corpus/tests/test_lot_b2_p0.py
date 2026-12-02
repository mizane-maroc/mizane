"""Tests du point B2 (badge source BO visible, lot B, P0)."""

from datetime import date

from django.test import TestCase

from communs.constantes import ARTICLE_EN_VIGUEUR, LANGUE_FR
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from corpus.services_badge_bo import (
    TITRE_FICHE_RAPPEL_LEGAL,
    construire_badge_bo_depuis_article,
    construire_badge_bo_question,
    construire_contexte_badge_ecrans,
)


class TestBadgeSourceBoB2(TestCase):
    """Verifie l'affichage des metadonnees BO, la mention d'attente et l'absence d'Officiel."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="famille-b2",
            nom="Droit de la famille",
        )
        self.article_complet = ArticleBO.objects.create(
            loi_numero="Loi 70-03",
            loi_nom="Code de la famille",
            article_numero="136",
            bo_numero="5184",
            bo_date=date(2004, 2, 5),
            bo_page="418",
            statut=ARTICLE_EN_VIGUEUR,
            date_verification=date(2026, 11, 15),
        )
        self.article_sans_bo = ArticleBO.objects.create(
            loi_numero="Loi 99-99",
            loi_nom="Texte en attente",
            article_numero="1",
            bo_numero="",
            statut=ARTICLE_EN_VIGUEUR,
        )

        self.question_avec_bo = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question avec reference BO",
        )
        self.question_avec_bo.articles.add(self.article_complet)

        self.question_sans_bo = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question sans reference BO",
        )
        self.question_sans_bo.articles.add(self.article_sans_bo)

    def test_badge_complet_affiche_numero_page_et_date_verification(self):
        badge = construire_badge_bo_depuis_article(
            self.article_complet, langue=LANGUE_FR
        )
        self.assertTrue(badge["valide"])
        self.assertEqual(badge["bo_numero"], "5184")
        self.assertEqual(badge["bo_page"], "418")
        self.assertEqual(badge["date_derniere_verification"], "2026-11-15")
        self.assertIn("5184", badge["texte_badge"])
        self.assertIn("418", badge["texte_badge"])
        self.assertIn("2026-11-15", badge["texte_badge"])

    def test_mention_explicite_quand_absence_reference_bo(self):
        badge_art = construire_badge_bo_depuis_article(
            self.article_sans_bo, langue=LANGUE_FR
        )
        self.assertFalse(badge_art["valide"])
        self.assertEqual(
            badge_art["mention"], "source en cours de verification"
        )
        self.assertEqual(
            badge_art["texte_badge"], "source en cours de verification"
        )

        badge_q = construire_badge_bo_question(
            self.question_sans_bo, langue=LANGUE_FR
        )
        self.assertFalse(badge_q["valide"])
        self.assertEqual(
            badge_q["mention"], "source en cours de verification"
        )

    def test_contexte_ecrans_et_interdiction_mot_officiel_dans_titre(self):
        ctx = construire_contexte_badge_ecrans(
            question=self.question_avec_bo,
            titre_document="Document Officiel de Procedure",
            langue=LANGUE_FR,
        )
        self.assertEqual(ctx["titre_document"], TITRE_FICHE_RAPPEL_LEGAL)
        self.assertNotIn("officiel", ctx["titre_document"].lower())
        for ecran in ("question", "parcours", "pacte", "mre"):
            self.assertIn(ecran, ctx["ecrans_couverts"])
