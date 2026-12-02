"""Tests du service de veille BO (lot 5, section 4.12).

Correctifs couverts : AJOUTE cree vraiment l'article (B1),
ABROGE existe et abroge (B2), double publication refusee
proprement sans exception (B5). L'ancienne version reste
archivee dans le diff de la veille et consultable.
"""
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from corpus.models import ArticleBO, Domaine, VeilleBO
from corpus.services_veille import (
    preparer_brouillon_abrogation,
    preparer_brouillon_veille,
    publier_mise_a_jour_bo,
)
from journal.models import JournalHorodate

Utilisateur = get_user_model()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


class PreparerBrouillonTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            loi_nom="Code de procedure civile",
            article_numero="30",
            texte_arabe="النص القديم للمادة 30",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2026, 8, 23),
        )

    def test_brouillon_modifie_avec_diff(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="Loi 58-25",
            article_numero="30",
            bo_numero="BO 7510",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="النص المعدل للمادة 30",
        )
        self.assertEqual(veille.diff_details["nature"], "MODIFIE")
        self.assertEqual(veille.statut, "detecte")
        self.assertIn(
            "النص القديم",
            veille.diff_details["ancien_texte_arabe"],
        )
        self.assertTrue(veille.diff_details["lignes_diff"])

    def test_brouillon_ajoute_sans_article(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=None,
            loi_numero="Loi 58-25",
            article_numero="31",
            bo_numero="BO 7510",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="النص الجديد للمادة 31",
        )
        self.assertEqual(veille.diff_details["nature"], "AJOUTE")
        self.assertIsNone(veille.article)

    def test_ajoute_sans_numeros_erreur(self):
        with self.assertRaises(ValueError):
            preparer_brouillon_veille(
                domaine=self.domaine,
                article_existant=None,
                loi_numero="",
                article_numero="",
                bo_numero="BO 7510",
                bo_date=date(2026, 11, 20),
                texte_arabe_nouveau="Texte",
            )

    def test_abrogation_sans_article_erreur(self):
        with self.assertRaises(ValueError):
            preparer_brouillon_veille(
                domaine=self.domaine,
                article_existant=None,
                loi_numero="Loi 58-25",
                article_numero="30",
                bo_numero="BO 7510",
                bo_date=date(2026, 11, 20),
                texte_arabe_nouveau="",
                nature="ABROGE",
            )


class PublierMiseAJourTests(TestCase):
    def setUp(self):
        self.admin = creer_utilisateur("admin@example.com", "admin")
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            loi_nom="Code de procedure civile",
            article_numero="30",
            texte_arabe="النص القديم للمادة 30",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2026, 8, 23),
        )

    def _brouillon_modifie(self, avis=True):
        return preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="Loi 58-25",
            article_numero="30",
            bo_numero="BO 7510",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="النص المعدل للمادة 30",
            traduction_fr_nouvelle="Texte modifie de l'article 30",
            avis_avocat_recu=avis,
        )

    def test_publier_modifie_met_a_jour_sur_place(self):
        veille = self._brouillon_modifie()
        resultat = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(resultat["statut"], "PUBLIE")
        self.assertEqual(
            ArticleBO.objects.filter(
                loi_numero="Loi 58-25", article_numero="30"
            ).count(),
            1,
        )
        self.article.refresh_from_db()
        self.assertEqual(
            self.article.texte_arabe, "النص المعدل للمادة 30"
        )
        self.assertEqual(
            self.article.traduction_francaise,
            "Texte modifie de l'article 30",
        )
        self.assertEqual(self.article.bo_numero, "BO 7510")
        self.assertEqual(self.article.statut, "en_vigueur")
        veille.refresh_from_db()
        self.assertEqual(veille.statut, "publie")
        self.assertEqual(veille.verificateur, self.admin)
        self.assertIsNotNone(veille.date_publication)
        self.assertIn(
            "النص القديم",
            veille.diff_details["ancien_texte_arabe"],
        )
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement="publication_maj_bo",
                article=self.article,
            ).exists()
        )

    def test_publier_ajoute_cree_article(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=None,
            loi_numero="Loi 58-25",
            article_numero="31",
            bo_numero="BO 7510",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="النص الجديد للمادة 31",
            avis_avocat_recu=True,
        )
        resultat = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(resultat["statut"], "PUBLIE")
        article = ArticleBO.objects.get(
            loi_numero="Loi 58-25", article_numero="31"
        )
        self.assertEqual(article.texte_arabe, "النص الجديد للمادة 31")
        self.assertEqual(article.statut, "en_vigueur")
        self.assertEqual(resultat["article_id"], article.id)

    def test_publier_abroge(self):
        veille = preparer_brouillon_abrogation(
            domaine=self.domaine,
            article_existant=self.article,
            bo_numero="BO 7510",
            bo_date=date(2026, 11, 20),
        )
        veille.avis_avocat_recu = True
        veille.save()
        resultat = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(resultat["statut"], "PUBLIE")
        self.article.refresh_from_db()
        self.assertEqual(self.article.statut, "abroge")
        self.assertEqual(self.article.texte_arabe, "النص القديم للمادة 30")

    def test_publier_bloquee_sans_avis_avocat(self):
        veille = self._brouillon_modifie(avis=False)
        resultat = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(resultat["statut"], "BLOQUE")
        self.article.refresh_from_db()
        self.assertEqual(
            self.article.texte_arabe, "النص القديم للمادة 30"
        )

    def test_publier_bloquee_sans_confirmation(self):
        veille = self._brouillon_modifie(avis=True)
        resultat = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=False
        )
        self.assertEqual(resultat["statut"], "BLOQUE")

    def test_publier_refusee_non_admin(self):
        veille = self._brouillon_modifie(avis=True)
        resultat = publier_mise_a_jour_bo(
            veille, self.citoyen, confirmation_humaine=True
        )
        self.assertEqual(resultat["statut"], "REFUSE")

    def test_double_publication_refusee_proprement(self):
        veille = self._brouillon_modifie()
        premier = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(premier["statut"], "PUBLIE")
        deuxieme = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(deuxieme["statut"], "DEJA_PUBLIEE")
        self.assertEqual(
            ArticleBO.objects.filter(
                loi_numero="Loi 58-25", article_numero="30"
            ).count(),
            1,
        )

    def test_publier_ajoute_deja_existant_erreur(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=None,
            loi_numero="Loi 58-25",
            article_numero="30",
            bo_numero="BO 7510",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="Texte",
            avis_avocat_recu=True,
        )
        resultat = publier_mise_a_jour_bo(
            veille, self.admin, confirmation_humaine=True
        )
        self.assertEqual(resultat["statut"], "ERREUR")
