"""Tests de la trace de generation du Pacte apres succes
(cahier des charges, point P1.8).

Regle centrale : la trace est creee uniquement apres une
generation reussie du PDF. Aucune trace orpheline en cas
d'echec du generateur, de PDF vide, ou d'URL BO invalide.
Le parcours est optionnel : la trace est liee au parcours
quand il existe, sinon elle est enregistree sans parcours,
et le telechargement d'une fiche ne cree jamais de parcours.
"""
import hashlib

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from comptes.models import Citoyen
from corpus.models import ArticleBO
from dossiers.models import TraceGenerationPacte
from dossiers.services_trace_pacte import generer_pacte_et_tracer
from dossiers.tests.test_pacte import (
    POINT2_SANS_BO,
    creer_question_test,
    texte_pdf,
)
from parcours.models import Parcours

Utilisateur = get_user_model()

URL_BO_ATTENDUE = (
    "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5210_Ar.pdf"
)


def creer_utilisateur_citoyen(email="citoyen@example.com"):
    utilisateur = Utilisateur(
        email=email, role="citoyen"
    )
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )
    return utilisateur


def creer_parcours(utilisateur, question=None):
    if question is None:
        question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="532",
        )
        question.articles.add(article)
    return Parcours.objects.create(
        utilisateur=utilisateur, question=question
    )


class TestTraceApresSucces(TestCase):
    def test_trace_creee_avec_sha256_et_url_bo(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)
        pdf, infos, trace = generer_pacte_et_tracer(
            parcours.question, utilisateur, parcours=parcours
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(TraceGenerationPacte.objects.count(), 1)
        self.assertEqual(trace.parcours, parcours)
        self.assertEqual(trace.utilisateur, utilisateur)
        self.assertEqual(trace.url_bo_cible, URL_BO_ATTENDUE)
        self.assertEqual(trace.url_bo_cible, infos["url_bo"])
        self.assertEqual(trace.langue, "fr")
        self.assertEqual(
            trace.sha256_pdf,
            hashlib.sha256(pdf).hexdigest(),
        )
        self.assertEqual(len(trace.sha256_pdf), 64)
        self.assertIsNotNone(trace.genere_le)

    def test_trace_sans_parcours(self):
        utilisateur = creer_utilisateur_citoyen()
        question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="532",
        )
        question.articles.add(article)
        pdf, _infos, trace = generer_pacte_et_tracer(
            question, utilisateur
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(TraceGenerationPacte.objects.count(), 1)
        self.assertIsNone(trace.parcours)
        self.assertEqual(Parcours.objects.count(), 0)

    def test_nom_citoyen_derive_du_profil(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)
        pdf, _infos, _trace = generer_pacte_et_tracer(
            parcours.question, utilisateur, parcours=parcours
        )
        self.assertIn("Citoyen Test", texte_pdf(pdf))

    def test_langue_enregistree(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)
        _pdf, _infos, trace = generer_pacte_et_tracer(
            parcours.question,
            utilisateur,
            parcours=parcours,
            langue="ar",
        )
        self.assertEqual(trace.langue, "ar")


class TestTraceApresEchec(TestCase):
    def test_generateur_qui_leve_aucune_trace(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)

        def generation_en_echec(question, **kwargs):
            raise ValueError("Echec simule du generateur.")

        with self.assertRaises(ValueError):
            generer_pacte_et_tracer(
                parcours.question,
                utilisateur,
                parcours=parcours,
                fonction_generation=generation_en_echec,
            )
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)

    def test_question_sans_reference_bo_aucune_trace(self):
        utilisateur = creer_utilisateur_citoyen()
        question = creer_question_test(
            point2=POINT2_SANS_BO, numero=2
        )
        parcours = Parcours.objects.create(
            utilisateur=utilisateur, question=question
        )
        with self.assertRaises(ValueError):
            generer_pacte_et_tracer(
                question, utilisateur, parcours=parcours
            )
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)

    def test_pdf_vide_aucune_trace(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)

        def generation_vide(question, **kwargs):
            return b"", {"url_bo": URL_BO_ATTENDUE}

        with self.assertRaises(ValueError):
            generer_pacte_et_tracer(
                parcours.question,
                utilisateur,
                parcours=parcours,
                fonction_generation=generation_vide,
            )
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)

    def test_url_bo_piege_refusee_aucune_trace(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)

        def generation_piege(question, **kwargs):
            return (
                b"%PDF-faux",
                {"url_bo": "https://sgg.gov.ma.evil.com/BO.pdf"},
            )

        with self.assertRaises(ValidationError):
            generer_pacte_et_tracer(
                parcours.question,
                utilisateur,
                parcours=parcours,
                fonction_generation=generation_piege,
            )
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)

    def test_url_bo_non_sgg_refusee_aucune_trace(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)

        def generation_piege(question, **kwargs):
            return (
                b"%PDF-faux",
                {"url_bo": "https://example.com/BO_5210_Ar.pdf"},
            )

        with self.assertRaises(ValidationError):
            generer_pacte_et_tracer(
                parcours.question,
                utilisateur,
                parcours=parcours,
                fonction_generation=generation_piege,
            )
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)

    def test_url_bo_www_piege_refusee_aucune_trace(self):
        utilisateur = creer_utilisateur_citoyen()
        parcours = creer_parcours(utilisateur)

        def generation_piege(question, **kwargs):
            return (
                b"%PDF-faux",
                {"url_bo": "https://www.sgg.gov.ma.evil.com/BO.pdf"},
            )

        with self.assertRaises(ValidationError):
            generer_pacte_et_tracer(
                parcours.question,
                utilisateur,
                parcours=parcours,
                fonction_generation=generation_piege,
            )
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)


class TestVuePacteTrace(TestCase):
    def setUp(self):
        self.utilisateur = creer_utilisateur_citoyen()
        self.question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="532",
        )
        self.question.articles.add(article)
        self.client = Client()
        self.url = reverse(
            "dossiers:fiche_pacte",
            kwargs={"question_id": self.question.id},
        )

    def test_post_cree_une_trace_sans_creer_de_parcours(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(
            self.url,
            {
                "nom_citoyen": "Citoyen Test",
                "destinataire": "Mon proprietaire",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertEqual(TraceGenerationPacte.objects.count(), 1)
        trace = TraceGenerationPacte.objects.get()
        self.assertEqual(trace.utilisateur, self.utilisateur)
        self.assertIsNone(trace.parcours)
        self.assertEqual(Parcours.objects.count(), 0)
        self.assertEqual(trace.url_bo_cible, URL_BO_ATTENDUE)
        contenu = b"".join(reponse.streaming_content)
        self.assertEqual(
            trace.sha256_pdf,
            hashlib.sha256(contenu).hexdigest(),
        )

    def test_post_avec_parcours_existant_lie_la_trace(self):
        parcours = Parcours.objects.create(
            utilisateur=self.utilisateur, question=self.question
        )
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(
            self.url,
            {
                "nom_citoyen": "Citoyen Test",
                "destinataire": "Mon proprietaire",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(TraceGenerationPacte.objects.count(), 1)
        trace = TraceGenerationPacte.objects.get()
        self.assertEqual(trace.parcours, parcours)
        self.assertEqual(Parcours.objects.count(), 1)

    def test_post_en_echec_ne_cree_pas_de_trace(self):
        question = creer_question_test(
            point2=POINT2_SANS_BO, numero=2
        )
        url = reverse(
            "dossiers:fiche_pacte",
            kwargs={"question_id": question.id},
        )
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(url, {})
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(TraceGenerationPacte.objects.count(), 0)
