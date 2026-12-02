"""Tests du point F2 (verification publique QR BO et QR sur documents sortants, lot F, P2)."""

from datetime import date

from django.test import RequestFactory, TestCase

from communs.constantes import ARTICLE_EN_VIGUEUR, PALIER_2, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from dossiers.models import DossierF8
from dossiers.services_qr_documents_f2 import (
    construire_qr_document_sortant,
    verifier_qr_reference_bo,
    vue_publique_verification_qr_bo,
)


class TestVerificationQrBoEtDocumentsF2(TestCase):
    """Verifie la verification publique QR BO, la presence du QR sur les documents et le refus sans ref complete."""

    def setUp(self):
        self.factory = RequestFactory()
        self.domaine = Domaine.objects.create(
            slug="travail-f2",
            nom="Droit du travail",
        )
        self.article_complet = ArticleBO.objects.create(
            loi_numero="65-99",
            loi_nom="Code du travail",
            article_numero="53",
            bo_numero="5210",
            bo_date=date(2004, 5, 6),
            bo_page="600",
            statut=ARTICLE_EN_VIGUEUR,
            date_verification=date(2026, 11, 18),
        )
        self.question_avec_bo = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Indemnite de licenciement",
            points={"2": {"fr": "Loi n° 65-99, art. 53 (BO n° 5210 du 6 mai 2004)."}},
        )
        self.question_avec_bo.articles.add(self.article_complet)

        self.question_sans_bo = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question sans reference BO complete",
        )

        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.f2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Omar Benjelloun",
            ville="Rabat",
        )
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.f2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Leila Kettani",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier F2",
            ville="Rabat",
            faits_resumes="Faits de test F2",
        )

    def test_verification_publique_qr_bo_et_vue_json(self):
        res = verifier_qr_reference_bo(
            bo_numero="5210",
            bo_date=date(2004, 5, 6),
            loi_numero="65-99",
            article_numero="53",
        )
        self.assertTrue(res["valide"])
        self.assertEqual(res["bo_numero"], "5210")
        self.assertIsNotNone(res["url_bo"])
        self.assertIsNotNone(res["qr_png_octets"])

        req = self.factory.get(
            "/qr/verifier/",
            {"bo_numero": "5210", "bo_date": "2004-05-06"},
        )
        rep = vue_publique_verification_qr_bo(req)
        self.assertEqual(rep.status_code, 200)

    def test_qr_sur_documents_sortants_et_refus_sans_reference_complete(self):
        for type_doc in ("pacte", "bordereau", "bundle"):
            doc_qr = construire_qr_document_sortant(
                type_document=type_doc,
                question=self.question_avec_bo,
                dossier=self.dossier,
            )
            self.assertTrue(doc_qr["valide"])
            self.assertIsNotNone(doc_qr["qr_png_octets"])
            self.assertIsNotNone(doc_qr["url_bo"])

        doc_incomplet = construire_qr_document_sortant(
            type_document="pacte",
            question=self.question_sans_bo,
        )
        self.assertFalse(doc_incomplet["valide"])
        self.assertIsNone(doc_incomplet["qr_png_octets"])
        self.assertIsNone(doc_incomplet["url_bo"])
