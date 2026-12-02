"""Tests des vues API paiements (lot 5, section 4.13).

Les vues sont appelees directement (RequestFactory), comme pour
les vues F8 : l'authentification par jeton API est testee de la
meme facon.
"""
import json

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from comptes.models import Avocat, JetonAPI
from paiements.models import BonPrepaye, Paiement
from paiements.views import (
    api_confirmer_paiement,
    api_initier_paiement,
    api_utiliser_bon,
)

Utilisateur = get_user_model()
USINE = RequestFactory()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_jeton(utilisateur):
    _, cle_brute = JetonAPI.emettre(utilisateur, nom="test")
    return cle_brute


def requete_post(cle, donnees):
    return USINE.post(
        "/",
        data=json.dumps(donnees),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {cle}",
    )


class InitierVuesTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.cle = creer_jeton(self.citoyen)

    def test_sans_jeton_401(self):
        requete = USINE.post(
            "/",
            data=json.dumps({}),
            content_type="application/json",
        )
        reponse = api_initier_paiement(requete)
        self.assertEqual(reponse.status_code, 401)

    def test_initier_especes_201(self):
        requete = requete_post(
            self.cle,
            {"type_abonnement": "citoyen_mensuel", "moyen": "especes"},
        )
        reponse = api_initier_paiement(requete)
        self.assertEqual(reponse.status_code, 201)
        contenu = json.loads(reponse.content)
        self.assertTrue(
            contenu["code_reference_agent"].startswith("MZN-")
        )
        self.assertEqual(contenu["montant_total_dh"], 149.0)

    def test_initier_formule_inconnue_400(self):
        requete = requete_post(
            self.cle,
            {"type_abonnement": "inconnue", "moyen": "especes"},
        )
        reponse = api_initier_paiement(requete)
        self.assertEqual(reponse.status_code, 400)

    def test_initier_pro_pour_citoyen_400(self):
        requete = requete_post(
            self.cle,
            {
                "type_abonnement": "pro_palier_1_mensuel",
                "moyen": "CMI",
            },
        )
        reponse = api_initier_paiement(requete)
        self.assertEqual(reponse.status_code, 400)


class ConfirmerVuesTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.cle_citoyen = creer_jeton(self.citoyen)
        self.admin = creer_utilisateur("admin@example.com", "admin")
        self.cle_admin = creer_jeton(self.admin)
        requete = requete_post(
            self.cle_citoyen,
            {"type_abonnement": "citoyen_mensuel", "moyen": "especes"},
        )
        reponse = api_initier_paiement(requete)
        contenu = json.loads(reponse.content)
        self.paiement = Paiement.objects.get(
            id=contenu["paiement_id"]
        )

    def test_confirmer_non_admin_403(self):
        requete = requete_post(
            self.cle_citoyen,
            {
                "paiement_id": self.paiement.id,
                "reference_aggregateur": "CASHPLUS_1",
            },
        )
        reponse = api_confirmer_paiement(requete)
        self.assertEqual(reponse.status_code, 403)

    def test_confirmer_admin_200(self):
        requete = requete_post(
            self.cle_admin,
            {
                "paiement_id": self.paiement.id,
                "reference_aggregateur": "CASHPLUS_1",
            },
        )
        reponse = api_confirmer_paiement(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "ACTIF")

    def test_confirmer_reference_vide_400(self):
        requete = requete_post(
            self.cle_admin,
            {
                "paiement_id": self.paiement.id,
                "reference_aggregateur": "",
            },
        )
        reponse = api_confirmer_paiement(requete)
        self.assertEqual(reponse.status_code, 400)

    def test_confirmer_paiement_introuvable_404(self):
        requete = requete_post(
            self.cle_admin,
            {
                "paiement_id": 99999,
                "reference_aggregateur": "REF_1",
            },
        )
        reponse = api_confirmer_paiement(requete)
        self.assertEqual(reponse.status_code, 404)


class UtiliserBonVuesTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.cle = creer_jeton(self.citoyen)
        BonPrepaye.objects.create(
            code_secret="MIZANE2027",
            formule_cible="citoyen_mensuel",
        )

    def test_utiliser_bon_200(self):
        requete = requete_post(
            self.cle, {"code_secret": "MIZANE2027"}
        )
        reponse = api_utiliser_bon(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "ACTIF")

    def test_utiliser_bon_deux_fois_400(self):
        requete = requete_post(
            self.cle, {"code_secret": "MIZANE2027"}
        )
        api_utiliser_bon(requete)
        requete = requete_post(
            self.cle, {"code_secret": "MIZANE2027"}
        )
        reponse = api_utiliser_bon(requete)
        self.assertEqual(reponse.status_code, 400)
