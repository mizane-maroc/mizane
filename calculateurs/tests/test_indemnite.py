"""Tests du simulateur d'indemnite de licenciement
(criteres 4.5-1 a 4.5-12)."""
from decimal import Decimal

from django.test import TestCase

from calculateurs.services import (
    MESSAGE_NON_CDI,
    calculer_indemnite,
    detail_tranches,
    format_montant,
    salaire_horaire,
)

SALAIRE = Decimal("6000")


class IndemniteReferenceTestCase(TestCase):
    """Critere 4.5-1 : cas de reference, test de non-regression."""

    def test_cas_reference_28_699_30_dh(self):
        resultat = calculer_indemnite(SALAIRE, 8)
        self.assertTrue(resultat["applicable"])
        self.assertEqual(resultat["total_heures"], 912)
        self.assertEqual(resultat["salaire_horaire"], "31.47")
        self.assertEqual(
            resultat["formule_salaire_horaire"],
            "salaire mensuel x 12 / 2288 (soit divise par 190,67)",
        )
        self.assertEqual(resultat["montant_indemnite"], "28699.30")
        self.assertEqual(
            resultat["montant_indemnite_texte"], "28 699,30 DH"
        )
        self.assertEqual(resultat["total_indemnite"], "28699.30")
        self.assertIsNone(resultat["explication_zero"])
        self.assertEqual(
            resultat["tranches"],
            [
                {
                    "annees": "annees 1 a 5",
                    "nombre_annees": 5,
                    "heures_par_an": 96,
                    "heures": 480,
                },
                {
                    "annees": "annees 6 a 10",
                    "nombre_annees": 3,
                    "heures_par_an": 144,
                    "heures": 432,
                },
            ],
        )

    def test_salaire_horaire_exact(self):
        # 6 000 x 12 / 2288, non arrondi avant la multiplication.
        horaire = salaire_horaire(SALAIRE)
        self.assertEqual(
            (horaire * 912).quantize(Decimal("0.01")), Decimal("28699.30")
        )
        self.assertEqual(format_montant(Decimal("28699.30")), "28 699,30 DH")


class IndemniteTranchesTestCase(TestCase):
    """Criteres 4.5-2 et 4.5-3 : tranches et fraction d'annee."""

    def test_3_ans_288_heures(self):
        resultat = calculer_indemnite(SALAIRE, 3)
        self.assertEqual(resultat["total_heures"], 288)
        self.assertEqual(resultat["montant_indemnite"], "9062.94")

    def test_5_ans_et_1_mois_624_heures(self):
        # La 6e annee compte entiere a 144 heures.
        resultat = calculer_indemnite(SALAIRE, 5, 1)
        self.assertEqual(resultat["annees_comptees"], 6)
        self.assertEqual(resultat["total_heures"], 624)
        self.assertEqual(resultat["montant_indemnite"], "19636.36")

    def test_tranches_16_ans(self):
        tranches = detail_tranches(16)
        self.assertEqual(
            [t["heures"] for t in tranches], [480, 720, 960, 240]
        )
        self.assertEqual(sum(t["heures"] for t in tranches), 2400)


class IndemniteCasZeroTestCase(TestCase):
    """Criteres 4.5-4, 4.5-5 et 4.5-11 : montants nuls et non-CDI."""

    def test_4_mois_0_dh_art_52(self):
        resultat = calculer_indemnite(SALAIRE, 0, 4)
        self.assertEqual(resultat["montant_indemnite"], "0.00")
        self.assertEqual(resultat["montant_indemnite_texte"], "0,00 DH")
        self.assertIn("art. 52", resultat["explication_zero"])

    def test_6_mois_ouvre_le_droit(self):
        # Six mois : droit ouvert, une annee comptee a 96 heures.
        resultat = calculer_indemnite(SALAIRE, 0, 6)
        self.assertEqual(resultat["total_heures"], 96)
        self.assertNotEqual(resultat["montant_indemnite"], "0.00")

    def test_faute_grave_0_dh_art_61(self):
        resultat = calculer_indemnite(SALAIRE, 8, faute_grave=True)
        self.assertEqual(resultat["montant_indemnite"], "0.00")
        self.assertIn("art. 61", resultat["explication_zero"])
        self.assertIn("Code du travail, art. 61", resultat["references"])

    def test_autre_contrat_message_cdi(self):
        resultat = calculer_indemnite(SALAIRE, 8, contrat="autre")
        self.assertFalse(resultat["applicable"])
        self.assertEqual(resultat["message"], MESSAGE_NON_CDI)
        self.assertEqual(
            resultat["message"],
            "Ce bareme vaut pour le CDI. "
            "Pour un autre contrat, consulte un avocat.",
        )
        self.assertNotIn("montant_indemnite", resultat)


class IndemniteModulesTestCase(TestCase):
    """Criteres 4.5-6 a 4.5-10 : majoration, dommages, preavis."""

    def test_delegue_total_double_art_58(self):
        resultat = calculer_indemnite(SALAIRE, 8, delegue=True)
        self.assertIsNotNone(resultat["majoration"])
        self.assertEqual(resultat["majoration"]["montant"], "28699.30")
        self.assertEqual(
            resultat["majoration"]["reference"],
            "Code du travail, art. 58",
        )
        self.assertEqual(resultat["total_indemnite"], "57398.60")
        self.assertEqual(
            resultat["total_indemnite_texte"], "57 398,60 DH"
        )

    def test_abusif_8_ans_12_mois(self):
        resultat = calculer_indemnite(SALAIRE, 8, abusif=True)
        dommages = resultat["dommages_interets"]
        self.assertEqual(dommages["mois"], "12")
        self.assertEqual(dommages["montant"], "72000.00")
        self.assertEqual(dommages["montant_texte"], "72 000,00 DH")
        self.assertFalse(dommages["plafonne"])
        self.assertEqual(
            dommages["reference"], "Code du travail, art. 41"
        )

    def test_abusif_30_ans_plafonne_36_mois(self):
        resultat = calculer_indemnite(SALAIRE, 30, abusif=True)
        dommages = resultat["dommages_interets"]
        self.assertTrue(dommages["plafonne"])
        self.assertEqual(dommages["mois"], "36")
        self.assertEqual(dommages["montant"], "216000.00")
        self.assertEqual(dommages["montant_texte"], "216 000,00 DH")

    def test_cadre_6_ans_preavis_3_mois(self):
        resultat = calculer_indemnite(
            SALAIRE, 6, categorie="cadre"
        )
        preavis = resultat["preavis"]
        self.assertEqual(preavis["duree_texte"], "3 mois")
        self.assertEqual(preavis["montant"], "18000.00")
        self.assertEqual(preavis["montant_texte"], "18 000,00 DH")
        self.assertIn(
            "decret n° 2-04-469 du 29 decembre 2004",
            preavis["reference"],
        )

    def test_employe_6_mois_preavis_8_jours(self):
        resultat = calculer_indemnite(
            SALAIRE, 0, 6, categorie="employe"
        )
        preavis = resultat["preavis"]
        self.assertEqual(preavis["duree_texte"], "8 jours")
        # Salaire mensuel divise par 30, multiplie par 8.
        self.assertEqual(preavis["montant"], "1600.00")
        self.assertEqual(preavis["montant_texte"], "1 600,00 DH")

    def test_faute_grave_annule_modules(self):
        resultat = calculer_indemnite(
            SALAIRE, 8, faute_grave=True, abusif=True, categorie="cadre"
        )
        self.assertEqual(resultat["dommages_interets"]["montant"], "0.00")
        self.assertEqual(resultat["preavis"]["montant"], "0.00")


class IndemniteDetailTestCase(TestCase):
    """Critere 4.5-12 : detail affiche, references, avertissements."""

    def test_detail_complet_cas_reference(self):
        resultat = calculer_indemnite(SALAIRE, 8)
        self.assertEqual(resultat["total_heures"], 912)
        self.assertIn("190,67", resultat["formule_salaire_horaire"])
        self.assertIn("Code du travail, art. 52", resultat["references"])
        self.assertIn("Code du travail, art. 53", resultat["references"])
        self.assertIn("Code du travail, art. 55", resultat["references"])
        self.assertIn("Code du travail, art. 56", resultat["references"])
        self.assertIn("Code du travail, art. 57", resultat["references"])
        self.assertTrue(resultat["avertissements"])
        avertissements = " ".join(resultat["avertissements"])
        self.assertIn("190,67", avertissements)
        self.assertIn("perte d'emploi", avertissements)
        self.assertIn("minimum legal", avertissements)

    def test_pas_de_total_global_quand_cumul(self):
        # Cumul art. 59 non tranche : les montants restent separes,
        # aucun total global n'est affiche.
        resultat = calculer_indemnite(
            SALAIRE, 8, abusif=True, categorie="cadre"
        )
        self.assertNotIn("total_global", resultat)
        self.assertIn(
            "cumul", " ".join(resultat["avertissements"]).lower()
        )

    def test_entrees_invalides(self):
        with self.assertRaises(ValueError):
            calculer_indemnite(Decimal("0"), 8)
        with self.assertRaises(ValueError):
            calculer_indemnite(SALAIRE, 5, 12)
        with self.assertRaises(ValueError):
            calculer_indemnite(SALAIRE, -1)
        with self.assertRaises(ValueError):
            calculer_indemnite(SALAIRE, 8, contrat="cdd")
