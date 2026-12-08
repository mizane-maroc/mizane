"""Tests des clauses abusives : les 5 clauses du test avocat live
du 8 decembre 2026 doivent toutes etre detectees, plus les autres
angles morts evidents du meme type. Le Traducteur et le Controleur
partagent le meme service d'analyse."""
from django.test import TestCase

from communaute.services_traducteur import analyser_clauses_avant_signature

TEXTE_TEST_LIVE = (
    "En cas de retard de paiement, une penalite de 100 000 DH sera "
    "appliquee. Le fournisseur se reserve le droit de modifier "
    "unilateralement le prix. Le client renonce a tout recours "
    "devant les tribunaux. Le fournisseur est exonere de toute "
    "responsabilite, meme en cas de faute grave. Le contrat peut "
    "etre resilie sans preavis."
)


def _cles(resultat):
    return {alerte["clause_detectee"] for alerte in resultat["clauses_detectees"]}


class ClausesAbusivesTests(TestCase):
    def test_les_cinq_clauses_du_test_live_sont_detectees(self):
        resultat = analyser_clauses_avant_signature(TEXTE_TEST_LIVE)
        cles = _cles(resultat)
        self.assertIn("penalite", cles)
        self.assertIn("sans preavis", cles)
        self.assertIn("modifier unilateralement", cles)
        self.assertIn("renonce a tout recours", cles)
        self.assertIn("exonere de toute responsabilite", cles)
        self.assertIn("meme en cas de faute grave", cles)
        self.assertEqual(resultat["feu"], "ROUGE")
        self.assertIn(
            "Demande à un avocat avant de signer.",
            resultat["mention_obligatoire"],
        )

    def test_variantes_de_renonciation(self):
        for formule in (
            "renonciation a toute action en justice",
            "renonciation a tout droit de reclamation",
            "aucun recours possible contre le vendeur",
        ):
            resultat = analyser_clauses_avant_signature(formule)
            self.assertTrue(
                resultat["clauses_detectees"],
                f"aucune alerte pour : {formule}",
            )
            self.assertEqual(resultat["feu"], "ROUGE")

    def test_variantes_d_exoneration(self):
        for formule in (
            "le prestataire est degage de toute responsabilite",
            "le prestataire est decharge de toute responsabilite",
            "la societe est exoneree de toute responsabilite",
            "la responsabilite est limitee au montant paye",
        ):
            resultat = analyser_clauses_avant_signature(formule)
            self.assertTrue(
                resultat["clauses_detectees"],
                f"aucune alerte pour : {formule}",
            )

    def test_autres_angles_morts(self):
        for formule in (
            "le contrat est reconduit par tacite reconduction",
            "le vendeur peut prononcer la resiliation unilaterale",
            "l'acompte verse est non remboursable",
            "le client n'a aucun droit de retractation",
            "les tribunaux de Casablanca ont competence exclusive",
        ):
            resultat = analyser_clauses_avant_signature(formule)
            self.assertTrue(
                resultat["clauses_detectees"],
                f"aucune alerte pour : {formule}",
            )

    def test_texte_anodin_sans_clause_connue(self):
        resultat = analyser_clauses_avant_signature(
            "Le contrat est conclu pour une duree de douze mois. "
            "Les parties se rencontreront chaque trimestre pour "
            "faire le point."
        )
        self.assertEqual(resultat["clauses_detectees"], [])
        self.assertEqual(resultat["feu"], "ORANGE")
