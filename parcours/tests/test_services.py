"""Tests du decoupage des points 4 et 5 en elements cochables
(Lot 2, agent PARCOURS).

Le decoupage est deterministe et ne reprend que le texte du
corpus : aucun element n'est invente, aucun texte n'est reformule.
"""
from django.test import TestCase

from parcours.services import (
    contenu_parcours,
    decouper_liste,
    points_controle,
)
from parcours.tests.utilitaires import creer_question


class DecouperListeTestCase(TestCase):
    """Formes observees dans le corpus : listes numerotees,
    phrases, listes a points-virgules, prose seule."""

    def test_liste_numerotee_points(self):
        texte = (
            "1. Demande tes rapports de test et lis-les. "
            "2. Note la date de reception. "
            "3. Envoie la contestation avant la fin du delai."
        )
        self.assertEqual(
            decouper_liste(texte),
            [
                "Demande tes rapports de test et lis-les",
                "Note la date de reception",
                "Envoie la contestation avant la fin du delai",
            ],
        )

    def test_liste_numerotee_parentheses(self):
        texte = (
            "1) Garde les preuves de test. "
            "2) Reclame par ecrit. "
            "3) Consulte un avocat de test."
        )
        self.assertEqual(
            decouper_liste(texte),
            [
                "Garde les preuves de test",
                "Reclame par ecrit",
                "Consulte un avocat de test",
            ],
        )

    def test_liste_numerotee_avec_reference(self):
        """Une reference entre parentheses (voir Q64) ne casse pas
        la detection de la liste numerotee."""
        texte = (
            "1. Demande tes rapports (voir Q64) et lis-les. "
            "2. Note la date de reception."
        )
        self.assertEqual(
            decouper_liste(texte),
            [
                "Demande tes rapports (voir Q64) et lis-les",
                "Note la date de reception",
            ],
        )

    def test_liste_phrases(self):
        texte = (
            "Le titre de test. Le plan de test. "
            "L'autorisation de test."
        )
        self.assertEqual(
            decouper_liste(texte),
            [
                "Le titre de test",
                "Le plan de test",
                "L'autorisation de test",
            ],
        )

    def test_pas_de_coupe_apres_abreviation(self):
        """Le point de "art. 17" ne coupe pas la phrase."""
        texte = (
            "Le texte de test fixe les cas (art. 17). "
            "En cas de litige de test, voir un avocat."
        )
        self.assertEqual(
            decouper_liste(texte),
            [
                "Le texte de test fixe les cas (art. 17)",
                "En cas de litige de test, voir un avocat",
            ],
        )

    def test_liste_points_virgules(self):
        texte = (
            "Messages de test ; preuves des paiements de test ; "
            "releves de test ; carte de test."
        )
        self.assertEqual(
            decouper_liste(texte),
            [
                "Messages de test",
                "preuves des paiements de test",
                "releves de test",
                "carte de test",
            ],
        )

    def test_prose_seule_un_element(self):
        texte = "Le texte de test ne dresse pas de liste."
        self.assertEqual(
            decouper_liste(texte),
            ["Le texte de test ne dresse pas de liste"],
        )

    def test_vide(self):
        self.assertEqual(decouper_liste(""), [])
        self.assertEqual(decouper_liste("   "), [])
        self.assertEqual(decouper_liste(None), [])

    def test_deterministe(self):
        texte = "1. Premier element de test. 2. Deuxieme element."
        self.assertEqual(decouper_liste(texte), decouper_liste(texte))


class ContenuParcoursTestCase(TestCase):
    """Correspondance des etapes avec les points du corpus."""

    def setUp(self):
        self.question = creer_question(
            "1. Etape un de test. 2. Etape deux de test.",
            "Piece un de test. Piece deux de test.",
        )

    def test_points_4_et_5(self):
        contenu = contenu_parcours(self.question)
        self.assertEqual(
            contenu["etapes"],
            ["Etape un de test", "Etape deux de test"],
        )
        self.assertEqual(
            contenu["pieces"],
            ["Piece un de test", "Piece deux de test"],
        )

    def test_faits_et_delais(self):
        contenu = contenu_parcours(self.question)
        self.assertIn("Point de test 1", contenu["faits"])
        self.assertIn("Point de test 6", contenu["delais"])

    def test_reponse_8_points(self):
        contenu = contenu_parcours(self.question)
        numeros = [point["numero"] for point in contenu["reponse"]["points"]]
        self.assertEqual(numeros, [1, 2, 3, 4, 5, 6, 7, 8])

    def test_points_controle_cles_stables(self):
        controles = points_controle(self.question)
        self.assertEqual(
            [point["cle"] for point in controles],
            ["e0", "e1", "p0", "p1"],
        )
        self.assertEqual(controles[0]["origine"], "etape")
        self.assertEqual(controles[2]["origine"], "piece")
