"""Tests de la troisieme vague validee le 28 novembre 2026."""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from communs.constantes import ABONNEMENT_ACTIF, DOSSIER_ACCEPTE, PALIER_2, PALIER_3, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Specialite, Utilisateur
from corpus.models import ModeleActe
from corpus.services_modeles_bilingues import (
    creer_modeles_bilingues_a_valider,
    valider_modele_bilingue,
)
from dossiers.models import AlerteDelai, DossierF8
from dossiers.services_intake_vocal import (
    confirmer_note_vocale_intake,
    creer_dossier_f8_depuis_note_confirmee,
    creer_note_vocale_intake,
)
from dossiers.services_mahakim_manuel import saisir_suivi_mahakim_manuel
from dossiers.services_palier3 import (
    construire_analytics_marche_palier3,
    exporter_calendrier_ics_palier3,
    exporter_dossiers_csv_palier3,
)
from paiements.models import Abonnement
from paiements.services_garantie import appliquer_garantie_service, evaluer_garantie_service


class TestAjouts3(TestCase):
    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.ajouts3@example.com", password="MotDePasseTest123!", role=ROLE_CITOYEN
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen, nom_complet="Citoyen Ajouts3", ville="Casablanca"
        )
        self.specialite = Specialite.objects.create(nom="Baux")
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.ajouts3@example.com", password="MotDePasseTest123!", role=ROLE_AVOCAT
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Avocat Ajouts3",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_3,
            justificatif_barreau_verifie=True,
        )
        self.avocat.specialites.add(self.specialite)
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            specialite=self.specialite,
            titre="Dossier ajouts3",
            ville="Casablanca",
            faits_resumes="Faits dates.",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
        )

    def _abonnement_palier2(self, debut):
        return Abonnement.objects.create(
            utilisateur=self.user_avocat,
            type_abonnement="pro_palier_2_mensuel",
            statut=ABONNEMENT_ACTIF,
            montant=Decimal("999"),
            date_debut=debut,
            date_fin=debut + timedelta(days=30),
        )

    def test_trimestriel_corrige(self):
        tarifs = settings.MIZANE_TARIFS
        self.assertEqual(tarifs["pro_palier_1_trimestriel_ttc_dh"], 1379)
        self.assertEqual(tarifs["pro_palier_2_trimestriel_ttc_dh"], 2759)
        self.assertEqual(tarifs["pro_palier_3_trimestriel_ttc_dh"], 5519)
        self.assertEqual(tarifs["pro_palier_1_mensuel_ttc_dh"], 499)
        self.assertEqual(tarifs["pro_palier_3_annuel_ttc_dh"], 19999)

    def test_garantie_90j_mois_gratuit_sans_dossier(self):
        self.avocat.palier = PALIER_2
        self.avocat.save()
        DossierF8.objects.all().delete()
        abonnement = self._abonnement_palier2(date(2026, 1, 1))
        maintenant = timezone.make_aware(timezone.datetime(2026, 4, 2, 12, 0))
        evaluation = evaluer_garantie_service(abonnement, maintenant=maintenant)
        self.assertTrue(evaluation["eligible"])
        self.assertIn("Aucun volume", evaluation["mention"])
        resultat = appliquer_garantie_service(abonnement, maintenant=maintenant)
        self.assertEqual(resultat["statut"], "MOIS_GRATUIT_APPLIQUE")
        abonnement.refresh_from_db()
        self.assertTrue(abonnement.garantie_90j_mois_gratuit)
        self.assertEqual(abonnement.date_fin, date(2026, 3, 2))

    def test_garantie_90j_refusee_si_dossier_recu(self):
        self.avocat.palier = PALIER_2
        self.avocat.save()
        abonnement = self._abonnement_palier2(timezone.localdate() - timedelta(days=100))
        self.dossier.date_envoi = timezone.now() - timedelta(days=50)
        self.dossier.save()
        evaluation = evaluer_garantie_service(abonnement)
        self.assertFalse(evaluation["eligible"])
        self.assertEqual(evaluation["dossiers_recus"], 1)

    def test_palier3_analytics_anonymisees_et_exports(self):
        for index in range(2):
            DossierF8.objects.create(
                citoyen=self.citoyen,
                avocat=self.avocat,
                specialite=self.specialite,
                titre=f"Dossier {index}",
                ville="Casablanca",
                faits_resumes="Faits.",
                consentement=True,
            )
        DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            specialite=self.specialite,
            titre="Dossier isole",
            ville="Rabat",
            faits_resumes="Faits.",
            consentement=True,
        )
        resultat = construire_analytics_marche_palier3(self.avocat)
        self.assertEqual(resultat["analytics"], [{"ville": "Casablanca", "specialite": "Baux", "dossiers": 3}])
        self.assertNotIn("Citoyen Ajouts3", str(resultat))
        csv_contenu = exporter_dossiers_csv_palier3(self.avocat)
        self.assertIn("dossier,statut,ville,specialite,date_envoi", csv_contenu)
        AlerteDelai.objects.create(
            avocat=self.avocat,
            dossier=self.dossier,
            libelle="Audience",
            date_limite=timezone.now() + timedelta(days=2),
        )
        self.assertIn("BEGIN:VEVENT", exporter_calendrier_ics_palier3(self.avocat))

    def test_modeles_bilingues_validation_avocat(self):
        crees = creer_modeles_bilingues_a_valider()
        self.assertEqual(len(crees), 4)
        self.assertEqual(ModeleActe.objects.filter(statut="a_valider").count(), 4)
        reponse = self.client.get(reverse("corpus:page_redacteur"))
        self.assertNotContains(reponse, "Moudawana bilingue")
        modele = ModeleActe.objects.get(domaine_modele="moudawana")
        valider_modele_bilingue(modele, self.avocat)
        modele.refresh_from_db()
        self.assertEqual(modele.statut, "actif")
        self.assertTrue(modele.validation_avocat)
        self.assertTrue(modele.texte_modele_ar.strip())

    def test_intake_vocal_confirmation_avant_f8(self):
        note = creer_note_vocale_intake(self.citoyen, "Transcription candidate darija")
        with self.assertRaises(ValidationError):
            creer_dossier_f8_depuis_note_confirmee(note, self.citoyen, "Casablanca")
        confirmer_note_vocale_intake(note, self.citoyen, "Transcription corrigee")
        dossier = creer_dossier_f8_depuis_note_confirmee(note, self.citoyen, "Casablanca")
        self.assertEqual(dossier.faits_resumes, "Transcription corrigee")

    def test_mahakim_manuel_cree_alerte_sans_connexion(self):
        suivi = saisir_suivi_mahakim_manuel(
            self.dossier,
            self.avocat,
            "Audience reportee",
            date(2026, 3, 1),
            prochaine_date=date(2026, 3, 15),
            reference_mahakim="REF-1",
        )
        self.assertIsNotNone(suivi.alerte_delai)
        self.assertEqual(AlerteDelai.objects.count(), 1)

    def test_fallback_annuaire_officiel_non_partenaire(self):
        Avocat.objects.all().delete()
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertContains(reponse, "annuaire officiel du barreau")
        self.assertContains(reponse, "ne sont pas partenaires Mizane")
