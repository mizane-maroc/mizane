"""Tests annuaire et transmission citoyen vers avocat.

Cause du blocage du 8 decembre 2026 : l'annuaire ne listait
que les avocats verifies, aucun avocat n'etait verifie, et
aucune interface ne permettait de transmettre un dossier
pret a un avocat. La regle de verification reste celle du
cahier (critere 4.7.8) : en acces ouvert seulement, les
avocats a fiche complete mais non verifies sont listables,
marques comme tels.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Avocat, Specialite
from comptes.services_annuaire import avocats_listables
from dossiers.models_passeport_preuves import PasseportPreuves
from dossiers.services_passeport import (
    enregistrer_brouillon_passeport,
    marquer_passeport_pret,
    transmettre_passeport_a_avocat,
)
from dossiers.services_passeport_preuves import (
    creer_passeport_preuves,
    enregistrer_fait_chronologique,
    verser_vers_dossier_f8,
)
from dossiers.tests.test_lot6_vues_passeport import creer_citoyen
from journal.models import Notification

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


def creer_avocat(
    email, nom="Avocat Test", verifie=False, palier=1, specialites=()
):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet=nom,
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=verifie,
    )
    for specialite in specialites:
        avocat.specialites.add(specialite)
    return avocat


class FicheCompleteTests(TestCase):
    def setUp(self):
        self.specialite = Specialite.objects.create(nom="penal")

    def test_fiche_complete_exige_specialite(self):
        avocat = creer_avocat("a@example.ma", "Sans Specialite")
        self.assertFalse(avocat.fiche_complete())
        avocat.specialites.add(self.specialite)
        self.assertTrue(avocat.fiche_complete())

    def test_fiche_incomplete_sans_barreau(self):
        avocat = creer_avocat("b@example.ma", "Sans Barreau")
        avocat.specialites.add(self.specialite)
        avocat.barreau = ""
        avocat.save()
        self.assertFalse(avocat.fiche_complete())


class AnnuaireListableTests(TestCase):
    def setUp(self):
        self.specialite = Specialite.objects.create(nom="penal")
        self.verifie = creer_avocat(
            "verifie@example.ma",
            "Verifie Bennis",
            verifie=True,
            specialites=[self.specialite],
        )
        self.complet = creer_avocat(
            "complet@example.ma",
            "Complet Alaoui",
            verifie=False,
            specialites=[self.specialite],
        )
        self.incomplet = creer_avocat(
            "incomplet@example.ma", "Incomplet Mansouri", verifie=False
        )

    def test_verifie_et_complet_listables_en_acces_ouvert(self):
        noms = [a.nom_complet for a in avocats_listables()]
        self.assertIn("Verifie Bennis", noms)
        self.assertIn("Complet Alaoui", noms)
        self.assertNotIn("Incomplet Mansouri", noms)

    def test_tri_alphabetique_fixe(self):
        noms = [a.nom_complet for a in avocats_listables()]
        self.assertEqual(noms, sorted(noms))

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_acces_ferme_seuls_les_verifies(self):
        noms = [a.nom_complet for a in avocats_listables()]
        self.assertEqual(noms, ["Verifie Bennis"])

    def test_api_marque_le_mode_test(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        lignes = {l["nom_complet"]: l for l in reponse.json()["avocats"]}
        self.assertTrue(lignes["Verifie Bennis"]["verifie"])
        self.assertFalse(lignes["Verifie Bennis"]["mode_test"])
        self.assertFalse(lignes["Complet Alaoui"]["verifie"])
        self.assertTrue(lignes["Complet Alaoui"]["mode_test"])
        self.assertNotIn("Incomplet Mansouri", lignes)

    def test_page_affiche_le_badge_test_et_le_bouton_transmettre(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertContains(reponse, "Complet Alaoui")
        self.assertContains(reponse, "Non vérifié (test)")
        self.assertNotContains(reponse, "Incomplet Mansouri")

    def test_page_vide_explique_la_condition_en_acces_ouvert(self):
        Avocat.objects.all().delete()
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertContains(reponse, "Aucun avocat partenaire")
        self.assertContains(reponse, "compléter sa fiche")


class TransmissionPasseportFamilialTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.avocat_p1 = creer_avocat("p1@example.ma", palier=1)

    def _pret(self):
        enregistrer_brouillon_passeport(
            self.citoyen,
            personne_confiance_nom="Fatima",
            inventaire_patrimoine="Maison",
        )
        return marquer_passeport_pret(self.citoyen)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_palier_1_refuse_hors_acces_ouvert(self):
        self._pret()
        resultat = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p1, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "REFUSE")

    def test_palier_1_accepte_en_acces_ouvert(self):
        self._pret()
        resultat = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p1, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "transmis")


class TransmissionPasseportPreuvesPageTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.client.force_login(self.citoyen.utilisateur)
        self.url = reverse("dossiers:page_passeport_preuves")
        self.specialite = Specialite.objects.create(nom="penal")
        self.avocat = creer_avocat(
            "complet@example.ma",
            "Complet Alaoui",
            verifie=False,
            palier=1,
            specialites=[self.specialite],
        )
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

    def test_page_propose_l_avocat_listable(self):
        reponse = self.client.get(
            self.url, {"passeport": self.passeport.pk}
        )
        self.assertContains(reponse, "Dossier prêt")
        self.assertContains(reponse, "Complet Alaoui")
        self.assertContains(reponse, "Transmettre le dossier")

    def test_transmettre_aboutit_et_notifie(self):
        reponse = self.client.post(
            self.url,
            {
                "action": "transmettre",
                "passeport_id": str(self.passeport.pk),
                "avocat_id": str(self.avocat.pk),
                "consentement": "oui",
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Dossier transmis")
        self.passeport.refresh_from_db()
        self.assertEqual(
            self.passeport.statut, PasseportPreuves.STATUT_TRANSMIS
        )
        self.assertEqual(
            self.passeport.dossier_f8.avocat, self.avocat
        )
        self.assertTrue(
            Notification.objects.filter(
                utilisateur=self.avocat.utilisateur,
                type_notification=Notification.TYPE_NOUVEAU_DOSSIER_F8,
            ).exists()
        )

    def test_transmettre_sans_consentement_refuse(self):
        reponse = self.client.post(
            self.url,
            {
                "action": "transmettre",
                "passeport_id": str(self.passeport.pk),
                "avocat_id": str(self.avocat.pk),
            },
            follow=True,
        )
        self.assertContains(reponse, "consentement explicite")
        self.passeport.refresh_from_db()
        self.assertNotEqual(
            self.passeport.statut, PasseportPreuves.STATUT_TRANSMIS
        )

    def test_transmettre_a_un_avocat_non_listable_refuse(self):
        incomplet = creer_avocat("incomplet@example.ma", "Incomplet")
        reponse = self.client.post(
            self.url,
            {
                "action": "transmettre",
                "passeport_id": str(self.passeport.pk),
                "avocat_id": str(incomplet.pk),
                "consentement": "oui",
            },
            follow=True,
        )
        self.assertContains(reponse, "Avocat introuvable")
        self.passeport.refresh_from_db()
        self.assertNotEqual(
            self.passeport.statut, PasseportPreuves.STATUT_TRANSMIS
        )

    def test_mon_compte_citoyen_propose_la_transmission(self):
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertContains(reponse, "Transmettre ton dossier prêt")
        self.assertContains(reponse, "Complet Alaoui")
        self.assertContains(reponse, "Transmettre à cet avocat")
