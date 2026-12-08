"""Tests Lot 6 : vues API Passeport et calculateur successoral."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Avocat, Citoyen, JetonAPI
from dossiers.models import Passeport

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


def creer_citoyen(email="citoyen@example.ma"):
    utilisateur = Utilisateur(email=email, role="citoyen")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    return Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )


def creer_avocat(email, palier=2):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=True,
    )


def jeton_pour(utilisateur):
    _, cle = JetonAPI.emettre(utilisateur, nom="test")
    return {"HTTP_AUTHORIZATION": "Token " + cle}


class PasseportVueTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.avocat_p2 = creer_avocat("p2@example.ma", palier=2)
        self.avocat_p1 = creer_avocat("p1@example.ma", palier=1)

    def _poster_json(self, url, donnees, utilisateur):
        return self.client.post(
            url,
            data=json.dumps(donnees),
            content_type="application/json",
            **jeton_pour(utilisateur),
        )

    def test_sans_jeton_401(self):
        reponse = self.client.post(
            reverse("dossiers:api_passeport_pret"),
            data=json.dumps({}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 401)

    def test_brouillon_puis_pret_puis_transmis(self):
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_brouillon"),
            {
                "personne_confiance_nom": "Fatima Benali",
                "personne_confiance_contact": "0600000099",
                "inventaire_patrimoine": [
                    {"type": "Appartement", "titre_foncier": "1/C"}
                ],
            },
            self.citoyen.utilisateur,
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["statut"], "brouillon")

        reponse = self._poster_json(
            reverse("dossiers:api_passeport_pret"),
            {},
            self.citoyen.utilisateur,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            json.loads(reponse.content)["statut"], "pret"
        )

        reponse = self._poster_json(
            reverse("dossiers:api_passeport_transmettre"),
            {
                "avocat_id": self.avocat_p2.pk,
                "consentement_explicite": True,
            },
            self.citoyen.utilisateur,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            json.loads(reponse.content)["statut"], "transmis"
        )
        passeport = Passeport.objects.get(citoyen=self.citoyen)
        self.assertEqual(passeport.avocat, self.avocat_p2)

    def test_transmettre_sans_consentement_400(self):
        self._poster_json(
            reverse("dossiers:api_passeport_brouillon"),
            {
                "personne_confiance_nom": "Fatima",
                "inventaire_patrimoine": [{"type": "Appartement"}],
            },
            self.citoyen.utilisateur,
        )
        self._poster_json(
            reverse("dossiers:api_passeport_pret"),
            {},
            self.citoyen.utilisateur,
        )
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_transmettre"),
            {
                "avocat_id": self.avocat_p2.pk,
                "consentement_explicite": False,
            },
            self.citoyen.utilisateur,
        )
        self.assertEqual(reponse.status_code, 400)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_transmettre_palier_1_403(self):
        """Hors acces ouvert, la transmission du passeport
        familial est reservee aux paliers 2 et 3 (403). En
        acces ouvert, tous les paliers peuvent recevoir."""
        self._poster_json(
            reverse("dossiers:api_passeport_brouillon"),
            {
                "personne_confiance_nom": "Fatima",
                "inventaire_patrimoine": [{"type": "Appartement"}],
            },
            self.citoyen.utilisateur,
        )
        self._poster_json(
            reverse("dossiers:api_passeport_pret"),
            {},
            self.citoyen.utilisateur,
        )
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_transmettre"),
            {
                "avocat_id": self.avocat_p1.pk,
                "consentement_explicite": True,
            },
            self.citoyen.utilisateur,
        )
        self.assertEqual(reponse.status_code, 403)

    def test_avocat_ne_peut_pas_creer_passeport(self):
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_brouillon"),
            {"personne_confiance_nom": "Fatima"},
            self.avocat_p2.utilisateur,
        )
        self.assertEqual(reponse.status_code, 403)

    def test_preparer_dossier(self):
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_preparer_dossier"),
            {"situation_familiale": {"testament": True}},
            self.citoyen.utilisateur,
        )
        self.assertEqual(reponse.status_code, 200)
        passeport = Passeport.objects.get(citoyen=self.citoyen)
        self.assertTrue(passeport.situation_familiale["testament"])


class CalculSuccessionVueTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()

    def _poster_json(self, url, donnees):
        return self.client.post(
            url,
            data=json.dumps(donnees),
            content_type="application/json",
            **jeton_pour(self.citoyen.utilisateur),
        )

    def test_calcul_ok_et_etiquette(self):
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_calcul_succession"),
            {
                "epouse_survivante": True,
                "pere_vivant": True,
                "mere_vivante": True,
                "nb_fils": 1,
                "nb_filles": 1,
            },
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["statut"], "HYPOTHESE_CALCULEE")
        self.assertIn("etiquette", donnees)
        total = sum(
            partie["pourcentage"]
            for partie in donnees["repartition"]
        )
        self.assertAlmostEqual(total, 100, delta=0.05)

    def test_calcul_nb_fils_invalide_400(self):
        """Correction B6 : entree non numerique = 400, jamais 500."""
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_calcul_succession"),
            {"nb_fils": "huit"},
        )
        self.assertEqual(reponse.status_code, 400)

    def test_calcul_nb_fils_negatif_400(self):
        """Correction B5 : valeur negative = 400, jamais 500."""
        reponse = self._poster_json(
            reverse("dossiers:api_passeport_calcul_succession"),
            {"nb_fils": -1, "nb_filles": 2},
        )
        self.assertEqual(reponse.status_code, 400)
