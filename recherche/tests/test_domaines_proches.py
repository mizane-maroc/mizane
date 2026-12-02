"""Tests des domaines proches (Lot 2, F1).

La similarité est une proportion simple et déterministe entre les
mots utiles de la question et les mots du nom de domaine. Aucun
domaine n'est proposé au hasard : sans mot partagé, la liste est
vide.
"""
from django.test import TestCase

from corpus.models import Domaine
from moteur.services import MoteurReponses
from recherche.services import domaines_proches


class DomainesProchesTestCase(TestCase):
    def setUp(self):
        Domaine.objects.create(
            slug="travail",
            nom="Travail",
            nombre_questions=0,
        )
        Domaine.objects.create(
            slug="bail-location-residentielle",
            nom="Bail / Location Résidentielle",
            nombre_questions=0,
        )
        Domaine.objects.create(
            slug="famille",
            nom="Famille",
            nombre_questions=0,
        )
        Domaine.objects.create(
            slug="zanzibar",
            nom="Zanzibar",
            nombre_questions=0,
        )

    def test_domaine_exact_propose_en_tete(self):
        trouves = domaines_proches(
            MoteurReponses.normaliser("travail")
        )
        self.assertEqual(len(trouves), 1)
        self.assertEqual(trouves[0]["slug"], "travail")
        self.assertEqual(trouves[0]["nom"], "Travail")
        self.assertEqual(trouves[0]["score"], 1.0)

    def test_domaine_par_mots_du_nom(self):
        trouves = domaines_proches(
            MoteurReponses.normaliser("bail location")
        )
        self.assertEqual(trouves[0]["slug"], "bail-location-residentielle")
        self.assertEqual(trouves[0]["score"], 1.0)

    def test_mots_vides_ignores_dans_la_question(self):
        # "je" et "de" sont des mots vides : seul "travail" compte.
        trouves = domaines_proches(
            MoteurReponses.normaliser("je cherche du travail")
        )
        self.assertEqual(
            [domaine["slug"] for domaine in trouves], ["travail"]
        )

    def test_aucun_mot_partage_liste_vide(self):
        self.assertEqual(
            domaines_proches(MoteurReponses.normaliser("xyzabc")), []
        )

    def test_question_sans_jeton_utile_liste_vide(self):
        self.assertEqual(
            domaines_proches(
                MoteurReponses.normaliser("je ne sais pas")
            ),
            [],
        )
        self.assertEqual(domaines_proches(""), [])

    def test_score_proportionnel_et_tri_deterministe(self):
        # "zanzibar xyzabc" : 1 mot sur 2 dans le nom Zanzibar.
        trouves = domaines_proches(
            MoteurReponses.normaliser("zanzibar xyzabc")
        )
        self.assertEqual(len(trouves), 1)
        self.assertEqual(trouves[0]["slug"], "zanzibar")
        self.assertEqual(trouves[0]["score"], 0.5)

    def test_limite_cinq_domaines(self):
        trouves = domaines_proches(
            MoteurReponses.normaliser(
                "travail bail famille zanzibar"
            ),
            limite=2,
        )
        self.assertEqual(len(trouves), 2)
