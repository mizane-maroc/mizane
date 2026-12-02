from django.test import TestCase
from django.urls import reverse

from corpus.models import ArticleBO, Domaine


class BibliothequeTests(TestCase):
    def test_page_bibliotheque(self):
        domaine = Domaine.objects.create(slug="bail", nom="Bail", nombre_questions=1)
        ArticleBO.objects.create(loi_numero="67-12", article_numero="45", bo_numero="6208", domaine=domaine)
        reponse = self.client.get(reverse("corpus:page_bibliotheque"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "67-12")
        reponse = self.client.get(reverse("corpus:page_bibliotheque"), {"q": "67-12"})
        self.assertContains(reponse, "art. 45")

    def test_page_bibliotheque_traduite(self):
        domaine = Domaine.objects.create(
            slug="bail", nom="Bail / Location Résidentielle", nombre_questions=1
        )
        ArticleBO.objects.create(
            loi_numero="67-12", article_numero="45", bo_numero="6208", domaine=domaine
        )
        reponse = self.client.get(reverse("corpus:page_bibliotheque"), {"langue": "ar"})
        self.assertContains(reponse, "مكتبة النصوص")
        self.assertContains(reponse, "ابحث")
        self.assertContains(reponse, "الكراء السكني")
        self.assertNotContains(reponse, "Bibliothèque des textes")
        reponse = self.client.get(reverse("corpus:page_bibliotheque"), {"langue": "dar"})
        self.assertContains(reponse, "قلّب")
        self.assertContains(reponse, "الكراء السكني")
        reponse = self.client.get(reverse("corpus:page_bibliotheque"), {"langue": "en"})
        self.assertContains(reponse, "Text library")
        self.assertContains(reponse, "Residential lease")
        self.assertNotContains(reponse, "Tous les domaines")
