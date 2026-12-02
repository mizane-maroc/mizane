"""Tests des correctifs de l'importateur du corpus (resolution par segment, plages,
et synchronisation protegee des liaisons depuis les ArticleBO extraits)."""

from datetime import date

from django.test import TestCase

from communs.constantes import ARTICLE_EN_VIGUEUR
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from corpus.services_import_correctif import (
    article_est_verifie_bo,
    expanser_plage_articles,
    resoudre_references_par_segment,
    synchroniser_liaisons_question_protegees,
)


class TestCorrectifImportateurCorpus(TestCase):
    """Verifie la resolution par segment, la decomposition des plages et les exclusions."""

    def setUp(self):
        self.domaine = Domaine.objects.create(slug="accidents-test", nom="Accidents Test")

    def test_resolution_par_segment_plages_et_exclusions(self):
        texte = (
            "Selon la loi 18-12 integrant la loi 27-23, voir art. 61-62. "
            "L'article 366 de la loi 18-12 est exclu dans cette fiche. "
            "La loi 27-23 s'applique uniquement a l'art. 2."
        )
        refs = resoudre_references_par_segment(texte, loi_par_defaut="18-12")
        actives = [(r.loi_numero, r.article_numero) for r in refs if not r.exclue]
        exclues = [(r.loi_numero, r.article_numero) for r in refs if r.exclue]

        self.assertIn(("18-12", "61"), actives)
        self.assertIn(("18-12", "62"), actives)
        self.assertIn(("27-23", "2"), actives)
        self.assertIn(("18-12", "366"), exclues)
        self.assertEqual(expanser_plage_articles("61", "62"), ["61", "62"])


class TestSynchronisationLiaisonsProtegees(TestCase):
    """Verifie liaisons finales = articles_extraits U (liaisons_actuelles n proteges_bo)."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="accidents-synchro",
            nom="Accidents Synchro",
        )
        self.art_extrait = ArticleBO.objects.create(
            loi_numero="18-12",
            loi_nom="Loi 18-12",
            article_numero="61",
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine,
        )
        self.art_parasite_non_protege = ArticleBO.objects.create(
            loi_numero="27-23",
            loi_nom="Loi 27-23",
            article_numero="17",
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine,
        )
        self.art_non_verifie_avec_bo_seul = ArticleBO.objects.create(
            loi_numero="18-12",
            loi_nom="Loi 18-12",
            article_numero="11",
            bo_numero="7451",
            date_verification=None,
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine,
        )
        self.art_verifie_bo = ArticleBO.objects.create(
            loi_numero="1-72-184",
            loi_nom="Dahir 1-72-184",
            article_numero="10",
            bo_numero="7450",
            date_verification=date(2026, 11, 20),
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine,
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=44,
            intitule="Question 44 Accidents",
        )

    def test_union_extraits_et_proteges_sans_re_resolution_texte(self):
        self.question.articles.add(
            self.art_parasite_non_protege,
            self.art_non_verifie_avec_bo_seul,
            self.art_verifie_bo,
        )
        self.assertTrue(article_est_verifie_bo(self.art_verifie_bo))
        self.assertFalse(article_est_verifie_bo(self.art_non_verifie_avec_bo_seul))
        self.assertFalse(article_est_verifie_bo(self.art_parasite_non_protege))

        lies = synchroniser_liaisons_question_protegees(
            self.question,
            [self.art_extrait.id],
        )
        ids_lies = {a.id for a in lies}

        self.assertIn(self.art_extrait.id, ids_lies)
        self.assertIn(self.art_verifie_bo.id, ids_lies)
        self.assertNotIn(self.art_parasite_non_protege.id, ids_lies)
        self.assertNotIn(self.art_non_verifie_avec_bo_seul.id, ids_lies)
