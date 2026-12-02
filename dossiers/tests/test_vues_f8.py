"""Tests des vues API F8 (lot 4, section 4.7).

Les vues sont appelees directement (RequestFactory) car les
routes ne sont pas encore cablees dans dossiers/urls.py (voir
le rapport d'integration du lot 4) : l'authentification par
jeton API est testee de la meme facon.
"""
import json

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings

from comptes.models import Avocat, Citoyen, JetonAPI, Specialite
from dossiers.models import DossierF8
from dossiers.services_f8 import transmettre_dossier_f8
from dossiers.views_f8 import (
    api_accepter_f8,
    api_refuser_f8,
    api_transmettre_f8,
    api_voir_dossier_f8,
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


def creer_citoyen(email="citoyen@example.com"):
    utilisateur = creer_utilisateur(email, "citoyen")
    return Citoyen.objects.create(
        utilisateur=utilisateur,
        nom_complet="Karim Benali",
        telephone="0600000001",
        ville="Casablanca",
    )


def creer_avocat(email, palier=2):
    utilisateur = creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Me Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )


def requete_post(cle, donnees):
    return USINE.post(
        "/",
        data=json.dumps(donnees),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {cle}",
    )


def requete_get(cle):
    return USINE.get("/", HTTP_AUTHORIZATION=f"Token {cle}")


@override_settings(MIZANE_ACCES_OUVERT=False)
class TransmettreVuesTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.cle_citoyen = creer_jeton(self.citoyen.utilisateur)
        self.avocat = creer_avocat("a2@example.com", palier=2)
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Dossier test",
            ville="Casablanca",
            faits_resumes="Faits.",
        )

    def test_sans_jeton_401(self):
        requete = USINE.post(
            "/",
            data=json.dumps({}),
            content_type="application/json",
        )
        reponse = api_transmettre_f8(requete)
        self.assertEqual(reponse.status_code, 401)

    def test_transmission_ok_200(self):
        requete = requete_post(
            self.cle_citoyen,
            {
                "dossier_id": self.dossier.pk,
                "avocat_id": self.avocat.pk,
                "consentement": True,
            },
        )
        reponse = api_transmettre_f8(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "TRANSMIS")

    def test_transmission_sans_consentement_400(self):
        requete = requete_post(
            self.cle_citoyen,
            {
                "dossier_id": self.dossier.pk,
                "avocat_id": self.avocat.pk,
                "consentement": False,
            },
        )
        reponse = api_transmettre_f8(requete)
        self.assertEqual(reponse.status_code, 400)

    def test_transmission_par_non_proprietaire_403(self):
        autre = creer_citoyen("autre@example.com")
        cle_autre = creer_jeton(autre.utilisateur)
        requete = requete_post(
            cle_autre,
            {
                "dossier_id": self.dossier.pk,
                "avocat_id": self.avocat.pk,
                "consentement": True,
            },
        )
        reponse = api_transmettre_f8(requete)
        self.assertEqual(reponse.status_code, 403)

    def test_transmission_par_avocat_403(self):
        cle_avocat = creer_jeton(self.avocat.utilisateur)
        requete = requete_post(
            cle_avocat,
            {
                "dossier_id": self.dossier.pk,
                "avocat_id": self.avocat.pk,
                "consentement": True,
            },
        )
        reponse = api_transmettre_f8(requete)
        self.assertEqual(reponse.status_code, 403)

    def test_transmission_palier_1_403(self):
        avocat_p1 = creer_avocat("a1@example.com", palier=1)
        requete = requete_post(
            self.cle_citoyen,
            {
                "dossier_id": self.dossier.pk,
                "avocat_id": avocat_p1.pk,
                "consentement": True,
            },
        )
        reponse = api_transmettre_f8(requete)
        self.assertEqual(reponse.status_code, 403)


class VoirAccepterRefuserVuesTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.cle_citoyen = creer_jeton(self.citoyen.utilisateur)
        self.avocat = creer_avocat("a2@example.com", palier=2)
        self.cle_avocat = creer_jeton(self.avocat.utilisateur)
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Dossier test",
            ville="Casablanca",
            faits_resumes="Faits.",
        )
        transmettre_dossier_f8(
            self.dossier,
            self.avocat,
            self.citoyen,
            consentement_explicite=True,
        )

    def test_avocat_voit_dossier_masque(self):
        reponse = api_voir_dossier_f8(
            requete_get(self.cle_avocat), self.dossier.pk
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertIn("masquee", contenu["citoyen"]["nom_complet"])
        self.assertIsNotNone(contenu["heures_restantes"])

    def test_citoyen_voit_ses_donnees(self):
        reponse = api_voir_dossier_f8(
            requete_get(self.cle_citoyen), self.dossier.pk
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(
            contenu["citoyen"]["nom_complet"], "Karim Benali"
        )

    def test_tiers_refuse_403(self):
        autre = creer_avocat("autre@example.com", palier=2)
        cle_autre = creer_jeton(autre.utilisateur)
        reponse = api_voir_dossier_f8(
            requete_get(cle_autre), self.dossier.pk
        )
        self.assertEqual(reponse.status_code, 403)

    def test_accepter_debloque_coordonnees(self):
        requete = requete_post(
            self.cle_avocat, {"dossier_id": self.dossier.pk}
        )
        reponse = api_accepter_f8(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "ACCEPTE")
        self.assertEqual(
            contenu["coordonnees_citoyen"]["telephone"],
            "0600000001",
        )
        reponse_vue = api_voir_dossier_f8(
            requete_get(self.cle_avocat), self.dossier.pk
        )
        contenu_vue = json.loads(reponse_vue.content)
        self.assertEqual(
            contenu_vue["citoyen"]["nom_complet"], "Karim Benali"
        )

    def test_refuser_libere_et_repropose(self):
        specialite = Specialite.objects.create(nom="famille")
        self.dossier.specialite = specialite
        self.dossier.save()
        avocat_b = creer_avocat("ab@example.com", palier=2)
        avocat_b.specialites.add(specialite)
        self.avocat.specialites.add(specialite)
        requete = requete_post(
            self.cle_avocat, {"dossier_id": self.dossier.pk}
        )
        reponse = api_refuser_f8(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "LIBERE")
        self.assertEqual(
            contenu["reproposition"]["statut"], "REPROPOSE"
        )
        self.dossier.refresh_from_db()
        self.assertEqual(self.dossier.avocat, avocat_b)
