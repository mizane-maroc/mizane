"""Tests des vues du GPS tribunal (Lot 2)."""
import html

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import JetonAPI
from tribunal.models import Tribunal

AVERTISSEMENT = "ne remplace pas la consultation d'un avocat"


def _contenu(reponse):
    """Contenu HTML de la reponse, avec les entites decodees."""
    return html.unescape(reponse.content.decode("utf-8"))


class VuesTribunalTests(TestCase):
    def test_accueil_affiche_formulaire_et_avertissement(self):
        reponse = self.client.get(reverse("tribunal:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "GPS tribunal")
        self.assertIn(AVERTISSEMENT, _contenu(reponse))
        self.assertContains(reponse, "particulier")

    def test_accueil_base_vide_affichee_honnetement(self):
        reponse = self.client.get(reverse("tribunal:accueil"))
        self.assertContains(reponse, "Aucun tribunal enregistre")

    def test_resultat_particulier_montant_eleve(self):
        reponse = self.client.get(
            reverse("tribunal:resultat"),
            {"nature": "particulier", "montant": "20000", "ville": "Oujda"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Tribunal de premiere instance")
        self.assertContains(reponse, "Loi 38-15, art. 1er")
        self.assertContains(
            reponse, "adresse non verifiee, donnee manquante signalee"
        )
        self.assertIn(AVERTISSEMENT, _contenu(reponse))

    def test_resultat_sans_tribunal_en_base_ne_renvoie_pas_d_adresse(self):
        reponse = self.client.get(
            reverse("tribunal:resultat"),
            {"nature": "commercial", "ville": "Casablanca"},
        )
        self.assertContains(reponse, "Tribunal de commerce")
        self.assertContains(
            reponse, "adresse non verifiee, donnee manquante signalee"
        )

    def test_resultat_avec_tribunal_en_base_affiche_adresse_verifiee(self):
        Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_TPI,
            ville="Rabat",
            adresse="Adresse fournie par l'admin, a verifier.",
            telephone="0537000000",
            source_verification="Site du ministere de la Justice, "
            "verifie le 2026-11-18.",
        )
        reponse = self.client.get(
            reverse("tribunal:resultat"),
            {"nature": "famille", "ville": "Rabat"},
        )
        self.assertIn(
            "Adresse fournie par l'admin", _contenu(reponse)
        )
        self.assertContains(reponse, "Donnee verifiee")

    def test_resultat_montant_invalide_signale_sans_plantage(self):
        reponse = self.client.get(
            reverse("tribunal:resultat"),
            {"nature": "particulier", "montant": "abc"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "nombre entier")

    def test_resultat_nature_inconnue_signalee(self):
        reponse = self.client.get(
            reverse("tribunal:resultat"), {"nature": "inconnue"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Nature de litige inconnue")

    def test_liste_tribunaux_base_vide(self):
        reponse = self.client.get(reverse("tribunal:liste_tribunaux"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "0 tribunal")
        self.assertIn(AVERTISSEMENT, _contenu(reponse))

    def test_liste_tribunal_adresse_et_telephone_vides_propres(self):
        Tribunal.objects.create(
            type_tribunal=Tribunal.TYPE_TPI,
            ville="Rabat",
            adresse="",
            telephone="",
            source_verification="Decret 2.23.665, BO 7260 p.11493.",
        )
        reponse = self.client.get(reverse("tribunal:liste_tribunaux"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse, "adresse non verifiee, donnee manquante signalee"
        )
        self.assertContains(
            reponse, "telephone non verifie, donnee manquante signalee"
        )
        self.assertNotContains(reponse, "<table>")

    def test_api_competence_sans_jeton_401(self):
        reponse = self.client.get(
            reverse("tribunal:api_competence"),
            {"nature": "bail", "ville": "Marrakech"},
        )
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("Token", reponse.json()["detail"])

    def test_api_competence_json(self):
        utilisateur = get_user_model().objects.create(
            email="api@exemple.ma"
        )
        _jeton, cle = JetonAPI.emettre(utilisateur)
        reponse = self.client.get(
            reverse("tribunal:api_competence"),
            {"nature": "bail", "ville": "Marrakech"},
            HTTP_AUTHORIZATION=f"Token {cle}",
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["type_tribunal"], "tpi")
        self.assertEqual(donnees["reference"], "Loi 67-12, art. 71")
        self.assertIsNone(donnees["tribunal"])
        self.assertIn("avertissement", donnees)

    def test_api_competence_proximite_petit_montant(self):
        utilisateur = get_user_model().objects.create(
            email="api2@exemple.ma"
        )
        _jeton, cle = JetonAPI.emettre(utilisateur)
        reponse = self.client.get(
            reverse("tribunal:api_competence"),
            {"nature": "particulier", "montant": "3000"},
            HTTP_AUTHORIZATION=f"Token {cle}",
        )
        donnees = reponse.json()
        self.assertEqual(donnees["type_tribunal"], "proximite")
        self.assertIn("Loi 42-10, art. 10", donnees["reference"])
