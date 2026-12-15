"""Tests de la reception MRE : la carte d'un dossier s'ouvre,
les actions Prendre en charge et Refuser fonctionnent, l'adresse
courriel du citoyen reste masquee avant acceptation (defaut
majeur du test avocat live du 8 decembre 2026)."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Avocat, Citoyen
from dossiers.models import DossierF8

Utilisateur = get_user_model()


def _creer_citoyen_mre(email):
    utilisateur = Utilisateur.objects.create_user(
        email=email, password="MotDePasse2026!", role="citoyen"
    )
    citoyen = Citoyen.objects.create(
        utilisateur=utilisateur,
        nom_complet="Citoyen MRE Test",
        telephone="0600000000",
        ville="Paris",
        pays_residence="France",
        est_mre=True,
    )
    return utilisateur, citoyen


def _creer_avocat(email, nom="Maitre Test"):
    utilisateur = Utilisateur.objects.create_user(
        email=email, password="MotDePasse2026!", role="avocat"
    )
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet=nom,
        ville="Casablanca",
        barreau="Casablanca",
        palier=1,
    )
    return utilisateur, avocat


class ReceptionMreTests(TestCase):
    def setUp(self):
        self.utilisateur_avocat, self.avocat = _creer_avocat(
            "avocat@test.ma"
        )
        _, self.autre_avocat = _creer_avocat(
            "autre@test.ma", nom="Autre Maitre"
        )
        _, self.citoyen = _creer_citoyen_mre("mre@test.ma")
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Mon passeport de preuves",
            faits_resumes="Faits de test MRE.",
            textes_applicables=["Loi 31-08, art. 1"],
            date_limite_acceptation=timezone.now() + timedelta(hours=72),
            consentement=True,
            consentement_date=timezone.now(),
        )
        self.url_liste = reverse("dossiers:page_reception_mre")
        self.url_detail = reverse(
            "dossiers:page_reception_mre_detail",
            kwargs={"dossier_id": self.dossier.pk},
        )

    def test_carte_cliquable_et_courriel_masque_dans_la_liste(self):
        self.client.force_login(self.utilisateur_avocat)
        reponse = self.client.get(self.url_liste)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mon passeport de preuves")
        self.assertContains(reponse, "Ouvrir le dossier")
        self.assertContains(reponse, "Prendre en charge")
        self.assertContains(reponse, self.url_detail)
        self.assertNotContains(reponse, "mre@test.ma")

    def test_un_autre_avocat_ne_voit_pas_le_dossier(self):
        autre_utilisateur = Utilisateur.objects.get(email="autre@test.ma")
        self.client.force_login(autre_utilisateur)
        reponse = self.client.get(self.url_liste)
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Mon passeport de preuves")
        reponse = self.client.get(self.url_detail)
        self.assertEqual(reponse.status_code, 404)

    def test_detail_masque_l_identite_avant_acceptation(self):
        self.client.force_login(self.utilisateur_avocat)
        reponse = self.client.get(self.url_detail)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Faits de test MRE.")
        self.assertContains(reponse, "Loi 31-08, art. 1")
        self.assertContains(reponse, "Identite masquee avant acceptation")
        self.assertNotContains(reponse, "Citoyen MRE Test")
        self.assertNotContains(reponse, "mre@test.ma")
        self.assertNotContains(reponse, "Écrire au citoyen")

    def test_prendre_en_charge_debloque_les_coordonnees(self):
        self.client.force_login(self.utilisateur_avocat)
        reponse = self.client.post(
            self.url_detail, {"action": "accepter"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "pris en charge")
        self.assertContains(reponse, "Citoyen MRE Test")
        self.assertContains(reponse, "mre@test.ma")
        self.assertContains(reponse, "Écrire au citoyen")
        self.assertNotContains(reponse, "mailto:")
        self.dossier.refresh_from_db()
        self.assertEqual(self.dossier.statut, "accepte")

    def test_prendre_en_charge_depuis_la_liste(self):
        self.client.force_login(self.utilisateur_avocat)
        reponse = self.client.post(
            self.url_liste,
            {"action": "accepter", "dossier_id": str(self.dossier.pk)},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "pris en charge")
        self.dossier.refresh_from_db()
        self.assertEqual(self.dossier.statut, "accepte")

    def test_refuser_libere_sans_penalite(self):
        self.client.force_login(self.utilisateur_avocat)
        reponse = self.client.post(self.url_detail, {"action": "refuser"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "sans penalite")
        self.dossier.refresh_from_db()
        self.assertEqual(self.dossier.statut, "libere")

    def test_accepter_le_dossier_d_un_autre_avocat_refuse(self):
        autre_utilisateur = Utilisateur.objects.get(email="autre@test.ma")
        self.client.force_login(autre_utilisateur)
        reponse = self.client.post(
            self.url_liste,
            {"action": "accepter", "dossier_id": str(self.dossier.pk)},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "non destine a ton compte")
        self.dossier.refresh_from_db()
        self.assertEqual(self.dossier.statut, "nouveau")
