"""Tests affichage propre des noms, villes et barreaux corrompus.

Cause (8 decembre 2026) : la carte annuaire live de "hamza"
affichait ['hamza '], ['casablanca '] etc. Le correctif du
lot 2 (PR 20) nettoyait le nom dans le serialiseur et dans
l'API JSON, et au save() des profils, mais la page annuaire
rend les champs bruts du modele dans le gabarit, et la ligne
deja corrompue en base n'est jamais re-sauvegardee : le
gabarit la rendait telle quelle. Le filtre `nettoyer` et le
nettoyage des dictionnaires API reparent l'affichage sans
toucher a la base.
"""
from django.template import Context, Template
from django.test import TestCase
from django.urls import reverse

from comptes.models import Avocat, Citoyen, Specialite
from comptes.tests.test_annuaire_transmission import creer_avocat
from comptes.views import serialiser_utilisateur
from dossiers.services_passeport_preuves import (
    creer_passeport_preuves,
    enregistrer_fait_chronologique,
    verser_vers_dossier_f8,
)
from dossiers.tests.test_lot6_vues_passeport import creer_citoyen

NOM_CORROMPU = "['hamza ']"
VILLE_CORROMPUE = "['casablanca ']"
BARREAU_CORROMPU = "['Casablanca ']"


def corrompre_avocat(avocat):
    """Ecrit des valeurs corrompues comme en production, sans
    passer par save() (qui nettoierait)."""
    Avocat.objects.filter(pk=avocat.pk).update(
        nom_complet=NOM_CORROMPU,
        ville=VILLE_CORROMPUE,
        barreau=BARREAU_CORROMPU,
    )
    avocat.refresh_from_db()
    return avocat


class FiltreNettoyerTests(TestCase):
    def _rendre(self, valeur):
        gabarit = Template(
            "{% load mizane_format %}{{ valeur|nettoyer }}"
        )
        return gabarit.render(Context({"valeur": valeur}))

    def test_representation_de_liste_deballee(self):
        self.assertEqual(self._rendre("['hamza ']"), "hamza")
        self.assertEqual(self._rendre('["Casablanca "]'), "Casablanca")

    def test_liste_deballee(self):
        self.assertEqual(self._rendre(["hamza", "autre"]), "hamza")

    def test_valeur_propre_inchangee(self):
        self.assertEqual(self._rendre("Hamza Bennis"), "Hamza Bennis")
        self.assertEqual(self._rendre(""), "")
        self.assertEqual(self._rendre(None), "")


class CarteAnnuaireCorrompueTests(TestCase):
    def setUp(self):
        self.specialite = Specialite.objects.create(nom="penal")
        self.avocat = corrompre_avocat(
            creer_avocat(
                "hamza@example.ma",
                "Hamza Propre",
                verifie=False,
                specialites=[self.specialite],
            )
        )

    def test_page_annuaire_affiche_nom_ville_barreau_propres(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertContains(reponse, "hamza")
        self.assertContains(reponse, "casablanca")
        self.assertContains(reponse, "Barreau Casablanca")
        self.assertNotContains(reponse, "['hamza")
        self.assertNotContains(reponse, "['casablanca")
        self.assertNotContains(reponse, "['Casablanca")

    def test_api_liste_avocats_nettoie_ville_et_barreau(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        lignes = {l["nom_complet"]: l for l in reponse.json()["avocats"]}
        self.assertIn("hamza", lignes)
        self.assertEqual(lignes["hamza"]["ville"], "casablanca")
        self.assertEqual(lignes["hamza"]["barreau"], "Casablanca")

    def test_serialiseur_avocat_nettoie_ville_et_barreau(self):
        profil = serialiser_utilisateur(self.avocat.utilisateur)
        self.assertEqual(profil["profil"]["nom_complet"], "hamza")
        self.assertEqual(profil["profil"]["ville"], "casablanca")
        self.assertEqual(profil["profil"]["barreau"], "Casablanca")


class MonCompteEtTransmissionCorrompusTests(TestCase):
    def setUp(self):
        self.specialite = Specialite.objects.create(nom="penal")
        self.avocat = corrompre_avocat(
            creer_avocat(
                "hamza@example.ma",
                "Hamza Propre",
                verifie=False,
                palier=1,
                specialites=[self.specialite],
            )
        )
        self.citoyen = creer_citoyen()
        Citoyen.objects.filter(pk=self.citoyen.pk).update(
            nom_complet="['Citoyen Test ']", ville="['Rabat ']"
        )
        self.citoyen.refresh_from_db()
        self.passeport = creer_passeport_preuves(
            self.citoyen, "Penal", "situation"
        )
        enregistrer_fait_chronologique(
            self.passeport,
            self.citoyen.utilisateur,
            "2023-03-31",
            "Faux proces-verbal",
            description="Fait de test.",
        )
        verser_vers_dossier_f8(self.passeport)
        self.client.force_login(self.citoyen.utilisateur)

    def test_serialiseur_citoyen_nettoie_nom_et_ville(self):
        profil = serialiser_utilisateur(self.citoyen.utilisateur)
        self.assertEqual(profil["profil"]["nom_complet"], "Citoyen Test")
        self.assertEqual(profil["profil"]["ville"], "Rabat")

    def test_mon_compte_affiche_nom_propre(self):
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertContains(reponse, "Citoyen Test")
        self.assertNotContains(reponse, "['Citoyen")

    def test_selecteur_transmission_affiche_avocat_propre(self):
        reponse = self.client.get(
            reverse("dossiers:page_passeport_preuves"),
            {"passeport": self.passeport.pk},
        )
        self.assertContains(
            reponse, "hamza (casablanca, Barreau Casablanca, Palier 1)"
        )
        self.assertNotContains(reponse, "['hamza")
        self.assertNotContains(reponse, "['casablanca")
