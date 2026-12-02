"""Tests des corrections Lot 2 du moteur : accents, mots vides.

Toutes les donnees de test sont CLAIREMENT FAUSSES et marquees
comme telles ("de test", "sans contenu juridique") : elles ne
contiennent aucun droit invente et ne servent qu'a verifier les
regles de normalisation. Les deux observations du Lot 1 sont
couvertes : question exacte sans accents (reponse directe, pas de
liste) et question sans sens avec des mots courants (je ne sais
pas, pas de liste).
"""
from django.test import TestCase

from corpus.models import Domaine, QuestionVerifiee
from moteur.services import SYNONYMES_DARIJA, MoteurReponses, repondre


def _points_test():
    """8 points de test, sans contenu juridique."""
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


class NormalisationLot2TestCase(TestCase):
    """Base : 1 domaine de test, 3 questions sans accents, 1 avec."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test",
            nom="Domaine de test",
            nombre_questions=4,
        )
        self.q1 = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test numero 1",
            points=_points_test(),
        )
        self.q2 = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question de test numero 2",
            points=_points_test(),
        )
        self.q3 = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=3,
            intitule="Question de test numero 3",
            points=_points_test(),
        )
        self.q4 = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=4,
            intitule="Titre avec accents numéro quatre : café et élève",
            points=_points_test(),
        )
        self.moteur = MoteurReponses()

    def test_normaliser_ne_retire_pas_les_mots_vides(self):
        # normaliser ne fait que minuscules, accents, ponctuation,
        # espaces : le filtrage des mots vides se fait a l'etape 3,
        # sur la question et sur l'intitule, des deux cotes.
        self.assertEqual(
            self.moteur.normaliser("  QUESTION   de Test, Numero 1 ! "),
            "question de test numero 1",
        )

    def test_jetons_utiles_retire_les_mots_vides(self):
        self.assertEqual(
            self.moteur.jetons_utiles("question de test numero 1"),
            ["question", "test", "numero", "1"],
        )
        self.assertEqual(
            self.moteur.jetons_utiles("je ne sais pas ce que je veux"),
            [],
        )

    def test_question_exacte_sans_accents_reponse_directe(self):
        # Observation Lot 1 : la question exacte sans accents
        # donnait une liste de proches a 0.8. Elle donne maintenant
        # la reponse directe a 1.0, parce que l'intitule est filtre
        # comme la question.
        resultat = repondre(
            "Titre avec accents numero quatre : cafe et eleve",
            langue="fr",
        )
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q4.id)
        self.assertEqual(resultat["score"], 1.0)

    def test_question_exacte_avec_accents_reponse_directe(self):
        resultat = repondre(
            "Titre avec accents numéro quatre : café et élève",
            langue="fr",
        )
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q4.id)
        self.assertEqual(resultat["score"], 1.0)

    def test_question_sans_sens_mots_courants_je_ne_sais_pas(self):
        # Observation Lot 1 : une question sans sens composee de
        # mots courants rendait une liste de proches. Les mots
        # vides filtres, il ne reste aucun jeton utile.
        for texte in (
            "je ne sais pas ce que je veux dire",
            "je ne comprends pas du tout",
            "je ne sais pas",
            "je ne veux pas",
        ):
            with self.subTest(texte=texte):
                resultat = repondre(texte, langue="fr")
                self.assertEqual(resultat["statut"], "je_ne_sais_pas")
                self.assertEqual(resultat["questions_proches"], [])

    def test_question_partielle_reste_liste_proches(self):
        # Les 4 jetons sont dans les 3 premiers intitules : 3
        # resultats a 0.8, donc une liste de proches, pas une
        # reponse tranchee. Le filtrage ne change pas ce cas.
        resultat = repondre("Question de test numero", langue="fr")
        self.assertEqual(resultat["statut"], "liste_proches")
        self.assertEqual(len(resultat["questions_proches"]), 3)

    def test_recherche_sans_jeton_utile_liste_vide(self):
        self.assertEqual(
            self.moteur.rechercher("je ne sais pas"), []
        )
        self.assertEqual(self.moteur.rechercher(""), [])

    def test_synonymes_darija_valides_et_mot_inconnu_inchange(self):
        # Equivalences de mots validees par le test citoyen du
        # 25 novembre 2026 : un mot inconnu reste inchange.
        self.assertEqual(SYNONYMES_DARIJA["كارية"], "bail")
        self.assertEqual(SYNONYMES_DARIJA["التعويض"], "indemnite")
        self.assertEqual(self.moteur.normaliser("motinconnu"), "motinconnu")

    def test_normaliser_recit_darija_location(self):
        normalise = self.moteur.normaliser(
            "أنا كارية عند واحد السيد ودابة بغا دارو وقلت ليه "
            "منخرجش حتى تعطيني التعويض وانا نخلص ليه لكرا"
        )
        for jeton in ("bail", "reprendre", "logement", "conge", "indemnite", "loyer"):
            self.assertIn(jeton, normalise.split())
