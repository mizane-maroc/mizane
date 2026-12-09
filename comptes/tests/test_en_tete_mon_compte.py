"""Tests de l'apercu de l'en-tete du cabinet dans Mon compte.

L'encadre "Apercu de ton en-tete" affiche, pour un avocat, les
donnees de son profil telles qu'elles apparaitront en haut des
actes generes. Il ne s'affiche jamais pour un citoyen.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Avocat, Citoyen

Utilisateur = get_user_model()
URL_PROFIL = reverse("comptes:page_profil")


def _creer_avocat(email, nom="Me Salma Idrissi", ville="Casablanca",
                  barreau="Casablanca", telephone="+212 600 000 001"):
    utilisateur = Utilisateur(
        email=email, role="avocat", telephone=telephone
    )
    utilisateur.set_password("MotDePasseSolide2026!")
    utilisateur.save()
    Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet=nom,
        ville=ville,
        barreau=barreau,
    )
    return utilisateur


class EnTeteCabinetMonCompteTests(TestCase):
    def test_avocat_voit_en_tete_avec_donnees_profil(self):
        utilisateur = _creer_avocat("avocat.entete@example.ma")
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_PROFIL)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aperçu de ton en-tête")
        self.assertContains(reponse, "Me Salma Idrissi")
        self.assertContains(reponse, "Casablanca")
        self.assertContains(
            reponse,
            "Tél. : +212 600 000 001 - Courriel : avocat.entete@example.ma",
        )
        self.assertContains(reponse, "Barreau : Casablanca")
        self.assertNotContains(reponse, "Non renseigné")
        self.assertNotContains(
            reponse, "Complète ton profil pour que ton en-tête soit complet"
        )

    def test_en_tete_quatre_lignes_dans_ordre(self):
        utilisateur = _creer_avocat("avocat.ordre@example.ma")
        self.client.force_login(utilisateur)
        contenu = self.client.get(URL_PROFIL).content.decode()
        positions = [
            contenu.index("Me Salma Idrissi"),
            contenu.index(">Casablanca<"),
            contenu.index("Tél. : +212 600 000 001"),
            contenu.index("Barreau : Casablanca"),
        ]
        self.assertEqual(positions, sorted(positions))

    def test_citoyen_ne_voit_pas_en_tete(self):
        utilisateur = Utilisateur(email="citoyen.entete@example.ma", role="citoyen")
        utilisateur.set_password("MotDePasseSolide2026!")
        utilisateur.save()
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Test")
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_PROFIL)
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Aperçu de ton en-tête")
        self.assertNotContains(reponse, "Barreau :")

    def test_en_tete_suit_modification_profil_en_base(self):
        utilisateur = _creer_avocat("avocat.maj@example.ma")
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_PROFIL)
        self.assertContains(reponse, "Casablanca")
        avocat = Avocat.objects.get(utilisateur=utilisateur)
        avocat.ville = "Rabat"
        avocat.barreau = "Rabat"
        avocat.save()
        reponse = self.client.get(URL_PROFIL)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Rabat")
        self.assertContains(reponse, "Barreau : Rabat")
        self.assertNotContains(reponse, "Barreau : Casablanca")

    def test_champ_manquant_affiche_non_renseigne_avec_note(self):
        utilisateur = _creer_avocat(
            "avocat.incomplet@example.ma", telephone=None
        )
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_PROFIL)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aperçu de ton en-tête")
        self.assertContains(reponse, "Tél. : Non renseigné")
        self.assertContains(
            reponse, "Complète ton profil pour que ton en-tête soit complet sur tes actes."
        )

    def test_ville_vide_affiche_non_renseigne(self):
        utilisateur = _creer_avocat("avocat.ville@example.ma")
        Avocat.objects.filter(utilisateur=utilisateur).update(ville="")
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_PROFIL)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Non renseigné")
        self.assertContains(
            reponse, "Complète ton profil pour que ton en-tête soit complet sur tes actes."
        )
