"""Tests du service E4 (matrice hors ligne, journal informatif, sync serveur)."""
from datetime import date
from unittest.mock import patch

from django.test import SimpleTestCase

from communs.services_e4 import (
    creer_entree_journal_local_e4,
    matrice_disponibilite_e4,
    synchroniser_journal_local_e4,
)


class HorsLigneE4Tests(SimpleTestCase):
    def test_matrice_interdit_calcul_delai_hors_ligne(self):
        matrice = {
            ligne["fonctionnalite"]: ligne
            for ligne in matrice_disponibilite_e4()
        }
        self.assertFalse(matrice["calcul_delai_legal"]["hors_ligne"])
        self.assertTrue(matrice["calcul_delai_legal"]["connexion_requise"])
        self.assertTrue(matrice["journal_local_informatif"]["hors_ligne"])

    def test_journal_local_ne_cree_jamais_de_delai(self):
        entree = creer_entree_journal_local_e4(
            action="cochage_etape_local",
            reference_objet="question:1:e0",
        )
        self.assertTrue(entree["informatif_seulement"])
        self.assertFalse(entree["source_date_legale"])
        self.assertIsNone(entree["delai_calcule"])

    @patch("communs.services_e4.calculer_delai")
    def test_synchronisation_ignore_dates_locales_et_appelle_calculer_delai(
        self, mock_calculer_delai
    ):
        mock_calculer_delai.return_value = {
            "delai_id": "delai_test",
            "date_limite": "2026-12-01",
        }
        entrees = [
            {
                "action": "cochage_etape_local",
                "reference_objet": "q1:e0",
                "date_limite": "2099-01-01",
            },
            {
                "action": "demande_calcul_delai",
                "reference_objet": "q1",
                "delai_id": "delai_test",
                "date_depart": "2026-11-15",
                "date_limite": "2099-01-01",
            },
        ]

        sync = synchroniser_journal_local_e4(
            entrees, aujourd_hui=date(2026, 11, 19)
        )
        self.assertTrue(sync["entrees"][0]["date_locale_ignoree"])
        self.assertIsNone(sync["entrees"][0]["delai"])

        self.assertTrue(sync["entrees"][1]["date_locale_ignoree"])
        self.assertEqual(
            sync["entrees"][1]["delai"]["date_limite"], "2026-12-01"
        )
        mock_calculer_delai.assert_called_once_with(
            date_depart=date(2026, 11, 15),
            delai_id="delai_test",
            aujourd_hui=date(2026, 11, 19),
        )
