"""Tests du point F4 (Pack Audience et Mahakim en 1 clic, lot F, P2)."""

from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.test import TestCase

from communs.constantes import (
    DOSSIER_ACCEPTE,
    DOSSIER_NOUVEAU,
    PALIER_2,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import DossierF8, Piece
from dossiers.services_pack_audience_f4 import (
    MENTION_PACK_AUDIENCE_F4,
    construire_pack_audience_f4,
)
from journal.models import JournalHorodate
from parcours.models import VerificationF10


class TestPackAudienceF4(TestCase):
    """Verifie l'assemblage bordereau F3, points F10, bundle PDF et garde-fous d'acces."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.f4@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Yasmine Chraibi",
            ville="Casablanca",
        )
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.f4@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Tariq Benali",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier Audience F4",
            ville="Casablanca",
            faits_resumes="Faits pour audience",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )
        self.piece_f3 = Piece(
            dossier=self.dossier,
            fichier=ContentFile(b"%PDF-1.4\n%%EOF", name="piece_f3.pdf"),
            nom_fichier="piece_f3.pdf",
            source=Piece.SOURCE_CHECK_LIST_F3,
            numero_bordereau=1,
        )
        self.piece_f3.save()

        self.domaine = Domaine.objects.create(slug="famille-f4", nom="Famille F4")
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question controle F10",
        )
        self.verif_f10 = VerificationF10.objects.create(
            utilisateur=self.user_citoyen,
            question=self.question,
            reponses={},
        )

    def test_pack_audience_complet_avec_bundle_et_journalisation(self):
        with patch.object(
            VerificationF10,
            "points_a_controler",
            return_value=[{"cle": "e0", "libelle": "Verifier acte initial"}],
        ):
            res = construire_pack_audience_f4(
                dossier=self.dossier,
                utilisateur=self.user_avocat,
                verifications_f10=[self.verif_f10],
            )

        self.assertEqual(res["mention"], MENTION_PACK_AUDIENCE_F4)
        self.assertFalse(res["depot_automatique_mahakim"])
        self.assertEqual(res["checklist_f3"]["total_pieces_checklist_f3"], 1)
        self.assertEqual(len(res["points_a_controler_f10"]), 1)
        self.assertTrue(res["bundle_pdf"]["genere"])
        self.assertIsNotNone(res["bundle_pdf"]["octets"])
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_GENERATION_BUNDLE,
                dossier=self.dossier,
            ).exists()
        )

    def test_refus_generation_bundle_si_dossier_non_accepte(self):
        self.dossier.statut = DOSSIER_NOUVEAU
        self.dossier.save(update_fields=["statut", "modifie_le"])

        with self.assertRaises(PermissionDenied):
            construire_pack_audience_f4(
                dossier=self.dossier,
                utilisateur=self.user_avocat,
                inclure_bundle_pdf=True,
            )
