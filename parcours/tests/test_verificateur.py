"""Tests du verificateur F10 (Lot 2, agent PARCOURS).

Regle : le verificateur sort une liste de points a controler,
jamais une piece, jamais une conclusion sur le fond. Libelle
exact affiche : "Le verificateur ne donne ni piece ni conclusion."
"""
from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from corpus.models import ArticleBO
from parcours.models import VerificationF10
from parcours.tests.utilitaires import creer_question

AVERTISSEMENT = settings.MIZANE_AVERTISSEMENT["fr"]
LIBELLE = "Le vérificateur ne donne ni pièce ni conclusion."


class VerificateurTestCase(TestCase):
    """Formulaire de controle et resultat descriptif."""

    def setUp(self):
        self.question = creer_question(
            "1. Etape un de test. 2. Etape deux de test.",
            "Piece un de test. Piece deux de test.",
        )
        self.article = ArticleBO.objects.create(
            loi_numero="TEST-1",
            loi_nom="Loi de test sans contenu juridique",
            article_numero="1",
            texte_arabe="Texte de test.",
            traduction_francaise="Texte de test.",
            bo_numero="TEST-BO",
            bo_page="1",
            domaine=self.question.domaine,
        )
        self.question.articles.add(self.article)

    def test_accueil_verificateur(self):
        reponse = self.client.get(
            reverse("parcours:accueil_verificateur")
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, LIBELLE)
        self.assertContains(reponse, AVERTISSEMENT)

    def test_formulaire_points_de_controle(self):
        reponse = self.client.get(
            reverse(
                "parcours:detail_verificateur",
                args=[self.question.id],
            )
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Etape un de test")
        self.assertContains(reponse, "Piece deux de test")
        self.assertContains(reponse, LIBELLE)
        self.assertContains(reponse, AVERTISSEMENT)

    def test_resultat_points_non_controles_seulement(self):
        reponse = self.client.post(
            reverse(
                "parcours:detail_verificateur",
                args=[self.question.id],
            ),
            {
                "point_e0": "controle",
                "point_e1": "a_controler",
                "point_p0": "sans_objet",
                "point_p1": "a_controler",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        verification = VerificationF10.objects.get(
            question=self.question
        )
        self.assertEqual(
            [point["cle"] for point in verification.points_a_controler()],
            ["e1", "p1"],
        )
        reponse = self.client.get(reponse.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, LIBELLE)
        self.assertContains(reponse, "Etape deux de test")
        self.assertContains(reponse, "Piece deux de test")
        self.assertNotContains(reponse, "Etape un de test")
        self.assertNotContains(reponse, "Piece un de test")
        self.assertContains(reponse, "Loi TEST-1, art. 1")
        self.assertContains(reponse, AVERTISSEMENT)

    def test_point_sans_reponse_compte_a_controler(self):
        """Un point sans reponse n'est jamais tenu pour regle."""
        verification = VerificationF10.objects.create(
            question=self.question,
            reponses={"e0": "controle"},
        )
        cles = [
            point["cle"]
            for point in verification.points_a_controler()
        ]
        self.assertEqual(cles, ["e1", "p0", "p1"])

    def test_tout_controle_aucun_point(self):
        reponse = self.client.post(
            reverse(
                "parcours:detail_verificateur",
                args=[self.question.id],
            ),
            {
                "point_e0": "controle",
                "point_e1": "controle",
                "point_p0": "controle",
                "point_p1": "controle",
            },
        )
        reponse = self.client.get(reponse.url)
        self.assertContains(reponse, "Aucun point")
        self.assertContains(reponse, LIBELLE)

    def test_resultat_jamais_une_conclusion(self):
        """Le resultat ne contient aucune formule de validation
        du document."""
        reponse = self.client.post(
            reverse(
                "parcours:detail_verificateur",
                args=[self.question.id],
            ),
            {
                "point_e0": "a_controler",
                "point_e1": "a_controler",
                "point_p0": "a_controler",
                "point_p1": "a_controler",
            },
        )
        reponse = self.client.get(reponse.url)
        self.assertNotContains(reponse, "ce document est")
        self.assertNotContains(reponse, "document est s")
        self.assertNotContains(reponse, "conclusion sur le fond")
