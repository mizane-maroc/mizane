"""Tests de l'automatisation du pilote avocat 1 mois (lot 4,
section 4.11 critere 4 du cahier des charges).

Couvre les gardes d'activation, la promotion palier 1 vers
palier 2 (et la preservation du palier 3, correctif 5), les
rappels J23/J27/J29 reellement livres (correctif 4) et
l'expiration au jour 30 sans debit, avec restauration du
palier d'avant le pilote.
"""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from comptes.models import Avocat, ConventionPilote
from comptes.services_pilote import (
    activer_pilote_avocat,
    statut_pilote,
    traiter_cycle_pilotes,
)
from journal.models import JournalHorodate, Notification

Utilisateur = get_user_model()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_avocat(email, palier=1):
    utilisateur = creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Me Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )


def creer_convention(avocat, signee=True, justificatif=True):
    avocat.convention_pilote_signee = signee
    avocat.justificatif_barreau_verifie = justificatif
    avocat.save()
    return ConventionPilote.objects.create(
        avocat=avocat, date_signature=date(2026, 11, 18)
    )


def creer_admin(email="admin@example.com"):
    return creer_utilisateur(email, "admin")


class ActivationTests(TestCase):
    def test_activation_palier_1_vers_palier_2(self):
        avocat = creer_avocat("a1@example.com", palier=1)
        creer_convention(avocat)
        admin = creer_admin()
        resultat = activer_pilote_avocat(avocat, admin)
        self.assertEqual(resultat["statut"], "ACTIF")
        self.assertEqual(resultat["palier"], 2)
        self.assertEqual(resultat["frais_entree"], 0)
        avocat.refresh_from_db()
        self.assertEqual(avocat.palier, 2)
        self.assertTrue(avocat.est_pilote)
        convention = avocat.convention_pilote
        self.assertIsNotNone(convention.date_activation)
        ecart = convention.date_fin - convention.date_activation
        self.assertEqual(ecart, timedelta(days=30))
        self.assertEqual(statut_pilote(avocat), "actif")
        journal = JournalHorodate.objects.filter(
            evenement="activation_pilote"
        ).first()
        self.assertIsNotNone(journal)
        self.assertEqual(journal.details["frais_entree"], 0)
        self.assertEqual(journal.details["palier_avant"], 1)

    def test_activation_palier_3_garde_son_palier(self):
        """Correctif 5 : un palier 3 active en pilote reste
        palier 3, il n'est pas retrograde palier 2."""
        avocat = creer_avocat("a3@example.com", palier=3)
        creer_convention(avocat)
        admin = creer_admin()
        resultat = activer_pilote_avocat(avocat, admin)
        self.assertEqual(resultat["statut"], "ACTIF")
        self.assertEqual(resultat["palier"], 3)
        avocat.refresh_from_db()
        self.assertEqual(avocat.palier, 3)
        self.assertTrue(avocat.est_pilote)

    def test_activation_sans_convention_refusee(self):
        avocat = creer_avocat("a1@example.com", palier=1)
        admin = creer_admin()
        resultat = activer_pilote_avocat(avocat, admin)
        self.assertEqual(resultat["statut"], "REFUSE")

    def test_activation_convention_non_signee_refusee(self):
        avocat = creer_avocat("a1@example.com", palier=1)
        creer_convention(avocat, signee=False)
        admin = creer_admin()
        resultat = activer_pilote_avocat(avocat, admin)
        self.assertEqual(resultat["statut"], "REFUSE")

    def test_activation_justificatif_non_verifie_refusee(self):
        avocat = creer_avocat("a1@example.com", palier=1)
        creer_convention(avocat, justificatif=False)
        admin = creer_admin()
        resultat = activer_pilote_avocat(avocat, admin)
        self.assertEqual(resultat["statut"], "REFUSE")

    def test_deuxieme_pilote_refuse(self):
        avocat = creer_avocat("a1@example.com", palier=1)
        creer_convention(avocat)
        admin = creer_admin()
        activer_pilote_avocat(avocat, admin)
        resultat = activer_pilote_avocat(avocat, admin)
        self.assertEqual(resultat["statut"], "REFUSE")


class CyclePilotesTests(TestCase):
    def _activer_il_y_a(self, jours, palier=1):
        avocat = creer_avocat("a1@example.com", palier=palier)
        convention = creer_convention(avocat)
        admin = creer_admin()
        activer_pilote_avocat(avocat, admin)
        passe = timezone.now() - timedelta(days=jours)
        ConventionPilote.objects.filter(pk=convention.pk).update(
            date_activation=passe,
            date_fin=passe + timedelta(days=30),
        )
        avocat.refresh_from_db()
        return avocat

    def test_rappels_j23_j27_j29_livres_comme_notifications(self):
        """Correctif 4 : a 29 jours, les 3 rappels creent 3
        vraies notifications, et les jours sont marques
        envoyes apres livraison."""
        avocat = self._activer_il_y_a(jours=29)
        bilan = traiter_cycle_pilotes()
        self.assertEqual(bilan["j23"], 1)
        self.assertEqual(bilan["j27"], 1)
        self.assertEqual(bilan["j29"], 1)
        notifications = Notification.objects.filter(
            utilisateur=avocat.utilisateur,
            type_notification=Notification.TYPE_DELAI,
        )
        self.assertEqual(notifications.count(), 3)
        avocat.refresh_from_db()
        self.assertEqual(
            sorted(avocat.convention_pilote.rappels_envoyes),
            ["j23", "j27", "j29"],
        )

    def test_rappels_sans_doublon_au_deuxieme_passage(self):
        avocat = self._activer_il_y_a(jours=29)
        traiter_cycle_pilotes()
        bilan = traiter_cycle_pilotes()
        self.assertEqual(bilan["j23"], 0)
        self.assertEqual(bilan["j27"], 0)
        self.assertEqual(bilan["j29"], 0)
        self.assertEqual(
            Notification.objects.filter(
                utilisateur=avocat.utilisateur
            ).count(),
            3,
        )

    def test_rappel_j23_seul_a_23_jours(self):
        avocat = self._activer_il_y_a(jours=23)
        bilan = traiter_cycle_pilotes()
        self.assertEqual(bilan["j23"], 1)
        self.assertEqual(bilan["j27"], 0)
        self.assertEqual(bilan["j29"], 0)
        self.assertEqual(
            Notification.objects.filter(
                utilisateur=avocat.utilisateur
            ).count(),
            1,
        )

    def test_expiration_jour_30_sans_debit_et_retour_palier_1(self):
        avocat = self._activer_il_y_a(jours=31)
        bilan = traiter_cycle_pilotes()
        self.assertEqual(bilan["expires"], 1)
        avocat.refresh_from_db()
        self.assertFalse(avocat.est_pilote)
        self.assertEqual(avocat.palier, 1)
        self.assertEqual(statut_pilote(avocat), "expire")
        journal = JournalHorodate.objects.filter(
            evenement="expiration_pilote"
        ).first()
        self.assertIsNotNone(journal)
        self.assertEqual(journal.details["debit_effectue"], 0)
        self.assertTrue(journal.details["donnees_conservees"])
        self.assertTrue(
            ConventionPilote.objects.filter(
                avocat=avocat
            ).exists()
        )

    def test_expiration_palier_3_restaure_palier_3(self):
        """Correctif 5 (suite) : a l'expiration, un avocat qui
        etait palier 3 avant le pilote retrouve son palier 3,
        il n'est pas retrograde palier 1."""
        avocat = self._activer_il_y_a(jours=31, palier=3)
        self.assertEqual(avocat.palier, 3)
        traiter_cycle_pilotes()
        avocat.refresh_from_db()
        self.assertFalse(avocat.est_pilote)
        self.assertEqual(avocat.palier, 3)
