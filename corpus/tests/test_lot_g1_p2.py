"""Tests du point G1 (diff juridique visuel et texte en vigueur a la date du, lot G, P2)."""

from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from communs.constantes import ARTICLE_EN_VIGUEUR
from corpus.models import ArchiveArticleBO, ArticleBO, Domaine
from corpus.services_diff_version_g1 import (
    MENTION_TEXTE_ARABE_FAIT_FOI_G1,
    comparer_article_a_deux_dates,
    reconstruire_texte_en_vigueur_a_date,
)


class TestDiffJuridiqueVersionG1(TestCase):
    """Verifie la reconstruction du texte en vigueur a une date et le diff visuel."""

    def setUp(self):
        self.domaine = Domaine.objects.create(slug="g1-domaine", nom="Domaine G1")
        self.article = ArticleBO.objects.create(
            loi_numero="10-18",
            loi_nom="Loi test G1",
            article_numero="5",
            texte_arabe="النص العربي الحالي للمادة 5",
            traduction_francaise="Texte francais courant de l'article 5",
            bo_numero="7500",
            bo_date=date(2026, 11, 10),
            bo_page="12",
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine,
        )
        date_archive_dt = timezone.make_aware(datetime(2026, 11, 10, 10, 0))
        self.archive_v1 = ArchiveArticleBO.objects.create(
            article=self.article,
            version_numero=1,
            texte_arabe_archive="النص العربي القديم للمادة 5",
            traduction_francaise_archive="Ancienne traduction francaise de l'article 5",
            bo_numero="7200",
            bo_date=date(2024, 5, 1),
            bo_page="8",
            publie_le=date_archive_dt,
        )
        with patch("django.utils.timezone.now", return_value=date_archive_dt):
            self.archive_v1.publie_le = date_archive_dt
            self.archive_v1.save(update_fields=["publie_le"])

    def test_texte_en_vigueur_avant_et_apres_mise_a_jour(self):
        etat_passe = reconstruire_texte_en_vigueur_a_date(
            self.article, date(2026, 10, 1)
        )
        self.assertEqual(etat_passe["source_etat"], "archive_version")
        self.assertEqual(etat_passe["texte_arabe"], "النص العربي القديم للمادة 5")
        self.assertTrue(etat_passe["texte_arabe_fait_foi"])
        self.assertEqual(etat_passe["mention_regle"], MENTION_TEXTE_ARABE_FAIT_FOI_G1)

        etat_recent = reconstruire_texte_en_vigueur_a_date(
            self.article, date(2026, 11, 19)
        )
        self.assertEqual(etat_recent["source_etat"], "etat_courant")
        self.assertEqual(etat_recent["texte_arabe"], "النص العربي الحالي للمادة 5")

    def test_comparaison_deux_dates_produit_diff_visuel(self):
        comparaison = comparer_article_a_deux_dates(
            self.article,
            date_avant=date(2026, 10, 1),
            date_apres=date(2026, 11, 19) + timedelta(days=0),
        )
        self.assertTrue(comparaison["diff_texte_arabe"]["a_changements"])
        self.assertTrue(comparaison["diff_traduction_francaise"]["a_changements"])
        self.assertTrue(comparaison["texte_arabe_fait_foi"])
