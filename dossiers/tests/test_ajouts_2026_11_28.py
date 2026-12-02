"""Tests des ajouts valides le 28 novembre 2026."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from communs.constantes import DOSSIER_ACCEPTE, PALIER_2, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Utilisateur
from dossiers.models import AlerteDelai, DateCandidateDelai, DocumentHonoraires, DossierF8
from dossiers.services_dates_candidates import (
    confirmer_date_candidate,
    extraire_dates_candidates,
    rejeter_date_candidate,
)
from dossiers.services_honoraires import (
    marquer_document_signe,
    preparer_document_honoraires,
)
from dossiers.services_preparation_f8 import construire_indicateur_preparation_f8


class TestAjouts20261128(TestCase):
    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.ajouts@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Citoyen Ajouts",
            ville="Casablanca",
        )
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.ajouts@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Avocat Ajouts",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
            justificatif_barreau_verifie=True,
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier ajouts",
            faits_resumes="Le 10/02/2026 le bailleur envoie un conge.",
            textes_applicables=["Loi 67-12 article 44"],
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )

    def test_indicateur_sans_budget_ni_score_par_defaut(self):
        indicateur = construire_indicateur_preparation_f8(self.dossier)
        self.assertIsNone(indicateur["budget"])
        self.assertIsNone(indicateur["provision"])
        self.assertIsNone(indicateur["score_solvabilite"])
        self.assertIn("2026-02-10", indicateur["dates_cles"])

    def test_indicateur_budget_declare_et_provision_explicite(self):
        self.dossier.budget_declare_mad = Decimal("5000")
        self.dossier.accord_provision_explicite = True
        self.dossier.date_accord_provision = timezone.now()
        self.dossier.save()
        indicateur = construire_indicateur_preparation_f8(self.dossier)
        self.assertEqual(indicateur["budget"]["montant_mad"], "5000.00")
        self.assertTrue(indicateur["provision"]["accord_explicite"])
        self.assertFalse(indicateur["provision"]["mizane_detient_argent"])

    def test_document_honoraires_relecture_avant_signature(self):
        document = preparer_document_honoraires(
            self.dossier,
            self.avocat,
            DocumentHonoraires.TYPE_CONVENTION,
            montant_honoraires_mad="8000",
            montant_provision_mad="2000",
        )
        self.assertEqual(document.statut, DocumentHonoraires.STATUT_A_RELIR)
        self.assertFalse(document.mizane_detient_argent)
        with self.assertRaises(ValidationError):
            marquer_document_signe(document, self.avocat, relecture_confirmee=False)
        marquer_document_signe(document, self.avocat, relecture_confirmee=True)
        document.refresh_from_db()
        self.assertEqual(document.statut, DocumentHonoraires.STATUT_SIGNE_AVOCAT)
        self.assertIsNotNone(document.date_signature)

    def test_recu_provision_exige_montant_recu(self):
        with self.assertRaises(ValidationError):
            preparer_document_honoraires(
                self.dossier,
                self.avocat,
                DocumentHonoraires.TYPE_RECU_PROVISION,
            )

    def test_date_candidate_sans_alerte_avant_confirmation(self):
        candidates = extraire_dates_candidates(
            self.dossier,
            self.avocat,
            "Convocation recue le 15/03/2026 par le client.",
        )
        self.assertEqual(len(candidates), 1)
        self.assertEqual(AlerteDelai.objects.count(), 0)
        alerte = confirmer_date_candidate(candidates[0], self.avocat)
        self.assertEqual(AlerteDelai.objects.count(), 1)
        candidates[0].refresh_from_db()
        self.assertEqual(candidates[0].statut, DateCandidateDelai.STATUT_CONFIRMEE)
        self.assertEqual(candidates[0].alerte_delai_id, alerte.id)

    def test_date_candidate_rejetee_sans_alerte(self):
        candidates = extraire_dates_candidates(
            self.dossier,
            self.avocat,
            "Date illisible puis 20/03/2026.",
        )
        rejeter_date_candidate(candidates[0], self.avocat)
        self.assertEqual(AlerteDelai.objects.count(), 0)

    def test_checklist_mre_consulat_procuration_sans_wakala_automatique(self):
        reponse = self.client.get(reverse("parcours:page_checklist_mre"))
        self.assertContains(reponse, "Consulat et procuration")
        self.assertContains(reponse, "Aucune wakala prête à signer")

    def test_filtre_mre_factuel_sans_classement(self):
        autre_user = Utilisateur.objects.create_user(
            email="avocat.mre@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=autre_user,
            nom_complet="Avocat MRE",
            ville="Rabat",
            barreau="Rabat",
            palier=1,
            justificatif_barreau_verifie=True,
            habitue_dossiers_mre=True,
        )
        reponse = self.client.get("/avocats/", {"mre": "1"})
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()["avocats"]
        self.assertEqual([item["nom_complet"] for item in donnees], ["Avocat MRE"])
        self.assertTrue(donnees[0]["habitue_dossiers_mre"])
        self.assertNotIn("score", donnees[0])
        self.assertNotIn("rang", donnees[0])
