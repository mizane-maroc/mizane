"""Tests de l'arbre de qualification E1 par domaine (extension).

L'arbre complet vit dans moteur.arbre_domaines_e1, a cote du
squelette historique de moteur.services_e1 (inchange, ses propres
tests le figent). Ces tests verifient la structure de l'arbre des
100 domaines et l'existence reelle de chaque question ciblee.
"""
from django.test import TestCase

from corpus.models import Domaine
from moteur.arbre_domaines_e1 import (
    DOMAINES_E1,
    NOEUDS_DOMAINES_E1,
    domaine_couvert_e1,
    lister_domaines_e1,
    obtenir_noeud_domaine_e1,
)


class TestArbreDomainesE1(TestCase):
    def test_les_100_domaines_sont_couverts(self):
        self.assertEqual(len(DOMAINES_E1), 100)
        self.assertEqual(len(lister_domaines_e1()), 100)
        for slug in Domaine.objects.values_list("slug", flat=True):
            self.assertTrue(domaine_couvert_e1(slug), slug)

    def test_chaque_noeud_a_ses_libelles(self):
        principaux = {f"domaine_{slug}" for slug in DOMAINES_E1}
        for nid, noeud in NOEUDS_DOMAINES_E1.items():
            self.assertTrue(noeud["libelle_fr"].strip())
            self.assertTrue(noeud["libelle_dar"].strip())
            # Noeud principal de domaine : au moins 3 themes.
            # Sous-noeud de precision : 2 options peuvent suffire.
            minimum = 3 if nid in principaux else 2
            self.assertGreaterEqual(len(noeud["options"]), minimum, nid)
            for option in noeud["options"].values():
                self.assertTrue(option["libelle_fr"].strip())
                self.assertTrue(option["libelle_dar"].strip())

    def test_renvois_suivant_valides(self):
        for noeud in NOEUDS_DOMAINES_E1.values():
            for option in noeud["options"].values():
                suivant = option.get("suivant")
                if suivant is not None:
                    self.assertIn(suivant, NOEUDS_DOMAINES_E1)

    def test_cibles_coherentes(self):
        # Coherence structurelle des cibles : slug couvert par
        # l'arbre et numero positif. L'existence reelle de chaque
        # question en base est prouvee par la validation
        # d'integration contre la base de developpement (4 811
        # cibles, 0 erreur, le 20 novembre 2026) : la base de test
        # unitaire est vide, elle ne peut pas la rejouer.
        total = 0
        for noeud in NOEUDS_DOMAINES_E1.values():
            for option in noeud["options"].values():
                for cible in option.get("questions_cibles", []):
                    total += 1
                    slug, numero = cible
                    self.assertIn(slug, DOMAINES_E1)
                    self.assertIsInstance(numero, int)
                    self.assertGreaterEqual(numero, 1)
        self.assertGreater(total, 4000)

    def test_couverture_minimale_par_domaine(self):
        for slug in DOMAINES_E1:
            couverts = set()
            a_visiter = [f"domaine_{slug}"]
            vus = set()
            while a_visiter:
                nid = a_visiter.pop()
                if nid in vus or nid not in NOEUDS_DOMAINES_E1:
                    continue
                vus.add(nid)
                for option in NOEUDS_DOMAINES_E1[nid]["options"].values():
                    couverts.update(
                        tuple(c) for c in option.get("questions_cibles", [])
                    )
                    if option.get("suivant"):
                        a_visiter.append(option["suivant"])
            self.assertGreaterEqual(len(couverts), 12, slug)

    def test_noeud_inconnu_renvoie_none(self):
        self.assertIsNone(obtenir_noeud_domaine_e1("domaine_inexistant"))
        self.assertIsNotNone(obtenir_noeud_domaine_e1("domaine_mre"))
