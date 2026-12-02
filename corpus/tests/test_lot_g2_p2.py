"""Tests du point G2 (graphe de liens juridiques interactif, lot G, P2)."""

from django.test import TestCase

from communs.constantes import ARTICLE_EN_VIGUEUR, ROLE_CITOYEN
from comptes.models import Utilisateur
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from corpus.services_graphe_liens_g2 import construire_graphe_liens_question
from dossiers.models import TraceGenerationPacte
from parcours.models import ArgumentMiroir, Parcours


class TestGrapheLiensJuridiquesG2(TestCase):
    """Verifie les relations reelles du graphe, le point 5 et les 4 delais sans FK ArticleBO."""

    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="citoyen.g2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.domaine_q = Domaine.objects.create(slug="g2-q", nom="Domaine Question G2")
        self.domaine_a = Domaine.objects.create(slug="g2-a", nom="Domaine Article G2")
        self.article = ArticleBO.objects.create(
            loi_numero="18-00",
            loi_nom="Copropriete",
            article_numero="59 bis 11",
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine_a,
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine_q,
            numero=1,
            intitule="Recours et pieces a preparer",
            points={"5": {"fr": "Proces-verbal d'assemblee generale\nTitre de propriete"}},
        )
        self.question.articles.add(self.article)

        self.miroir = ArgumentMiroir.objects.create(
            question=self.question,
            ordre=1,
            argument="Contester la qualité pour agir.",
            preuve_a_reunir="Produire le justificatif de propriété.",
            article=self.article,
        )
        self.parcours = Parcours.objects.create(
            utilisateur=self.user,
            question=self.question,
        )
        self.trace = TraceGenerationPacte.objects.create(
            parcours=self.parcours,
            utilisateur=self.user,
            url_bo_cible="https://www.sgg.gov.ma/BO/AR/3111/2026/BO_7500_Ar.pdf",
            langue="fr",
            sha256_pdf="a" * 64,
        )

    def test_graphe_contient_liens_reels_point_5_et_catalogue_4_delais(self):
        graphe = construire_graphe_liens_question(self.question, langue="fr")
        types_noeuds = {n["type"] for n in graphe["noeuds"]}
        self.assertIn("question", types_noeuds)
        self.assertIn("domaine", types_noeuds)
        self.assertIn("article_bo", types_noeuds)
        self.assertIn("argument_miroir", types_noeuds)
        self.assertIn("trace_pacte", types_noeuds)
        self.assertIn("piece_a_preparer", types_noeuds)
        self.assertIn("delai_catalogue", types_noeuds)

        relations = {a["relation"] for a in graphe["aretes"]}
        self.assertIn("cite_article_bo", relations)
        self.assertIn("a_argument_miroir", relations)
        self.assertIn("a_trace_pacte", relations)
        self.assertIn("requiert_piece_point_5", relations)

        self.assertEqual(len(graphe["catalogue_delais"]), 4)
        self.assertEqual(len(graphe["pieces_point_5"]["elements"]), 2)
