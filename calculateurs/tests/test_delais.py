"""Tests du calculateur de delais (criteres 4.4-1 a 4.4-10).

Date de reference de la spec : depart 2026-11-17 pour les 4 cas.
"""
from datetime import date

from django.test import TestCase

from calculateurs.services import (
    DELAIS,
    NOTE_FETES_RELIGIEUSES,
    calculer_delai,
)

DEPART = date(2026, 11, 17)
AUJOURD_HUI = date(2026, 11, 18)


class DelaisReferenceTestCase(TestCase):
    """Criteres 4.4-1 a 4.4-4 : les 4 cas de reference exacts."""

    def test_mise_en_demeure_30_jours(self):
        resultat = calculer_delai(
            DEPART, "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite"], "2026-12-17")
        self.assertEqual(
            resultat["date_limite_texte"], "jeudi 17 decembre 2026"
        )
        self.assertEqual(resultat["reference"], "Code penal, art. 481")
        self.assertFalse(resultat["reporte"])
        self.assertFalse(resultat["depasse"])

    def test_recours_ag_2_mois(self):
        resultat = calculer_delai(
            DEPART, "recours_ag_copropriete", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite"], "2027-01-17")
        self.assertEqual(
            resultat["reference"], "loi 18-00, art. 59 bis 11"
        )

    def test_action_transporteur_1_an(self):
        resultat = calculer_delai(
            DEPART, "action_transporteur", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite"], "2027-11-17")
        self.assertEqual(
            resultat["reference"], "DOC, art. 389, point 4"
        )

    def test_prescription_reparation_5_ans(self):
        resultat = calculer_delai(
            DEPART, "prescription_reparation", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite"], "2031-11-17")
        self.assertEqual(resultat["reference"], "DOC, art. 106")


class DelaisReportsTestCase(TestCase):
    """Criteres 4.4-5 et 4.4-6 : reports au jour ouvrable suivant."""

    def test_samedi_reporte_au_lundi(self):
        # Depart 2026-11-19 plus 30 jours : samedi 19 decembre 2026.
        resultat = calculer_delai(
            date(2026, 11, 19), "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite_initiale"], "2026-12-19")
        self.assertEqual(resultat["date_limite"], "2026-12-21")
        self.assertEqual(
            resultat["date_limite_texte"], "lundi 21 decembre 2026"
        )
        self.assertTrue(resultat["reporte"])
        self.assertIn("19 decembre 2026", resultat["mention_report"])
        self.assertIn("21 decembre 2026", resultat["mention_report"])

    def test_1er_janvier_reporte_au_2_janvier(self):
        # Depart 2030-12-02 plus 30 jours : 1er janvier 2031 (mercredi,
        # jour ferie fixe), reporte au jeudi 2 janvier 2031.
        resultat = calculer_delai(
            date(2030, 12, 2), "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite_initiale"], "2031-01-01")
        self.assertEqual(resultat["date_limite"], "2031-01-02")
        self.assertTrue(resultat["reporte"])
        self.assertIn("1er janvier 2031", resultat["mention_report"])

    def test_1er_janvier_2027_reporte_au_lundi(self):
        # 1er janvier 2027 (vendredi, ferie) puis 2 janvier (samedi) :
        # reporte au lundi 4 janvier 2027.
        resultat = calculer_delai(
            date(2026, 12, 2), "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite_initiale"], "2027-01-01")
        self.assertEqual(resultat["date_limite"], "2027-01-04")

    def test_samedi_avant_lundi_ferie(self):
        # Depart 2026-12-10 plus 30 jours : samedi 9 janvier 2027,
        # lundi 11 janvier ferie : reporte au mardi 12 janvier 2027.
        resultat = calculer_delai(
            date(2026, 12, 10), "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite"], "2027-01-12")

    def test_jours_feries_consecutifs_20_et_21_aout(self):
        # Depart 2026-07-21 plus 30 jours : jeudi 20 aout 2026 (ferie),
        # 21 aout ferie, 22 aout samedi : reporte au lundi 24 aout 2026.
        resultat = calculer_delai(
            date(2026, 7, 21), "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite_initiale"], "2026-08-20")
        self.assertEqual(resultat["date_limite"], "2026-08-24")

    def test_dimanche_non_decale_cas_reference(self):
        # Le 17 janvier 2027 tombe un dimanche et le critere 4.4-2
        # exige cette date : le dimanche n'est pas decale.
        resultat = calculer_delai(
            DEPART, "recours_ag_copropriete", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(resultat["date_limite"], "2027-01-17")
        self.assertFalse(resultat["reporte"])


class DelaisCasLimitesTestCase(TestCase):
    """Criteres 4.4-7, 4.4-8, 4.4-9 et 4.4-10."""

    def test_note_fetes_religieuses_affichee(self):
        resultat = calculer_delai(
            DEPART, "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertEqual(
            resultat["note_fetes_religieuses"], NOTE_FETES_RELIGIEUSES
        )
        self.assertIn(
            "dates a confirmer chaque année",
            resultat["note_fetes_religieuses"],
        )

    def test_delai_depasse(self):
        resultat = calculer_delai(
            date(2020, 1, 1), "mise_en_demeure", aujourd_hui=AUJOURD_HUI
        )
        self.assertTrue(resultat["depasse"])
        self.assertEqual(resultat["date_limite"], "2020-01-31")
        self.assertEqual(
            resultat["mention_depassee"], "Delai depasse le 31 janvier 2020"
        )

    def test_date_depart_vide(self):
        self.assertIsNone(calculer_delai(None, "mise_en_demeure"))

    def test_liste_fermee_exactement_4_delais(self):
        self.assertEqual(len(DELAIS), 4)
        self.assertEqual(
            [d["id"] for d in DELAIS],
            [
                "mise_en_demeure",
                "recours_ag_copropriete",
                "action_transporteur",
                "prescription_reparation",
            ],
        )

    def test_delai_inconnu_leve_une_erreur(self):
        with self.assertRaises(ValueError):
            calculer_delai(DEPART, "delai_invente")

    def test_29_fevrier_plus_1_an_donne_28_fevrier(self):
        # Regle produit (dernier jour de fevrier), a confirmer par
        # l'avocat.
        resultat = calculer_delai(
            date(2028, 2, 29), "action_transporteur",
            aujourd_hui=AUJOURD_HUI,
        )
        self.assertEqual(resultat["date_limite"], "2029-02-28")

    def test_mois_calendaire_limite_au_dernier_jour(self):
        # Depart 31 decembre 2026 plus 2 mois : fevrier 2027 n'a que
        # 28 jours.
        resultat = calculer_delai(
            date(2026, 12, 31), "recours_ag_copropriete",
            aujourd_hui=AUJOURD_HUI,
        )
        self.assertEqual(resultat["date_limite"], "2027-02-28")
