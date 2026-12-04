"""Tests des pages HTML comptes."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Citoyen

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


class PagesComptesTests(TestCase):
    def test_pages_comptes_publiques_200(self):
        for nom, texte in [
            ("comptes:page_inscription", "Créer un compte"),
            ("comptes:page_connexion", "Se connecter"),
        ]:
            reponse = self.client.get(reverse(nom))
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, texte)
        accueil = self.client.get(reverse("parcours:accueil"))
        self.assertContains(accueil, "Créer un compte")
        self.assertContains(accueil, "Se connecter")

    def test_inscription_citoyen_masque_champs_avocat(self):
        reponse = self.client.get(reverse("comptes:page_inscription") + "?role=citoyen")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'id="champs-avocat" hidden')

    def test_inscription_avocat_periodes_mensuel_trimestriel_annuel(self):
        reponse = self.client.get(
            reverse("comptes:page_inscription") + "?role=avocat&palier=2&periode=trimestriel"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Palier 2 : 999 DH par mois")
        self.assertContains(reponse, "Palier 2 : 2 759 DH pour 3 mois")
        self.assertContains(reponse, "Palier 2 : 9 999 DH par an")
        self.assertContains(reponse, 'value="2-trimestriel" selected')
        self.assertContains(reponse, 'id="champs-avocat"')
        self.assertNotContains(reponse, 'id="champs-avocat" hidden')

    def test_inscription_html_cree_citoyen_mre(self):
        reponse = self.client.post(
            reverse("comptes:page_inscription"),
            {
                "role": "citoyen",
                "nom_complet": "Citoyen HTML",
                "email": "citoyen.html@example.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "ville": "Casablanca",
                "pays_residence": "France",
                "est_mre": "1",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        citoyen = Citoyen.objects.get()
        self.assertTrue(citoyen.est_mre)

    def test_connexion_html_et_profil(self):
        utilisateur = Utilisateur(email="citoyen.login@example.ma", role="citoyen")
        utilisateur.set_password(MOT_DE_PASSE)
        utilisateur.save()
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Login")
        reponse = self.client.post(
            reverse("comptes:page_connexion"),
            {"identifiant": "citoyen.login@example.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 302)
        profil = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(profil.status_code, 200)
        self.assertContains(profil, "Citoyen Login")
        self.assertContains(profil, "Mon compte")


class AbonnementPageTests(TestCase):
    def test_abonnement_page_formules_et_paiement_attente(self):
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Citoyen mensuel")
        self.assertContains(reponse, "Pro palier 3 mensuel")
        self.assertContains(reponse, "Créer un compte")
        utilisateur = Utilisateur(email="abonne.html@example.ma", role="citoyen")
        utilisateur.set_password(MOT_DE_PASSE)
        utilisateur.save()
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Abonne HTML")
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("parcours:abonnement"),
            {"type_abonnement": "citoyen_mensuel", "moyen": "especes"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Paiement créé en attente")
        self.assertContains(reponse, "Code espèces")
