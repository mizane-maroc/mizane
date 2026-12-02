"""Tests du Miroir de l'Adversaire (F9, cahier des charges,
section 4.14.4).

Le contenu de test reprend la structure du vrai contenu (7
questions, 3 arguments) avec des articles BO de test : les
textes des arguments viennent du fichier de donnees, jamais
inventes ici.
"""
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from parcours.models import ArgumentMiroir
from parcours.services import (
    contenu_miroir_interdit,
    miroir_pour_question,
)

# (domaine, numero, numeros d'articles cites dans les points 1-3)
QUESTIONS_MIROIR = [
    ("travail", 13, ["65", "41", "532"]),
    ("bail", 22, ["44", "46", "48"]),
    ("bail", 17, ["22", "25", "27"]),
    ("circulation", 32, ["20", "36"]),
    ("credit-banque", 7, ["104", "103", "106"]),
    ("recouvrement", 59, ["506-507", "509", "512"]),
    ("immobilier", 19, ["618-7", "618-12", "618-14"]),
]

LOIS = {
    "travail": "65-99",
    "bail": "67-12",
    "circulation": "17-99",
    "credit-banque": "31-8",
    "recouvrement": "58-25",
    "immobilier": "DOC",
}


def _points_test(citations):
    """Points 1 a 3 de test qui citent les articles, sans contenu
    juridique reel."""
    points = {}
    for numero in range(1, 9):
        points[str(numero)] = {
            "fr": f"Point de test {numero}.",
            "ar": None,
            "dar": None,
            "en": None,
        }
    points["1"]["fr"] = (
        "Point de test 1 : texte de test qui cite "
        + ", ".join(f"art. {c}" for c in citations)
        + " et le dahir de 1984."
    )
    points["2"]["fr"] = (
        "Point de test 2 : texte de test qui cite "
        + ", ".join(f"Art. {c}" for c in citations)
        + "."
    )
    points["3"]["fr"] = "Point de test 3."
    return points


def creer_donnees_miroir():
    """Cree les 7 questions de test et leurs articles BO, comme
    dans le vrai corpus (liens directs, sauf l'article du dahir
    pour la circulation Q32, cite seulement dans le texte)."""
    for domaine_slug, numero, citations in QUESTIONS_MIROIR:
        domaine, _ = Domaine.objects.get_or_create(
            slug=domaine_slug,
            defaults={"nom": domaine_slug, "nombre_questions": 1},
        )
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=numero,
            intitule=f"Question de test {domaine_slug} {numero}",
            points=_points_test(citations),
        )
        loi = LOIS[domaine_slug]
        for article_numero in citations:
            article, _ = ArticleBO.objects.get_or_create(
                loi_numero=loi,
                article_numero=article_numero,
                defaults={"loi_nom": f"Loi de test {loi}"},
            )
            question.articles.add(article)
    # Article du dahir cite dans le texte de la question
    # circulation Q32, sans lien direct.
    ArticleBO.objects.get_or_create(
        loi_numero="1-84-177",
        article_numero="1",
        defaults={"loi_nom": "Dahir de test"},
    )


class TestChargementMiroir(TestCase):
    def setUp(self):
        creer_donnees_miroir()

    def test_chargement_21_arguments(self):
        call_command("charger_miroir")
        self.assertEqual(ArgumentMiroir.objects.count(), 21)
        for domaine_slug, numero, _citations in QUESTIONS_MIROIR:
            question = QuestionVerifiee.objects.get(
                domaine__slug=domaine_slug, numero=numero
            )
            arguments = miroir_pour_question(question)
            self.assertEqual(len(arguments), 3)
            self.assertEqual(
                [a["ordre"] for a in arguments], [1, 2, 3]
            )
            for argument in arguments:
                self.assertTrue(argument["article"].pk)
                self.assertEqual(
                    contenu_miroir_interdit(
                        argument["argument"]
                    ),
                    [],
                )
                self.assertEqual(
                    contenu_miroir_interdit(argument["preuve"]),
                    [],
                )

    def test_chargement_idempotent(self):
        call_command("charger_miroir")
        call_command("charger_miroir")
        self.assertEqual(ArgumentMiroir.objects.count(), 21)

    def test_sans_contenu_pas_de_miroir(self):
        domaine = Domaine.objects.get(slug="travail")
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=99,
            intitule="Question de test sans miroir",
            points=_points_test(["65"]),
        )
        self.assertEqual(miroir_pour_question(question), [])


class TestVueMiroir(TestCase):
    def setUp(self):
        creer_donnees_miroir()
        call_command("charger_miroir")
        self.client = Client()

    def test_parcours_affiche_le_miroir(self):
        question = QuestionVerifiee.objects.get(
            domaine__slug="travail", numero=13
        )
        reponse = self.client.get(
            reverse(
                "parcours:detail_parcours",
                kwargs={"question_id": question.id},
            )
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("Comment ton adversaire", contenu)
        self.assertIn("Descriptif seulement", contenu)
        self.assertIn("Argument 1", contenu)
        self.assertIn("Argument 3", contenu)
        self.assertIn("Preuve à réunir dès aujourd'hui", contenu)
        section = contenu.split("Comment ton adversaire")[1].split(
            "Vérifier un document"
        )[0]
        self.assertEqual(contenu_miroir_interdit(section), [])

    def test_parcours_sans_miroir_affiche_non_disponible(self):
        """P1.10 : sans fiche Miroir, l'onglet affiche le statut
        NON_DISPONIBLE explicitement, avec le titre et
        l'avertissement, et aucun argument."""
        domaine = Domaine.objects.get(slug="travail")
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=99,
            intitule="Question de test sans miroir",
            points=_points_test(["65"]),
        )
        reponse = self.client.get(
            reverse(
                "parcours:detail_parcours",
                kwargs={"question_id": question.id},
            )
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("Comment ton adversaire", contenu)
        self.assertIn("Descriptif seulement", contenu)
        self.assertIn("n'existe pas encore", contenu) if "langue=en" not in str(contenu)[:0] else self.assertIn("does not exist yet", contenu)
        self.assertNotIn("Argument 1", contenu)
