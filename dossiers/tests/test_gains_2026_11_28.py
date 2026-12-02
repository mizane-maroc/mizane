"""Tests des gains du 28 novembre 2026 : coherence et fiche audience."""

from datetime import date, timedelta

from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone

from communs.constantes import DOSSIER_ACCEPTE, PALIER_2, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Utilisateur
from dossiers.donnees_categories_preuves import STATUT_A_VERIFIER_OU_A_COMPLETER
from dossiers.models import AlerteDelai, DossierF8, Piece
from dossiers.models_passeport_preuves import (
    FaitChronologique,
    PasseportPreuves,
    PiecePasseport,
)
from dossiers.services_coherence_prescription import (
    analyser_coherence_dossier,
    construire_fiche_preparation_audience,
)
from dossiers.services_pack_audience_f4 import construire_pack_audience_f4


class TestGainsCoherenceAudience(TestCase):
    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.gains@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Citoyen Gains",
            ville="Casablanca",
        )
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.gains@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Avocat Gains",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier gains",
            faits_resumes="Le 10/02/2026 le bailleur envoie un conge. Le 01/02/2026 le loyer est paye.",
            textes_applicables=[],
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )

    def test_alertes_coherence_sans_prescription_inventee(self):
        resultat = analyser_coherence_dossier(self.dossier)
        categories = {item["categorie"] for item in resultat["alertes"]}
        self.assertIn("contradiction_chronologique", categories)
        self.assertIn("piece_manquante", categories)
        self.assertIn("texte_applicable_a_verifier", categories)
        self.assertIn("prescription_a_verifier", categories)
        self.assertIn("Aucune prescription", resultat["mention"])

    def test_echeance_critique_depuis_alerte_saisie(self):
        AlerteDelai.objects.create(
            avocat=self.avocat,
            dossier=self.dossier,
            libelle="Delai saisi par l'avocat",
            date_limite=timezone.now() + timedelta(hours=12),
        )
        resultat = analyser_coherence_dossier(self.dossier)
        categories = {item["categorie"] for item in resultat["alertes"]}
        self.assertIn("echeance_critique", categories)
        self.assertNotIn("prescription_a_verifier", categories)

    def test_fiche_preparation_audience_structuree(self):
        piece = Piece(
            dossier=self.dossier,
            fichier=ContentFile(b"%PDF-1.4\n%%EOF", name="contrat.pdf"),
            nom_fichier="contrat.pdf",
            source=Piece.SOURCE_CHECK_LIST_F3,
            numero_bordereau=1,
        )
        piece.save()
        pack = construire_pack_audience_f4(
            dossier=self.dossier,
            utilisateur=self.user_avocat,
            inclure_bundle_pdf=False,
            journaliser=False,
        )
        fiche = pack["fiche_preparation_audience"]
        self.assertEqual(fiche["pieces_presentes"][0]["nom"], "contrat.pdf")
        self.assertIn("Aucune plaidoirie", fiche["mention"])
        self.assertTrue(fiche["questions_client"])
        self.assertIn("alertes_coherence", pack)

    def test_fiche_inclut_piece_a_verifier_dans_manquantes(self):
        piece = Piece(
            dossier=self.dossier,
            fichier=ContentFile(b"%PDF-1.4\n%%EOF", name="quittance.pdf"),
            nom_fichier="quittance.pdf",
            source=Piece.SOURCE_CHECK_LIST_F3,
            numero_bordereau=1,
        )
        piece.save()
        passeport = PasseportPreuves.objects.create(
            citoyen=self.citoyen,
            titre="Preuves gains",
            type_situation="litige_bail",
            dossier_f8=self.dossier,
        )
        fait = FaitChronologique.objects.create(
            passeport=passeport,
            date_fait=date(2026, 2, 1),
            intitule="Paiement du loyer",
        )
        PiecePasseport.objects.create(
            fait=fait,
            piece=piece,
            statut_documentaire=STATUT_A_VERIFIER_OU_A_COMPLETER,
        )
        fiche = construire_fiche_preparation_audience(self.dossier)
        self.assertIn("quittance.pdf", fiche["pieces_manquantes"])
