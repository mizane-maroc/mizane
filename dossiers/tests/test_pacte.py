"""Tests de la Fiche de Rappel Légal du Pacte Amiable (cahier des
charges, section 4.14.5).

Les données de test sont clairement fausses et ne contiennent
aucun droit inventé : elles reprennent la structure du vrai
corpus (point 2 avec BO et traduction française) pour vérifier
les règles de la fiche.
"""
import io
import unittest

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from pypdf import PdfReader

from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from dossiers.services_pacte import (
    MENACES_PACTE,
    TITRE_FICHE,
    extraire_reference_bo,
    generer_fiche_pacte,
    reference_bo_pour_question,
    url_bo_pdf,
)

Utilisateur = get_user_model()

POINT2_AVEC_BO = (
    "Art. 65. Arabe : « texte arabe de test ». Traduction "
    "française (TRADUCTION, BO n° 5210 du 6 mai 2004 ; seul "
    "l'arabe fait foi) : « Sous peine de déchéance, l'action en "
    "justice doit être portée devant le tribunal compétent dans "
    "un délai de 90 jours. »"
)

POINT2_SANS_BO = (
    "Art. 20. Texte de test sans référence au Bulletin officiel."
)


def creer_question_test(numero=1, point2=POINT2_AVEC_BO, slug="test"):
    domaine, _ = Domaine.objects.get_or_create(
        slug=slug,
        defaults={"nom": "Domaine de test", "nombre_questions": 1},
    )
    points = {}
    for numero_point in range(1, 9):
        points[str(numero_point)] = {
            "fr": f"Point de test {numero_point}.",
            "ar": None,
            "dar": None,
            "en": None,
        }
    points["1"]["fr"] = (
        "Point de test 1 : explication simple de test."
    )
    points["2"]["fr"] = point2
    return QuestionVerifiee.objects.create(
        domaine=domaine,
        numero=numero,
        intitule="Question de test pour le Pacte",
        points=points,
    )


def texte_pdf(pdf_octets):
    lecteur = PdfReader(io.BytesIO(pdf_octets))
    return "\n".join(
        (page.extract_text() or "") for page in lecteur.pages
    )


class TestUrlBo(TestCase):
    def test_bo_recent(self):
        self.assertEqual(
            url_bo_pdf("7437", 2025),
            "https://www.sgg.gov.ma/BO/AR/3111/2025/BO_7437_Ar.pdf",
        )
        self.assertEqual(
            url_bo_pdf("7536", 2026),
            "https://www.sgg.gov.ma/BO/AR/3111/2026/BO_7536_Ar.pdf",
        )

    def test_bo_ancien(self):
        self.assertEqual(
            url_bo_pdf("5210", 2004),
            "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5210_Ar.pdf",
        )
        self.assertEqual(
            url_bo_pdf("5184", 2004),
            "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5184_Ar.pdf",
        )

    def test_extraction_reference_bo(self):
        numero, bo_date = extraire_reference_bo(POINT2_AVEC_BO)
        self.assertEqual(numero, "5210")
        self.assertEqual(
            (bo_date.year, bo_date.month, bo_date.day),
            (2004, 5, 6),
        )
        self.assertIsNone(extraire_reference_bo(POINT2_SANS_BO))


class TestReferenceBo(TestCase):
    def test_article_lie_avec_bo_en_base(self):
        question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="62",
            bo_numero="5210",
            bo_date="2004-05-06",
        )
        question.articles.add(article)
        reference = reference_bo_pour_question(question)
        self.assertIsNotNone(reference)
        self.assertEqual(reference["bo_numero"], "5210")
        self.assertEqual(reference["bo_date"].year, 2004)

    def test_reference_lue_dans_le_point2(self):
        question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="532",
        )
        question.articles.add(article)
        reference = reference_bo_pour_question(question)
        self.assertIsNotNone(reference)
        self.assertEqual(reference["bo_numero"], "5210")
        self.assertEqual(reference["article"], article)

    def test_sans_reference_complete(self):
        question = creer_question_test(
            point2=POINT2_SANS_BO, numero=2
        )
        self.assertIsNone(reference_bo_pour_question(question))


class TestGenerationFiche(TestCase):
    def setUp(self):
        self.question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="532",
        )
        self.question.articles.add(article)

    def test_pdf_valide_et_titre_sans_officiel(self):
        pdf, infos = generer_fiche_pacte(
            self.question,
            nom_citoyen="Citoyen Test",
            destinataire="Mon propriétaire",
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(
            infos["url_bo"],
            "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5210_Ar.pdf",
        )
        texte = texte_pdf(pdf)
        self.assertIn(TITRE_FICHE, texte)
        titre = [
            ligne
            for ligne in texte.split("\n")
            if "Fiche de Rappel" in ligne
        ]
        self.assertEqual(len(titre), 1)
        self.assertNotIn("Officiel", titre[0])
        self.assertIn("Citoyen Test", texte)
        self.assertIn("Mon propriétaire", texte)
        self.assertIn("BO_5210_Ar.pdf", texte)
        self.assertIn("Bulletin officiel", texte)
        self.assertIn("Sous peine de déchéance", texte)
        self.assertIn("régler cette situation à l'amiable", texte)

    def test_cadre_sans_menace(self):
        pdf, _infos = generer_fiche_pacte(self.question)
        texte = texte_pdf(pdf)
        debut = texte.find("La loi dit :")
        fin = texte.find("Référence :", debut)
        cadre = texte[:debut] + texte[fin:]
        for menace in MENACES_PACTE:
            self.assertNotIn(
                menace,
                cadre.lower(),
                f"Mot de menace dans le cadre : {menace}",
            )

    def test_qr_decode_vers_le_bo(self):
        try:
            import zxingcpp
        except ImportError:
            raise unittest.SkipTest(
                "zxingcpp absent : décodage QR non vérifié."
            )

        pdf, infos = generer_fiche_pacte(self.question)
        lecteur = PdfReader(io.BytesIO(pdf))
        images = list(lecteur.pages[0].images)
        self.assertTrue(images, "Aucune image dans la fiche.")
        decodes = []
        for image in images:
            pilote = image.image
            if pilote is None:
                continue
            resultats = zxingcpp.read_barcodes(pilote)
            decodes.extend(r.text for r in resultats)
        self.assertIn(infos["url_bo"], decodes)
        self.assertTrue(
            infos["url_bo"].startswith("https://www.sgg.gov.ma/BO/")
        )

    def test_sans_reference_leve_une_erreur(self):
        question = creer_question_test(
            point2=POINT2_SANS_BO, numero=2
        )
        with self.assertRaises(ValueError):
            generer_fiche_pacte(question)


class TestVuePacte(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur(
            email="citoyen@example.com", role="citoyen"
        )
        self.utilisateur.set_password("motdepasse123")
        self.utilisateur.save()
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

    def test_anonyme_redirige_vers_connexion(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 302)

    def test_get_affiche_la_reference(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("Fiche de Rappel Légal", contenu)
        self.assertIn("5210", contenu)

    def test_post_telecharge_le_pdf(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(
            self.url,
            {
                "nom_citoyen": "Citoyen Test",
                "destinataire": "Mon propriétaire",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertIn(
            "fiche-rappel-legal.pdf",
            reponse["Content-Disposition"],
        )
        contenu = b"".join(reponse.streaming_content)
        self.assertTrue(contenu.startswith(b"%PDF"))

    def test_sans_reference_erreur_400(self):
        question = creer_question_test(
            point2=POINT2_SANS_BO, numero=2
        )
        url = reverse(
            "dossiers:fiche_pacte",
            kwargs={"question_id": question.id},
        )
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(
            "ne peut pas être générée",
            reponse.content.decode("utf-8"),
        )
        reponse = self.client.post(url, {})
        self.assertEqual(reponse.status_code, 400)
