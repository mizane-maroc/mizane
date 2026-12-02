"""Tests des vues API du pilote avocat (lot 4).

Les vues sont appelees directement (RequestFactory) car la
route n'est pas encore cablee dans comptes/urls.py (voir le
rapport d'integration du lot 4).
"""
import json
from datetime import date

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from comptes.models import Avocat, ConventionPilote, JetonAPI
from comptes.views_pilote import (
    api_activer_pilote,
    api_statut_pilote,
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


def creer_avocat(email, palier=1):
    utilisateur = creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Me Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )


def creer_convention(avocat):
    avocat.convention_pilote_signee = True
    avocat.justificatif_barreau_verifie = True
    avocat.save()
    return ConventionPilote.objects.create(
        avocat=avocat, date_signature=date(2026, 11, 18)
    )


def requete_post(cle, donnees):
    return USINE.post(
        "/",
        data=json.dumps(donnees),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {cle}",
    )


class ActiverPiloteVuesTests(TestCase):
    def setUp(self):
        self.admin = creer_utilisateur("admin@example.com", "admin")
        self.cle_admin = creer_jeton(self.admin)
        self.avocat = creer_avocat("a1@example.com", palier=1)
        creer_convention(self.avocat)

    def test_sans_jeton_401(self):
        requete = USINE.post(
            "/",
            data=json.dumps({"avocat_id": self.avocat.pk}),
            content_type="application/json",
        )
        reponse = api_activer_pilote(requete)
        self.assertEqual(reponse.status_code, 401)

    def test_non_admin_403(self):
        cle_avocat = creer_jeton(self.avocat.utilisateur)
        requete = requete_post(
            cle_avocat, {"avocat_id": self.avocat.pk}
        )
        reponse = api_activer_pilote(requete)
        self.assertEqual(reponse.status_code, 403)

    def test_activation_ok_200(self):
        requete = requete_post(
            self.cle_admin, {"avocat_id": self.avocat.pk}
        )
        reponse = api_activer_pilote(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "ACTIF")
        self.assertEqual(contenu["palier"], 2)
        self.avocat.refresh_from_db()
        self.assertTrue(self.avocat.est_pilote)

    def test_activation_sans_convention_400(self):
        avocat2 = creer_avocat("a2@example.com", palier=1)
        requete = requete_post(
            self.cle_admin, {"avocat_id": avocat2.pk}
        )
        reponse = api_activer_pilote(requete)
        self.assertEqual(reponse.status_code, 400)

    def test_statut_pilote_pour_admin_et_avocat(self):
        requete = requete_post(
            self.cle_admin, {"avocat_id": self.avocat.pk}
        )
        api_activer_pilote(requete)
        reponse = api_statut_pilote(
            USINE.get(
                "/",
                HTTP_AUTHORIZATION=f"Token {self.cle_admin}",
            ),
            self.avocat.pk,
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut_pilote"], "actif")
        self.assertTrue(contenu["est_pilote"])

    def test_statut_pilote_tiers_403(self):
        autre = creer_avocat("autre@example.com", palier=2)
        cle_autre = creer_jeton(autre.utilisateur)
        reponse = api_statut_pilote(
            USINE.get(
                "/",
                HTTP_AUTHORIZATION=f"Token {cle_autre}",
            ),
            self.avocat.pk,
        )
        self.assertEqual(reponse.status_code, 403)
