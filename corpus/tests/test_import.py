"""Tests de l'importeur du corpus Mizane.

Le fichier Markdown de test est un contenu CLAIREMENT FAUX, cree
pour le test seulement : domaine "TEST", questions de test sans
contenu juridique, points "Point de test N". Il ne contient aucun
droit invente et ne sert qu'a verifier le mecanisme d'import.
"""

import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from corpus.management.commands.importer_corpus import decouper_questions
from corpus.models import ArticleBO, Domaine, QuestionVerifiee

CONTENU_TEST = """# Mizane : Phase 0 : Corpus TEST

**Date de constitution :** 2026-11-18

## 1. Bloc TEST : Q1 a Q2

### Q1. Question de test sans contenu juridique

**1. Explication simple.** Point de test 1.

**2. Extrait exact du texte officiel.** Point de test 2. Loi n° 99-99, article 1.

**3. Ce que ca change pour toi.** Point de test 3.

**4. Etapes.** Point de test 4.

**5. Documents.** Point de test 5.

**6. Ou et quand.** Point de test 6.

**7. Avertissement.** Point de test 7.

**8. Source cliquable.** Point de test 8.

### Q2. Deuxieme question de test sans contenu juridique

**1. Explication simple.** Point de test 1.

**2. Extrait exact du texte officiel.** Point de test 2.

**3. Ce que ca change pour toi.** Point de test 3.

**4. Etapes.** Point de test 4.

**5. Documents.** Point de test 5.

**6. Ou et quand.** Point de test 6.

**7. Avertissement.** Point de test 7.
"""


class TestDecoupage(TestCase):
    def test_extraction_des_huit_points(self):
        blocs = decouper_questions(CONTENU_TEST)
        self.assertEqual(len(blocs), 2)
        premier = blocs[0]
        self.assertEqual(
            premier["intitule"],
            "Question de test sans contenu juridique",
        )
        self.assertEqual(
            set(premier["points"].keys()),
            {"1", "2", "3", "4", "5", "6", "7", "8"},
        )
        self.assertEqual(premier["points"]["1"], "Point de test 1.")
        self.assertIn("Point de test 8.", premier["points"]["8"])


class TestCommandeImport(TestCase):
    def setUp(self):
        self.repertoire = tempfile.TemporaryDirectory()
        self.chemin_fichier = (
            Path(self.repertoire.name) / "phase0-test-corpus.md"
        )
        self.chemin_fichier.write_text(CONTENU_TEST, encoding="utf-8")
        self.chemin_rapport = Path(self.repertoire.name) / "rapport.md"

    def tearDown(self):
        self.repertoire.cleanup()

    def _importer(self):
        call_command(
            "importer_corpus",
            fichier=str(self.chemin_fichier),
            rapport=str(self.chemin_rapport),
        )

    def test_import_cree_domaine_questions_et_article(self):
        self._importer()
        domaine = Domaine.objects.get(slug="test")
        self.assertEqual(domaine.nom, "Test")
        self.assertEqual(domaine.nombre_questions, 2)
        questions = QuestionVerifiee.objects.filter(
            domaine=domaine
        ).order_by("numero")
        self.assertEqual(questions.count(), 2)
        premiere = questions[0]
        self.assertEqual(premiere.statut_verification, "publie")
        self.assertEqual(
            str(premiere.date_derniere_verification), "2026-11-18"
        )
        self.assertEqual(premiere.points["1"]["fr"], "Point de test 1.")
        self.assertEqual(premiere.points["8"]["fr"], "Point de test 8.")
        article = ArticleBO.objects.get(
            loi_numero="99-99", article_numero="1"
        )
        self.assertIn(article, premiere.articles.all())

    def test_idempotence_deux_imports_meme_nombre_de_lignes(self):
        self._importer()
        premier_passage = (
            Domaine.objects.count(),
            QuestionVerifiee.objects.count(),
            ArticleBO.objects.count(),
        )
        self._importer()
        deuxieme_passage = (
            Domaine.objects.count(),
            QuestionVerifiee.objects.count(),
            ArticleBO.objects.count(),
        )
        self.assertEqual(premier_passage, deuxieme_passage)
        self.assertEqual(premier_passage, (1, 2, 1))

    def test_question_sans_point8_signalee_comme_ecart(self):
        self._importer()
        domaine = Domaine.objects.get(slug="test")
        deuxieme = QuestionVerifiee.objects.get(
            domaine=domaine, numero=2
        )
        self.assertEqual(deuxieme.points["8"]["fr"], "")
        rapport = self.chemin_rapport.read_text(encoding="utf-8")
        self.assertIn("question sans point 8", rapport)
        self.assertIn("test Q2", rapport)
