"""Tests du point I3 (page publique de verification QR BO, lot I)."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from communs.constantes import ARTICLE_EN_VIGUEUR
from corpus.models import ArticleBO, Domaine


class TestPagePubliqueQrBoI3(TestCase):
    """Verifie l'acces public, la validation d'une reference BO valide et le refus d'une reference incomplete."""

    def setUp(self):
        self.domaine = Domaine.objects.create(slug="qr-i3", nom="Domaine QR I3")
        self.article = ArticleBO.objects.create(
            loi_numero="65-99",
            loi_nom="Code du travail",
            article_numero="53",
            bo_numero="5210",
            bo_date=date(2004, 5, 6),
            bo_page="600",
            statut=ARTICLE_EN_VIGUEUR,
            domaine=self.domaine,
        )
        self.url = reverse("dossiers:page_publique_qr_bo")

    def test_page_publique_accessible_sans_connexion(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Verification publique du QR code BO")

    def test_verification_reference_bo_valide_affiche_url_et_qr(self):
        reponse = self.client.get(
            self.url,
            {
                "bo_numero": "5210",
                "bo_date": "2004-05-06",
                "loi_numero": "65-99",
                "article_numero": "53",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Reference BO valide")
        self.assertContains(
            reponse,
            "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5210_Ar.pdf",
        )
        self.assertContains(reponse, "data:image/png;base64,")

    def test_reference_incomplete_et_absence_identite_ou_dossier(self):
        reponse = self.client.get(
            self.url,
            {"bo_numero": "5210"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Reference non verifiee")
        self.assertNotContains(reponse, "dossier_id")
