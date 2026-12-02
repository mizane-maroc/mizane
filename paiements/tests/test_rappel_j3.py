"""Tests du rappel J-3 especes (lot 5, critere 4.13.6) : une vraie
notification est creee 3 jours avant l'expiration d'un abonnement
paye en especes, sans doublon, et seulement pour les especes.
"""
from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from journal.models import Notification
from paiements.models import Abonnement, Paiement
from paiements.services import (
    confirmer_paiement,
    envoyer_rappels_j3_especes,
    initier_paiement,
)

Utilisateur = get_user_model()


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


class RappelJ3Tests(TestCase):
    def _abonnement_especes_actif(self, email, jours_avant_fin):
        utilisateur = creer_utilisateur(email)
        resultat = initier_paiement(
            utilisateur, "citoyen_mensuel", "especes"
        )
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        confirmer_paiement(paiement, "CASHPLUS_1")
        abonnement = paiement.abonnement
        abonnement.date_fin = date.today() + timedelta(
            days=jours_avant_fin
        )
        abonnement.save()
        return abonnement

    def test_rappel_j3_cree_notification(self):
        abonnement = self._abonnement_especes_actif(
            "c1@example.com", 3
        )
        envoyes = envoyer_rappels_j3_especes()
        self.assertEqual(envoyes, 1)
        self.assertTrue(
            Notification.objects.filter(
                utilisateur=abonnement.utilisateur,
                type_notification=Notification.TYPE_DELAI,
            ).exists()
        )
        abonnement.refresh_from_db()
        self.assertTrue(abonnement.rappel_j3_especes_envoye)

    def test_rappel_j3_sans_doublon(self):
        self._abonnement_especes_actif("c1@example.com", 3)
        self.assertEqual(envoyer_rappels_j3_especes(), 1)
        self.assertEqual(envoyer_rappels_j3_especes(), 0)
        self.assertEqual(Notification.objects.count(), 1)

    def test_rappel_j3_pas_pour_autres_moyens(self):
        utilisateur = creer_utilisateur("c2@example.com")
        resultat = initier_paiement(
            utilisateur, "citoyen_mensuel", "CMI"
        )
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        confirmer_paiement(paiement, "CMI_REF_1")
        abonnement = paiement.abonnement
        abonnement.date_fin = date.today() + timedelta(days=3)
        abonnement.save()
        self.assertEqual(envoyer_rappels_j3_especes(), 0)

    def test_rappel_j3_pas_avant_delai(self):
        self._abonnement_especes_actif("c3@example.com", 5)
        self.assertEqual(envoyer_rappels_j3_especes(), 0)

    def test_rappel_j3_pas_apres_expiration(self):
        self._abonnement_especes_actif("c4@example.com", -1)
        self.assertEqual(envoyer_rappels_j3_especes(), 0)

    def test_commande_envoi_rappels_j3(self):
        self._abonnement_especes_actif("c5@example.com", 3)
        sortie = StringIO()
        call_command("envoyer_rappels_j3", stdout=sortie)
        self.assertIn("Rappels envoyes : 1", sortie.getvalue())
