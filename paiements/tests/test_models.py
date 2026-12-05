"""Tests des modeles paiements : Abonnement, Paiement."""
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from paiements.models import Abonnement, Paiement

Utilisateur = get_user_model()


def creer_utilisateur(email="payeur@example.com"):
    utilisateur = Utilisateur(email=email)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


class AbonnementTests(TestCase):
    def test_creation_defauts(self):
        utilisateur = creer_utilisateur()
        abonnement = Abonnement.objects.create(
            utilisateur=utilisateur,
            type_abonnement=Abonnement.TYPE_CITOYEN_MENSUEL,
            montant=Decimal("149"),
        )
        self.assertEqual(abonnement.statut, "actif")
        self.assertTrue(abonnement.est_actif)
        self.assertEqual(abonnement.date_debut, date.today())
        self.assertIn("montant", Abonnement.DONNEES_PERSONNELLES)

    def test_montant_reference_vient_de_settings(self):
        tarifs = settings.MIZANE_TARIFS
        attendu = {
            Abonnement.TYPE_CITOYEN_MENSUEL: tarifs[
                "citoyen_mensuel_ttc_dh"
            ],
            Abonnement.TYPE_CITOYEN_ANNUEL: tarifs[
                "citoyen_annuel_ttc_dh"
            ],
            Abonnement.TYPE_PRO_PALIER_1_MENSUEL: tarifs[
                "pro_palier_1_mensuel_ttc_dh"
            ],
            Abonnement.TYPE_PRO_PALIER_2_TRIMESTRIEL: tarifs[
                "pro_palier_2_trimestriel_ttc_dh"
            ],
            Abonnement.TYPE_PRO_PALIER_3_ANNUEL: tarifs[
                "pro_palier_3_annuel_ttc_dh"
            ],
        }
        for type_abonnement, montant in attendu.items():
            abonnement = Abonnement(
                type_abonnement=type_abonnement,
                montant=Decimal("0"),
            )
            self.assertEqual(
                abonnement.montant_reference(), Decimal(str(montant))
            )

    def test_tarifs_pro_ttc_sans_cle_ht(self):
        tarifs = settings.MIZANE_TARIFS
        attendu = {
            "pro_palier_1_mensuel_ttc_dh": 499,
            "pro_palier_2_mensuel_ttc_dh": 999,
            "pro_palier_3_mensuel_ttc_dh": 1999,
            "pro_palier_1_trimestriel_ttc_dh": 1379,
            "pro_palier_2_trimestriel_ttc_dh": 2759,
            "pro_palier_3_trimestriel_ttc_dh": 5519,
            "pro_palier_1_annuel_ttc_dh": 4999,
            "pro_palier_2_annuel_ttc_dh": 9999,
            "pro_palier_3_annuel_ttc_dh": 19999,
            "frais_entree_avocat_ttc_dh": 999,
        }
        for cle, montant in attendu.items():
            self.assertEqual(tarifs[cle], montant)
        self.assertFalse(
            any(cle.endswith("_ht_dh") for cle in tarifs)
        )

    def test_est_actif_faux_si_expire_ou_date_fin_depassee(self):
        utilisateur = creer_utilisateur()
        abonnement = Abonnement.objects.create(
            utilisateur=utilisateur,
            type_abonnement=Abonnement.TYPE_CITOYEN_ANNUEL,
            montant=Decimal("1499"),
            statut="expire",
        )
        self.assertFalse(abonnement.est_actif)
        abonnement.statut = "actif"
        abonnement.date_fin = date.today() - timedelta(days=1)
        abonnement.save()
        self.assertFalse(abonnement.est_actif)


class PaiementTests(TestCase):
    def test_creation_defauts(self):
        utilisateur = creer_utilisateur()
        abonnement = Abonnement.objects.create(
            utilisateur=utilisateur,
            type_abonnement=Abonnement.TYPE_CITOYEN_MENSUEL,
            montant=Decimal("149"),
        )
        paiement = Paiement.objects.create(
            utilisateur=utilisateur,
            abonnement=abonnement,
            montant=Decimal("149"),
            reference_transaction="CMI-TEST-001",
        )
        self.assertEqual(paiement.devise, "MAD")
        self.assertEqual(paiement.moyen, "CMI")
        self.assertEqual(paiement.statut, "en_attente")
        self.assertIn("reference_transaction", Paiement.DONNEES_PERSONNELLES)

    def test_reference_transaction_unique(self):
        utilisateur = creer_utilisateur()
        Paiement.objects.create(
            utilisateur=utilisateur,
            montant=Decimal("149"),
            reference_transaction="CMI-DOUBLE",
        )
        with self.assertRaises(IntegrityError):
            Paiement.objects.create(
                utilisateur=utilisateur,
                montant=Decimal("149"),
                reference_transaction="CMI-DOUBLE",
            )

    def test_aucun_numero_de_carte_stocke(self):
        noms_champs = [
            champ.name for champ in Paiement._meta.get_fields()
        ]
        for interdit in ("numero_carte", "carte", "cvv", "cvc"):
            self.assertNotIn(interdit, noms_champs)
