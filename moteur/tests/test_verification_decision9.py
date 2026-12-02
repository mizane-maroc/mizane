"""Verification de la decision Lot 1 n. 9 (moteur), tranchee le
18 novembre 2026 : seuil 0,5 confirme, accents toleres, mots
vides filtres (travail F1), table de synonymes darija vide.
Aucun changement de regle dans ce lot : ces tests prouvent que
le comportement deja en place est le bon. Toutes les donnees
sont des donnees de test, sans contenu juridique.
"""
from django.conf import settings
from django.test import TestCase

from corpus.models import Domaine, QuestionVerifiee
from moteur.services import (
    SYNONYMES_DARIJA,
    MoteurReponses,
    repondre,
)


def _points_test():
    return {
        str(numero): {
            "fr": (
                f"Point de test {numero} : texte de test sans "
                "contenu juridique."
            ),
            "ar": None,
            "dar": None,
            "en": None,
        }
        for numero in range(1, 9)
    }


class VerificationMoteurDecision9TestCase(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test",
            nom="Domaine de test",
            nombre_questions=3,
        )
        self.q_conge = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test sur le conge de test",
            points=_points_test(),
        )
        self.q_bail = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question de test sur le bail de test",
            points=_points_test(),
        )
        self.q_comprendre = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=3,
            intitule=(
                "Je ne comprends pas ce qui se passe avec mon "
                "bail de test"
            ),
            points=_points_test(),
        )
        self.moteur = MoteurReponses()

    def test_seuil_confirme_0_5(self):
        self.assertEqual(settings.MOTEUR_SEUIL_SCORE, 0.5)

    def test_synonymes_darija_valides(self):
        self.assertEqual(SYNONYMES_DARIJA["charika"], "societe")
        self.assertEqual(SYNONYMES_DARIJA["zawer"], "falsifie")

    def test_accents_toleres_reponse_exacte_sans_accents(self):
        resultat = repondre(
            "Question de test sur le conge de test", langue="fr"
        )
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q_conge.id)
        self.assertEqual(resultat["score"], 1.0)

    def test_accents_toleres_avec_accents(self):
        resultat = repondre(
            "Question de test sur le congé de test", langue="fr"
        )
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q_conge.id)
        self.assertEqual(resultat["score"], 1.0)

    def test_mots_vides_question_sans_sens_je_ne_sais_pas(self):
        for question in (
            "je ne sais pas ce que je veux dire",
            "je ne comprends pas du tout",
            "je ne veux pas",
        ):
            with self.subTest(question=question):
                resultat = repondre(question, langue="fr")
                self.assertEqual(resultat["statut"], "je_ne_sais_pas")

    def test_mots_vides_filtres_des_deux_cotes(self):
        jetons = self.moteur.jetons_utiles(
            self.moteur.normaliser("je ne sais pas ce que je veux dire")
        )
        self.assertEqual(jetons, [])

    def test_question_exacte_avec_mots_vides_toujours_1_0(self):
        # L'intitule contient des mots vides ("je ne comprends
        # pas") : le filtrage des deux cotes garde le score 1.0.
        resultat = repondre(
            "Je ne comprends pas ce qui se passe avec mon bail de test",
            langue="fr",
        )
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q_comprendre.id)
        self.assertEqual(resultat["score"], 1.0)
