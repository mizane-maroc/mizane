"""Tests du point D2 (parcours Dossier pret a distance par theme MRE, lot D, P1)."""

from django.test import TestCase

from communs.constantes import ROLE_CITOYEN
from comptes.models import Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from mre.services_dossier_distance_d2 import (
    LIBELLE_DEPOT_MAHAKIM_D2,
    construire_parcours_dossier_distance,
)
from parcours.models import Parcours


class TestDossierDistanceMreD2(TestCase):
    """Verifie les 3 themes MRE, l'assemblage F3/coffre, le renvoi F8 et le libelle Mahakim."""

    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="mre.d2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.domaine = Domaine.objects.create(
            slug="mre-d2",
            nom="MRE D2",
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Preparer un dossier a distance",
        )
        self.parcours = Parcours.objects.create(
            utilisateur=self.user,
            question=self.question,
            etapes_cochees=[
                "Verifier la situation fonciere ou le titre de propriete",
            ],
            pieces_cochees=["Piece d'identite (CIN ou passeport)"],
        )

    def test_trois_themes_et_libelle_mahakim_exact(self):
        for theme in ("immobilier", "famille_divorce", "procuration"):
            res = construire_parcours_dossier_distance(
                theme=theme,
                parcours=self.parcours if theme == "immobilier" else None,
                coffre=None,
            )
            self.assertEqual(res["theme"], theme)
            self.assertEqual(res["libelle_mahakim"], LIBELLE_DEPOT_MAHAKIM_D2)
            self.assertFalse(res["renvoi_f8"]["depot_mahakim_par_mizane"])
            self.assertEqual(res["renvoi_f8"]["commission_dh"], 0)
            self.assertGreater(len(res["checklist_f3"]["etapes"]), 0)

    def test_assemblage_etapes_f3_et_pieces_cochees(self):
        res = construire_parcours_dossier_distance(
            theme="immobilier",
            parcours=self.parcours,
        )
        self.assertEqual(res["checklist_f3"]["etapes_validees"], 1)
        self.assertIn(
            "Piece d'identite (CIN ou passeport)",
            res["coffre"]["pieces_assemblees"],
        )
