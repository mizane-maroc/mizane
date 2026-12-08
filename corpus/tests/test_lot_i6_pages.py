"""Tests du point I6 (pages G1 texte en vigueur + diff et G2 graphe de question, lot I)."""

from datetime import date, datetime
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from communs.constantes import ARTICLE_EN_VIGUEUR
from corpus.models import ArchiveArticleBO, ArticleBO, Domaine, QuestionVerifiee
from corpus.services_diff_version_g1 import MENTION_TEXTE_ARABE_FAIT_FOI_G1


class TestPagesG1EtG2I6(TestCase):
    """Verifie l'affichage des pages G1 (version a date et diff) et G2 (graphe de liens)."""

    def setUp(self):
        self.domaine_q = Domaine.objects.create(slug="i6-q", nom="Domaine Question I6")
        self.domaine_a = Domaine.objects.create(slug="i6-a", nom="Domaine Article I6")

        self.article = ArticleBO.objects.create(
            loi_numero="10-18",
            loi_nom="Loi I6",
            article_numero="12",
            texte_arabe="النص العربي الجديد للمادة 12",
            traduction_francaise="Nouvelle traduction francaise article 12",
            bo_numero="7505",
            bo_date=date(2026, 11, 15),
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine_a,
        )
        dt_archive = timezone.make_aware(datetime(2026, 11, 15, 9, 0))
        archive = ArchiveArticleBO.objects.create(
            article=self.article,
            version_numero=1,
            texte_arabe_archive="النص العربي السابق للمادة 12",
            traduction_francaise_archive="Ancienne traduction francaise article 12",
            bo_numero="7100",
            bo_date=date(2023, 1, 10),
            publie_le=dt_archive,
        )
        with patch("django.utils.timezone.now", return_value=dt_archive):
            archive.publie_le = dt_archive
            archive.save(update_fields=["publie_le"])

        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine_q,
            numero=1,
            intitule="Question I6 graphe",
            points={"5": {"fr": "Acte notarie\nJustificatif domicile"}},
        )
        self.question.articles.add(self.article)

    def test_page_g1_version_a_date_et_diff(self):
        url = reverse("corpus:page_article_version_diff_g1", args=[self.article.id])
        reponse = self.client.get(
            url,
            {
                "date_cible": "2026-10-01",
                "date_avant": "2026-10-01",
                "date_apres": "2026-11-19",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "النص العربي السابق للمادة 12")
        self.assertContains(reponse, MENTION_TEXTE_ARABE_FAIT_FOI_G1)
        self.assertContains(reponse, "[supprime]")
        self.assertContains(reponse, "[ajoute]")

    def test_page_g2_graphe_question(self):
        url = reverse("corpus:page_graphe_question_g2", args=[self.question.id])
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Question I6 graphe")
        self.assertContains(reponse, "Cite un article du Bulletin officiel")
        self.assertContains(reponse, "Appartient au domaine")
        self.assertContains(reponse, "Loi 10-18, art. 12")
        self.assertContains(reponse, "Acte notarie")
        self.assertContains(reponse, "Mise en demeure")
        self.assertNotContains(reponse, "cite_article_bo")
        self.assertNotContains(reponse, "appartient_au_domaine")
        self.assertNotContains(reponse, "[question]")
        self.assertNotContains(reponse, "[article_bo]")
