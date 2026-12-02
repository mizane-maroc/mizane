"""Tests des traductions des pages internes et de l'affichage darija."""
from django.test import TestCase
from django.urls import reverse

from corpus.models import Domaine, QuestionVerifiee
from corpus.views_bibliotheque import _nom_domaine
from voix.models import TraductionDarija


class TraductionsInterfaceTests(TestCase):
    def test_pages_internes_suivent_la_langue(self):
        pages = [
            reverse("comptes:page_inscription"),
            "/calculateurs/",
            reverse("corpus:page_redacteur"),
            reverse("recherche:page_recherche"),
        ]
        for langue in ("ar", "dar", "en"):
            for page in pages:
                with self.subTest(langue=langue, page=page):
                    reponse = self.client.get(page, {"langue": langue})
                    self.assertEqual(reponse.status_code, 200)
                    contenu = reponse.content.decode("utf-8")
                    if langue in ("ar", "dar"):
                        self.assertIn('dir="rtl"', contenu)
                    self.assertNotIn("Mot de passe", contenu)
                    self.assertNotIn("Créer un compte", contenu)
                    self.assertNotIn("Retour aux calculateurs", contenu)

    def test_page_anglaise_affiche_password(self):
        reponse = self.client.get(
            reverse("comptes:page_connexion"), {"langue": "en"}
        )
        self.assertContains(reponse, "Password")
        self.assertNotContains(reponse, "Mot de passe")

    def test_nom_domaine_utilise_nom_i18n(self):
        domaine = Domaine.objects.create(
            slug="bail-test",
            nom="Bail test",
            nom_i18n={"ar": "الكراء", "dar": "الكراء", "en": "Lease"},
        )
        self.assertEqual(_nom_domaine(domaine, "ar"), "الكراء")
        self.assertEqual(_nom_domaine(domaine, "en"), "Lease")


class AffichageDarijaCorpusTests(TestCase):
    def test_texte_point_utilise_traduction_voix(self):
        domaine = Domaine.objects.create(slug="bail", nom="Bail")
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=1,
            intitule="Question test",
            points={
                "1": {"fr": "Point un francais."},
                "4": {"fr": "Etape francaise."},
            },
        )
        TraductionDarija.objects.create(
            question=question,
            texte_darija="النقطة اللولة بالدارجة.",
            passages=["النقطة اللولة بالدارجة."],
            numero_lot=1,
            points_darija=[
                {
                    "point": 4,
                    "darija": "المرحلة بالدارجة.",
                    "passages": ["المرحلة بالدارجة."],
                }
            ],
        )
        self.assertEqual(
            question.texte_point(1, "dar"),
            ("النقطة اللولة بالدارجة.", True),
        )
        self.assertEqual(
            question.texte_point(4, "dar"),
            ("المرحلة بالدارجة.", True),
        )
