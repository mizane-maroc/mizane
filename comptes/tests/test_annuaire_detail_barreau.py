"""Annuaire : fiche detail cliquable et barreau affiche seulement
s'il ressemble a un vrai barreau marocain.

Cause du defaut 5 (9 decembre 2026) : les noms de l'annuaire
n'etaient pas cliquables, aucune fiche detaillee ne s'ouvrait,
et la fiche « hamza » affichait « Barreau hajskievkl jeidbj »,
valeur libre saisie a l'inscription. La valeur en base n'est
jamais modifiee : l'affichage seul masque ce qui ne ressemble
a aucun des 17 barreaux du Maroc.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Avocat, Specialite
from comptes.services_annuaire import barreau_affiche

Utilisateur = get_user_model()


def creer_avocat_detail(email, nom, barreau, verifie=True, specialites=()):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password("MotDePasseTest123!")
    utilisateur.save()
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet=nom,
        ville="Casablanca",
        barreau=barreau,
        justificatif_barreau_verifie=verifie,
    )
    for specialite in specialites:
        avocat.specialites.add(specialite)
    return avocat


class BarreauAfficheTests(TestCase):
    def test_ville_de_barreau_reconnue(self):
        self.assertEqual(barreau_affiche("Casablanca"), "Casablanca")
        self.assertEqual(barreau_affiche("casablanca"), "Casablanca")
        self.assertEqual(barreau_affiche("CASABLANCA"), "Casablanca")
        self.assertEqual(barreau_affiche("Fes"), "Fès")
        self.assertEqual(barreau_affiche("Béni Mellal"), "Béni Mellal")
        self.assertEqual(barreau_affiche("beni mellal"), "Béni Mellal")

    def test_forme_barreau_de_x_acceptee(self):
        self.assertEqual(barreau_affiche("Barreau de Rabat"), "Rabat")
        self.assertEqual(barreau_affiche("Barreau d'Oujda"), "Oujda")
        self.assertEqual(barreau_affiche("barreau de tanger"), "Tanger")

    def test_valeur_incoherente_masquee(self):
        self.assertEqual(barreau_affiche("hajskievkl jeidbj"), "")
        self.assertEqual(barreau_affiche("n importe quoi"), "")
        self.assertEqual(barreau_affiche(""), "")
        self.assertEqual(barreau_affiche(None), "")

    def test_valeur_corrompue_deballee_avant_controle(self):
        self.assertEqual(barreau_affiche("['Casablanca ']"), "Casablanca")
        self.assertEqual(barreau_affiche("['n importe quoi ']"), "")


class AnnuaireDetailTests(TestCase):
    def setUp(self):
        self.penal = Specialite.objects.create(nom="penal")
        self.zahra = creer_avocat_detail(
            "zahra@example.ma",
            "Zahra Bennis",
            "Casablanca",
            specialites=[self.penal],
        )
        self.hamza = creer_avocat_detail(
            "hamza@example.ma",
            "Hamza Test",
            "hajskievkl jeidbj",
            verifie=False,
            specialites=[self.penal],
        )
        self.rabat = creer_avocat_detail(
            "rabat@example.ma",
            "Rabat Exemple",
            "Barreau de Rabat",
            specialites=[self.penal],
        )

    def test_carte_annuaire_cliquable_vers_fiche_detail(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            reverse("avocats:detail_avocat", args=[self.zahra.pk]),
        )
        self.assertContains(
            reponse,
            reverse("avocats:detail_avocat", args=[self.hamza.pk]),
        )

    def test_barreau_incoherent_masque_dans_annuaire(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertNotContains(reponse, "hajskievkl")
        self.assertContains(reponse, "Barreau non renseigné")

    def test_barreau_casablanca_affiche_dans_annuaire(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertContains(reponse, "Barreau Casablanca")

    def test_barreau_de_rabat_affiche_dans_annuaire(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertContains(reponse, "Barreau Rabat")

    def test_api_barreau_incoherent_masque(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        lignes = {l["nom_complet"]: l for l in reponse.json()["avocats"]}
        self.assertEqual(lignes["Hamza Test"]["barreau"], "")
        self.assertEqual(lignes["Zahra Bennis"]["barreau"], "Casablanca")

    def test_fiche_detail_affiche_nom_ville_barreau_specialites(self):
        reponse = self.client.get(
            reverse("avocats:detail_avocat", args=[self.zahra.pk])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Zahra Bennis")
        self.assertContains(reponse, "Casablanca")
        self.assertContains(reponse, "Barreau Casablanca")
        self.assertContains(reponse, "penal")
        self.assertContains(reponse, "Vérifié")

    def test_fiche_detail_sans_courriel_ni_telephone(self):
        reponse = self.client.get(
            reverse("avocats:detail_avocat", args=[self.zahra.pk])
        )
        self.assertNotContains(reponse, "zahra@example.ma")
        self.assertNotContains(reponse, "telephone")
        self.assertNotContains(reponse, "téléphone")

    def test_fiche_detail_barreau_incoherent_masque(self):
        reponse = self.client.get(
            reverse("avocats:detail_avocat", args=[self.hamza.pk])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "hajskievkl")
        self.assertContains(reponse, "Barreau non renseigné")

    def test_fiche_detail_avocat_non_listable_404(self):
        sans_specialite = creer_avocat_detail(
            "invisible@example.ma",
            "Invisible Test",
            "Casablanca",
            verifie=False,
        )
        reponse = self.client.get(
            reverse("avocats:detail_avocat", args=[sans_specialite.pk])
        )
        self.assertEqual(reponse.status_code, 404)
