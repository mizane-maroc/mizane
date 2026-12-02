"""Tests de l'onglet Miroir F9 (P1.10).

Le gabarit onglet_miroir.html est rendu par la vue du parcours
(parcours:detail_parcours) : titre de l'onglet, avertissement
obligatoire, 3 arguments avec base legale et preuve a reunir,
lien vers le PDF Pacte quand le parcours existe, statut
NON_DISPONIBLE explicite quand la fiche n'existe pas encore.
Textes d'interface en 4 langues (fr, ar, dar, en), direction
rtl automatique pour ar et dar. Les arguments restent en
francais tels que stockes.
"""
import html
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from corpus.models import Domaine, QuestionVerifiee
from parcours.services import miroir_pour_question
from parcours.tests.test_miroir import (
    _points_test,
    creer_donnees_miroir,
)

Utilisateur = get_user_model()

TIRET_CADRATIN = "\u2014"
DEMI_CADRATIN = "\u2013"

AVERTISSEMENTS = {
    "fr": "Descriptif seulement",
    "ar": "وصفي فقط",
    "dar": "Ghir wasf",
    "en": "Descriptive only",
}

TITRES = {
    "fr": "Comment ton adversaire",
    "ar": "كيف يمكن للطرف الآخر",
    "dar": "Kifach l-khasm dyalek",
    "en": "How the other party",
}


def _creer_utilisateur(email):
    utilisateur = Utilisateur.objects.create(email=email)
    utilisateur.set_password("motdepasse-test-123")
    utilisateur.save()
    return utilisateur


def _url_detail(question, langue=None):
    url = reverse(
        "parcours:detail_parcours",
        kwargs={"question_id": question.id},
    )
    if langue:
        url += f"?langue={langue}"
    return url


class TestOngletMiroirRendu(TestCase):
    def setUp(self):
        creer_donnees_miroir()
        call_command("charger_miroir")
        self.client = Client()
        self.question = QuestionVerifiee.objects.get(
            domaine__slug="travail", numero=13
        )

    def test_rendu_avec_trois_arguments(self):
        reponse = self.client.get(_url_detail(self.question))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("Comment ton adversaire", contenu)
        self.assertIn("Descriptif seulement", contenu)
        self.assertIn("Argument 1", contenu)
        self.assertIn("Argument 2", contenu)
        self.assertIn("Argument 3", contenu)
        self.assertIn("Base légale", contenu)
        self.assertIn("Preuve à réunir dès aujourd'hui", contenu)
        self.assertNotIn("NON_DISPONIBLE", contenu)

    def test_rendu_avec_trois_arguments_ordre(self):
        """Les 3 arguments sont affiches dans l'ordre 1, 2, 3."""
        arguments = miroir_pour_question(self.question)
        self.assertEqual(len(arguments), 3)
        reponse = self.client.get(_url_detail(self.question))
        contenu = html.unescape(reponse.content.decode("utf-8"))
        positions = [
            contenu.index(argument["argument"])
            for argument in arguments
        ]
        self.assertEqual(positions, sorted(positions))

    def test_rendu_miroir_vide_non_disponible(self):
        domaine = Domaine.objects.get(slug="travail")
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=99,
            intitule="Question de test sans miroir",
            points=_points_test(["65"]),
        )
        reponse = self.client.get(_url_detail(question))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("Comment ton adversaire", contenu)
        self.assertIn("Descriptif seulement", contenu)
        self.assertIn("n'existe pas encore", contenu) if "langue=en" not in str(contenu)[:0] else self.assertIn("does not exist yet", contenu)
        self.assertIn("n'existe pas encore", contenu)
        self.assertNotIn("Argument 1", contenu)

    def test_lien_pacte_absent_sans_compte(self):
        """Sans compte, pas de parcours, donc pas de lien Pacte."""
        reponse = self.client.get(_url_detail(self.question))
        contenu = reponse.content.decode("utf-8")
        self.assertNotIn("fiche de rappel légal", contenu)

    def test_lien_pacte_present_quand_connecte(self):
        utilisateur = _creer_utilisateur("citoyen@test.ma")
        self.client.force_login(utilisateur)
        reponse = self.client.get(_url_detail(self.question))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("fiche de rappel légal", contenu)
        url_pacte = reverse(
            "dossiers:fiche_pacte",
            kwargs={"question_id": self.question.id},
        )
        self.assertIn(url_pacte, contenu)


class TestOngletMiroirLangues(TestCase):
    def setUp(self):
        creer_donnees_miroir()
        call_command("charger_miroir")
        self.client = Client()
        self.question = QuestionVerifiee.objects.get(
            domaine__slug="travail", numero=13
        )
        domaine = Domaine.objects.get(slug="travail")
        self.question_sans_miroir = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=99,
            intitule="Question de test sans miroir",
            points=_points_test(["65"]),
        )

    def test_titre_et_avertissement_quatre_langues(self):
        for langue in ("fr", "ar", "dar", "en"):
            with self.subTest(langue=langue):
                reponse = self.client.get(
                    _url_detail(self.question, langue)
                )
                self.assertEqual(reponse.status_code, 200)
                contenu = reponse.content.decode("utf-8")
                self.assertIn(TITRES[langue], contenu)
                self.assertIn(AVERTISSEMENTS[langue], contenu)
                self.assertNotIn("NON_DISPONIBLE", contenu)

    def test_non_disponible_quatre_langues(self):
        for langue in ("fr", "ar", "dar", "en"):
            with self.subTest(langue=langue):
                reponse = self.client.get(
                    _url_detail(self.question_sans_miroir, langue)
                )
                self.assertEqual(reponse.status_code, 200)
                contenu = reponse.content.decode("utf-8")
                attendu = {
                    "fr": "n'existe pas encore",
                    "en": "does not exist yet",
                    "ar": "غير موجودة بعد",
                    "dar": "ma zal ma kayna",
                }[langue]
                self.assertIn(attendu, contenu)
                self.assertNotIn("NON_DISPONIBLE", contenu)

    def test_rtl_arabe_et_darija(self):
        for langue in ("ar", "dar"):
            with self.subTest(langue=langue):
                reponse = self.client.get(
                    _url_detail(self.question, langue)
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertIn(
                    'dir="rtl"', reponse.content.decode("utf-8")
                )

    def test_pas_rtl_francais_et_anglais(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                reponse = self.client.get(
                    _url_detail(self.question, langue)
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertNotIn(
                    'dir="rtl"', reponse.content.decode("utf-8")
                )

    def test_arguments_restent_en_francais(self):
        """Les arguments stockes en francais sont rendus tels
        quels, meme quand l'interface est en arabe."""
        arguments = miroir_pour_question(self.question)
        self.assertEqual(len(arguments), 3)
        reponse = self.client.get(_url_detail(self.question, "ar"))
        contenu = html.unescape(reponse.content.decode("utf-8"))
        for argument in arguments:
            self.assertIn(argument["argument"], contenu)
            self.assertIn(argument["preuve"], contenu)


class TestOngletMiroirZeroTiret(TestCase):
    def setUp(self):
        creer_donnees_miroir()
        call_command("charger_miroir")
        self.client = Client()
        self.question = QuestionVerifiee.objects.get(
            domaine__slug="travail", numero=13
        )
        domaine = Domaine.objects.get(slug="travail")
        self.question_sans_miroir = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=99,
            intitule="Question de test sans miroir",
            points=_points_test(["65"]),
        )

    def test_zero_tiret_contenu_rendu_quatre_langues(self):
        """0 tiret cadratin et 0 demi-cadratin dans le contenu
        rendu, avec et sans miroir, dans les 4 langues."""
        for langue in ("fr", "ar", "dar", "en"):
            for question in (
                self.question,
                self.question_sans_miroir,
            ):
                with self.subTest(langue=langue, question=question.id):
                    reponse = self.client.get(
                        _url_detail(question, langue)
                    )
                    self.assertEqual(reponse.status_code, 200)
                    contenu = reponse.content.decode("utf-8")
                    self.assertNotIn(TIRET_CADRATIN, contenu)
                    self.assertNotIn(DEMI_CADRATIN, contenu)

    def test_zero_tiret_gabarit_onglet_miroir(self):
        chemin = (
            Path(__file__).resolve().parents[2]
            / "parcours"
            / "templates"
            / "parcours"
            / "onglet_miroir.html"
        )
        texte = chemin.read_text(encoding="utf-8")
        self.assertNotIn(TIRET_CADRATIN, texte)
        self.assertNotIn(DEMI_CADRATIN, texte)
