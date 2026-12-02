"""Tests des modeles journal : JournalHorodate, Notification."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from journal.models import JournalHorodate, Notification

Utilisateur = get_user_model()


def creer_utilisateur(email="acteur@example.com"):
    utilisateur = Utilisateur(email=email)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


class JournalHorodateTests(TestCase):
    def test_creation(self):
        acteur = creer_utilisateur()
        ligne = JournalHorodate.objects.create(
            evenement=JournalHorodate.EVENEMENT_ACCEPTATION_F8,
            acteur=acteur,
            details={
                "consentement": True,
                "commission": False,
            },
        )
        self.assertEqual(ligne.evenement, "acceptation_f8")
        self.assertEqual(ligne.acteur, acteur)
        self.assertEqual(ligne.details["commission"], False)
        self.assertIsNone(ligne.dossier)
        self.assertIsNone(ligne.paiement)
        self.assertIn("acteur", JournalHorodate.DONNEES_PERSONNELLES)

    def test_modification_interdite(self):
        ligne = JournalHorodate.objects.create(
            evenement=JournalHorodate.EVENEMENT_PAIEMENT,
            details={},
        )
        ligne.details = {"modifie": True}
        with self.assertRaises(ValidationError):
            ligne.save()

    def test_suppression_interdite(self):
        ligne = JournalHorodate.objects.create(
            evenement=JournalHorodate.EVENEMENT_REFUS_F8,
            details={},
        )
        with self.assertRaises(ValidationError):
            ligne.delete()
        self.assertTrue(
            JournalHorodate.objects.filter(pk=ligne.pk).exists()
        )


class NotificationTests(TestCase):
    def test_creation_defauts(self):
        utilisateur = creer_utilisateur()
        notification = Notification.objects.create(
            utilisateur=utilisateur,
            type_notification=Notification.TYPE_DELAI,
            contenu="Delai dans 48h.",
        )
        self.assertEqual(notification.canal, "application")
        self.assertEqual(notification.statut, "envoyee")
        self.assertIn("utilisateur", Notification.DONNEES_PERSONNELLES)

    def test_marquer_lue(self):
        utilisateur = creer_utilisateur()
        notification = Notification.objects.create(
            utilisateur=utilisateur,
            type_notification=Notification.TYPE_MAJ_BO,
            canal=Notification.CANAL_SMS,
        )
        notification.marquer_lue()
        notification.refresh_from_db()
        self.assertEqual(notification.statut, "lue")
