"""Tests du point I5 (action Pack Audience F4 depuis la page du dossier, lot I)."""

from unittest.mock import patch

from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse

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
from journal.models import JournalHorodate
from parcours.models import VerificationF10


class TestPagePackAudienceDossierI5(TestCase):
    """Verifie l'affichage du pack, le telechargement du bundle sur dossier accepte et le controle F4."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.i5@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Salma Bennani",
            ville="Casablanca",
        )

        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.i5@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Youssef El Mansouri",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )

        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier I5 Audience",
            ville="Casablanca",
            faits_resumes="Faits dossier I5",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )
        piece = Piece(
            dossier=self.dossier,
            fichier=ContentFile(b"%PDF-1.4\n%%EOF", name="piece_i5.pdf"),
            nom_fichier="piece_i5.pdf",
            source=Piece.SOURCE_CHECK_LIST_F3,
            numero_bordereau=1,
        )
        piece.save()

        self.domaine = Domaine.objects.create(slug="civil-i5", nom="Civil I5")
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question F10 I5",
        )
        VerificationF10.objects.create(
            utilisateur=self.user_citoyen,
            question=self.question,
            reponses={},
        )
        self.url = reverse("dossiers:page_dossier_pack_audience_f4", args=[self.dossier.id])

    def test_get_et_telechargement_bundle_dossier_accepte(self):
        self.client.force_login(self.user_avocat)
        with patch.object(
            VerificationF10,
            "points_a_controler",
            return_value=[{"cle": "e0", "libelle": "Verifier piece initiale"}],
        ):
            rep_get = self.client.get(self.url)
            self.assertEqual(rep_get.status_code, 200)
            self.assertContains(rep_get, "piece_i5.pdf")
            self.assertContains(rep_get, "Verifier piece initiale")

            rep_post = self.client.post(
                self.url,
                {"action": "telecharger_bundle"},
            )
            self.assertEqual(rep_post.status_code, 200)
            self.assertEqual(rep_post["Content-Type"], "application/pdf")
            self.assertTrue(
                JournalHorodate.objects.filter(
                    evenement=JournalHorodate.EVENEMENT_GENERATION_BUNDLE,
                    dossier=self.dossier,
                ).exists()
            )

    def test_refus_telechargement_si_dossier_non_accepte(self):
        self.dossier.statut = DOSSIER_NOUVEAU
        self.dossier.save(update_fields=["statut", "modifie_le"])
        self.client.force_login(self.user_avocat)

        rep = self.client.post(
            self.url,
            {"action": "telecharger_bundle"},
        )
        self.assertEqual(rep.status_code, 403)
