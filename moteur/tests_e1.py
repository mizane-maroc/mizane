"""Tests du service E1 (arbre de qualification et repli F1)."""
from django.test import TestCase

from comptes.models import Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from moteur.models import HistoriqueRecherche
from moteur.services_e1 import ARBRE_QUALIFICATION_E1, qualifier_par_arbre_e1


class ArbreQualificationE1Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="citoyen.e1@mizane.ma",
            password="MotDePasseValide123!",
        )
        self.domaine_travail = Domaine.objects.create(
            slug="travail",
            nom="Droit du travail",
        )
        self.question_t1 = QuestionVerifiee.objects.create(
            domaine=self.domaine_travail,
            numero=1,
            intitule="Indemnite de licenciement abusif",
            intitule_i18n={"dar": "تعويض الطرد التعسفي"},
            points={
                "1": {"fr": "Explication simple."},
                "2": {"fr": "Texte applicable."},
                "3": {"fr": "Conditions."},
                "4": {"fr": "1. Rassembler le contrat. 2. Saisir l'inspecteur."},
                "5": {"fr": "1. Contrat de travail. 2. Lettre de licenciement."},
                "6": {"fr": "Delai legal applicable."},
                "7": {"fr": "Recours possible."},
                "8": {"fr": "Conseil pratique."},
            },
        )

    def test_arbre_ferme_contient_3_a_5_questions(self):
        self.assertGreaterEqual(len(ARBRE_QUALIFICATION_E1), 3)
        self.assertLessEqual(len(ARBRE_QUALIFICATION_E1), 5)

    def test_qualification_nominale_oriente_vers_question_corpus(self):
        resultat = qualifier_par_arbre_e1(
            {"racine": "travail", "travail_motif": "oui"}
        )
        self.assertEqual(resultat["statut"], "oriente")
        self.assertFalse(resultat["repli_f1"])
        self.assertEqual(resultat["questions"], [self.question_t1])

    def test_branche_intermediaire_retourne_noeud_suivant(self):
        resultat = qualifier_par_arbre_e1({"racine": "travail"})
        self.assertEqual(resultat["statut"], "en_cours")
        self.assertEqual(resultat["noeud_suivant"], "travail_motif")

    def test_aucune_correspondance_declenche_repli_f1_avec_darija_arabe(self):
        resultat = qualifier_par_arbre_e1(
            {"racine": "autre"},
            langue="dar",
            texte_repli="Indemnite de licenciement abusif",
            utilisateur=self.utilisateur,
        )
        self.assertEqual(resultat["statut"], "repli_f1")
        self.assertTrue(resultat["repli_f1"])
        self.assertEqual(resultat["questions"], [])
        self.assertIsNotNone(resultat["resultat_f1"])
        self.assertEqual(
            resultat["resultat_f1"]["question"]["id"],
            self.question_t1.id,
        )
        self.assertEqual(HistoriqueRecherche.objects.count(), 1)

    def test_choix_inconnu_ou_question_absente_base_declenche_repli_f1(self):
        resultat = qualifier_par_arbre_e1(
            {"racine": "travail", "travail_motif": "non"}
        )
        self.assertEqual(resultat["statut"], "repli_f1")
        self.assertTrue(resultat["repli_f1"])
        self.assertIsNone(resultat["resultat_f1"])
