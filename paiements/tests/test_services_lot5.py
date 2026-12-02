"""Tests des services de paiement (lot 5, section 4.13).

Chaque correctif bloqueur du lot 5 est couvert : role jamais
modifie par le paiement (B3), reference agregateur obligatoire
(B4), double abonnement refuse (B6), frais d'entree avec nos
champs existants (B7), code especes 7 jours et collision geree
(B10), bon marque utilise seulement si le paiement aboutit (B11).
"""
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from comptes.models import Avocat, ConventionPilote
from paiements.models import Abonnement, BonPrepaye, Paiement
from paiements.services import (
    confirmer_paiement,
    initier_paiement,
    utiliser_bon_prepaye,
)

Utilisateur = get_user_model()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_avocat(email, palier=1, verifie=True):
    utilisateur = creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Me Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=verifie,
    )


def creer_convention_pilote(avocat):
    return ConventionPilote.objects.create(
        avocat=avocat,
        date_signature=date.today(),
        date_activation=timezone.now(),
        date_fin=timezone.now() + timedelta(days=30),
    )


class InitierPaiementTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.admin = creer_utilisateur("admin@example.com", "admin")

    def test_initier_citoyen_mensuel_especes(self):
        resultat = initier_paiement(
            self.citoyen, "citoyen_mensuel", "especes"
        )
        self.assertEqual(resultat["statut"], "EN_ATTENTE")
        self.assertTrue(
            resultat["code_reference_agent"].startswith("MZN-")
        )
        self.assertEqual(resultat["montant_total_dh"], 149.0)
        self.assertEqual(resultat["frais_entree_dh"], 0.0)
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        self.assertEqual(paiement.statut, "en_attente")
        self.assertEqual(paiement.abonnement.statut, "en_attente")
        delai_jours = (
            paiement.date_expiration_code.date()
            - timezone.now().date()
        ).days
        self.assertEqual(delai_jours, 7)
        self.assertEqual(
            paiement.abonnement.montant, Decimal("149")
        )

    def test_initier_pro_refuse_pour_citoyen(self):
        resultat = initier_paiement(
            self.citoyen, "pro_palier_2_mensuel", "CMI"
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.citoyen.refresh_from_db()
        self.assertEqual(self.citoyen.role, "citoyen")
        self.assertEqual(
            Abonnement.objects.filter(
                utilisateur=self.citoyen
            ).count(),
            0,
        )

    def test_admin_ne_souscrit_pas(self):
        resultat = initier_paiement(
            self.admin, "citoyen_mensuel", "CMI"
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertEqual(
            Abonnement.objects.filter(
                utilisateur=self.admin
            ).count(),
            0,
        )

    def test_initier_pro_refuse_sans_justificatif(self):
        avocat = creer_avocat("a@example.com", verifie=False)
        resultat = initier_paiement(
            avocat.utilisateur, "pro_palier_1_mensuel", "CMI"
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertEqual(
            Abonnement.objects.filter(
                utilisateur=avocat.utilisateur
            ).count(),
            0,
        )

    def test_initier_bon_direct_refuse(self):
        resultat = initier_paiement(
            self.citoyen, "citoyen_mensuel", "bon_prepaye"
        )
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_montants_depuis_settings(self):
        tarifs = settings.MIZANE_TARIFS
        for type_abonnement, cle in Abonnement.CLES_TARIFS.items():
            montant = Abonnement(
                type_abonnement=type_abonnement
            ).montant_reference()
            self.assertEqual(montant, Decimal(str(tarifs[cle])))

    def test_collision_code_especes_genere_nouveau_code(self):
        Paiement.objects.create(
            utilisateur=self.citoyen,
            montant=Decimal("149"),
            moyen="especes",
            code_reference_agent="MZN-AAAAAAAA",
            statut="en_attente",
        )
        with mock.patch(
            "paiements.services.secrets.token_hex",
            side_effect=["aaaaaaaa", "aaaaaaaa", "bbbbbbbb"],
        ):
            resultat = initier_paiement(
                creer_utilisateur("c2@example.com", "citoyen"),
                "citoyen_mensuel",
                "especes",
            )
        self.assertEqual(resultat["statut"], "EN_ATTENTE")
        self.assertEqual(
            resultat["code_reference_agent"], "MZN-BBBBBBBB"
        )


class FraisEntreeTests(TestCase):
    def test_frais_entree_annuel_zero(self):
        avocat = creer_avocat("a@example.com", palier=2)
        resultat = initier_paiement(
            avocat.utilisateur, "pro_palier_2_annuel", "CMI"
        )
        self.assertEqual(resultat["frais_entree_dh"], 0.0)
        self.assertEqual(resultat["montant_total_dh"], 9999.0)

    def test_frais_entree_nouvel_avocat_999(self):
        avocat = creer_avocat("a@example.com", palier=1)
        resultat = initier_paiement(
            avocat.utilisateur, "pro_palier_1_mensuel", "CMI"
        )
        self.assertEqual(resultat["frais_entree_dh"], 999.0)
        self.assertEqual(resultat["credit_frais_entree_dh"], 999.0)
        self.assertEqual(resultat["credit_frais_entree_restant_dh"], 500.0)
        self.assertEqual(resultat["montant_total_dh"], 999.0)
        self.assertEqual(resultat["total_premier_trimestre_dh"], 1497.0)

    def test_frais_entree_trimestriel_converti_en_credit(self):
        avocat = creer_avocat("a@example.com", palier=2)
        resultat = initier_paiement(
            avocat.utilisateur, "pro_palier_2_trimestriel", "CMI"
        )
        self.assertEqual(resultat["frais_entree_dh"], 999.0)
        self.assertEqual(resultat["credit_frais_entree_dh"], 999.0)
        self.assertEqual(resultat["montant_total_dh"], 2759.0)
        self.assertEqual(resultat["total_premier_trimestre_dh"], 2759.0)

    def test_frais_entree_ex_pilote_zero(self):
        avocat = creer_avocat("a@example.com", palier=1)
        creer_convention_pilote(avocat)
        resultat = initier_paiement(
            avocat.utilisateur, "pro_palier_1_mensuel", "CMI"
        )
        self.assertEqual(resultat["frais_entree_dh"], 0.0)
        self.assertEqual(resultat["montant_total_dh"], 499.0)

    def test_frais_entree_trimestriel_ex_pilote_zero(self):
        avocat = creer_avocat("a@example.com", palier=2)
        creer_convention_pilote(avocat)
        resultat = initier_paiement(
            avocat.utilisateur, "pro_palier_2_trimestriel", "CMI"
        )
        self.assertEqual(resultat["frais_entree_dh"], 0.0)
        self.assertEqual(resultat["montant_total_dh"], 2759.0)


class ConfirmerPaiementTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )

    def _initier(self, utilisateur=None, formule="citoyen_mensuel",
                 moyen="especes"):
        resultat = initier_paiement(
            utilisateur or self.citoyen, formule, moyen
        )
        self.assertEqual(resultat["statut"], "EN_ATTENTE")
        return Paiement.objects.get(id=resultat["paiement_id"])

    def test_confirmer_active_abonnement(self):
        paiement = self._initier()
        resultat = confirmer_paiement(paiement, "CASHPLUS_998877")
        self.assertEqual(resultat["statut"], "ACTIF")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "confirme")
        self.assertEqual(
            paiement.reference_transaction, "CASHPLUS_998877"
        )
        self.assertIsNotNone(paiement.confirme_le)
        abonnement = paiement.abonnement
        self.assertEqual(abonnement.statut, "actif")
        self.assertEqual(
            abonnement.date_fin,
            abonnement.date_debut + timedelta(days=30),
        )

    def test_confirmer_reference_vide_refusee(self):
        paiement = self._initier()
        resultat = confirmer_paiement(paiement, "")
        self.assertEqual(resultat["statut"], "ERREUR")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "en_attente")
        self.assertEqual(paiement.abonnement.statut, "en_attente")

    def test_confirmer_reference_espaces_refusee(self):
        paiement = self._initier()
        resultat = confirmer_paiement(paiement, "   ")
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_confirmer_deux_fois(self):
        paiement = self._initier()
        confirmer_paiement(paiement, "REF_1")
        resultat = confirmer_paiement(paiement, "REF_2")
        self.assertEqual(resultat["statut"], "DEJA_CONFIRME")
        paiement.refresh_from_db()
        self.assertEqual(paiement.reference_transaction, "REF_1")

    def test_code_especes_expire(self):
        paiement = self._initier()
        paiement.date_expiration_code = timezone.now() - timedelta(
            days=1
        )
        paiement.save()
        resultat = confirmer_paiement(paiement, "CASHPLUS_1")
        self.assertEqual(resultat["statut"], "CODE_EXPIRE")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "echoue")
        self.assertEqual(paiement.abonnement.statut, "en_attente")

    def test_double_abonnement_refuse(self):
        paiement = self._initier()
        confirmer_paiement(paiement, "REF_1")
        resultat = initier_paiement(
            self.citoyen, "citoyen_annuel", "CMI"
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertEqual(
            Abonnement.objects.filter(
                utilisateur=self.citoyen
            ).count(),
            1,
        )

    def test_paiement_en_attente_double_refuse(self):
        self._initier()
        resultat = initier_paiement(
            self.citoyen, "citoyen_mensuel", "CMI"
        )
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_role_inchange_apres_paiement_citoyen(self):
        paiement = self._initier()
        confirmer_paiement(paiement, "REF_1")
        self.citoyen.refresh_from_db()
        self.assertEqual(self.citoyen.role, "citoyen")

    def test_role_inchange_et_palier_mis_a_jour_avocat(self):
        avocat = creer_avocat("a@example.com", palier=1)
        paiement = self._initier(
            utilisateur=avocat.utilisateur,
            formule="pro_palier_3_annuel",
            moyen="CMI",
        )
        confirmer_paiement(paiement, "REF_1")
        avocat.utilisateur.refresh_from_db()
        avocat.refresh_from_db()
        self.assertEqual(avocat.utilisateur.role, "avocat")
        self.assertEqual(avocat.palier, 3)

    def test_aucun_numero_de_carte_stocke(self):
        noms_champs = [f.name for f in Paiement._meta.get_fields()]
        for interdit in ("numero_carte", "carte", "cvv", "cvc"):
            self.assertNotIn(interdit, noms_champs)


class BonPrepayeTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )

    def test_bon_usage_unique(self):
        BonPrepaye.objects.create(
            code_secret="MIZANE2027",
            formule_cible="citoyen_mensuel",
        )
        premier = utiliser_bon_prepaye(self.citoyen, "MIZANE2027")
        self.assertEqual(premier["statut"], "ACTIF")
        deuxieme = utiliser_bon_prepaye(self.citoyen, "MIZANE2027")
        self.assertEqual(deuxieme["statut"], "REFUSE")
        bon = BonPrepaye.objects.get(code_secret="MIZANE2027")
        self.assertTrue(bon.est_utilise)
        self.assertEqual(bon.utilise_par, self.citoyen)
        self.assertIsNotNone(bon.date_utilisation)

    def test_bon_invalide(self):
        resultat = utiliser_bon_prepaye(self.citoyen, "INCONNU")
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_bon_formule_pro_pour_citoyen_ne_consomme_pas(self):
        BonPrepaye.objects.create(
            code_secret="MIZANEPRO",
            formule_cible="pro_palier_1_mensuel",
        )
        resultat = utiliser_bon_prepaye(self.citoyen, "MIZANEPRO")
        self.assertEqual(resultat["statut"], "ERREUR")
        bon = BonPrepaye.objects.get(code_secret="MIZANEPRO")
        self.assertFalse(bon.est_utilise)
        self.assertIsNone(bon.utilise_par)

    def test_bon_casse_et_espaces_toleres(self):
        BonPrepaye.objects.create(
            code_secret="MIZANE2027",
            formule_cible="citoyen_mensuel",
        )
        resultat = utiliser_bon_prepaye(self.citoyen, " mizane2027 ")
        self.assertEqual(resultat["statut"], "ACTIF")
