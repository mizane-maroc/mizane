"""Formule Gratuit = toutes les fonctionnalites du palier 3, le temps des tests.

Decision Moulay 2026-12-08 : la formule Gratuit (temporaire, le temps
des tests) a TOUTES les fonctionnalites du palier 3. Un compte Gratuit
avocat est un palier 1 avec le drapeau formule_gratuite ; en acces
ouvert, il doit donc acceder a tout ce que le tableau promet (cockpit,
outils, reception, analytics, exports). Hors acces ouvert, Gratuit
redevient le contenu du palier 1 (cahier).
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from communs.constantes import PALIER_1, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Specialite, Utilisateur
from dossiers.services_h2 import obtenir_vue_avocat_mre_h2
from dossiers.services_palier3 import construire_analytics_marche_palier3
from dossiers.services_passerelle_succession_c3 import (
    preparer_dossier_succession_passeport,
)


class GratuitPalier3TestCase(TestCase):
    def setUp(self):
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.gratuit@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.user_avocat.formule_gratuite = True
        self.user_avocat.save(update_fields=["formule_gratuite"])
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Avocat Gratuit",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_1,
            justificatif_barreau_verifie=False,
        )
        self.spec_mre, _ = Specialite.objects.get_or_create(nom="mre")
        self.avocat.specialites.add(self.spec_mre)
        self.client.force_login(self.user_avocat)

    def _colonne_gratuit(self, reponse):
        lignes = reponse.context["lignes_comparatif"]
        self.assertEqual(len(lignes), 8)
        return [ligne["inclus"][0] for ligne in lignes]

    def test_tableau_gratuit_toutes_coches_en_acces_ouvert(self):
        reponse = self.client.get(reverse("parcours:abonnement") + "?role=avocat")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Gratuit")
        self.assertEqual(self._colonne_gratuit(reponse), [True] * 8)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_tableau_gratuit_redevient_palier1_hors_acces_ouvert(self):
        reponse = self.client.get(reverse("parcours:abonnement") + "?role=avocat")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            self._colonne_gratuit(reponse),
            [True, True, True, False, False, False, False, False],
        )

    def test_compte_gratuit_accede_a_tout_en_acces_ouvert(self):
        for nom_url in (
            "dossiers:page_cockpit_avocat_f3",
            "dossiers:page_reception_mre",
            "dossiers:page_controleur_avocat",
            "corpus:page_redacteur",
            "communaute:page_traducteur_f1",
            "communaute:page_bourse",
        ):
            reponse = self.client.get(reverse(nom_url))
            self.assertEqual(
                reponse.status_code, 200, f"{nom_url} refuse a un compte Gratuit"
            )
        reponse = self.client.get(reverse("dossiers:export_dossiers_palier3"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(b"dossier;statut;ville;specialite;date_envoi", reponse.content)
        reponse = self.client.get(reverse("dossiers:export_calendrier_palier3"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(b"BEGIN:VCALENDAR", reponse.content)
        resultat = construire_analytics_marche_palier3(self.avocat)
        self.assertIn("analytics", resultat)
        vue_mre = obtenir_vue_avocat_mre_h2(self.avocat)
        self.assertIn("dossiers_f8", vue_mre)

    def test_compte_gratuit_recoit_un_dossier_succession_en_acces_ouvert(self):
        user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.gratuit@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        profil_citoyen = Citoyen.objects.create(
            utilisateur=user_citoyen, nom_complet="Citoyen Gratuit", est_mre=True
        )
        passeport = preparer_dossier_succession_passeport(
            citoyen=profil_citoyen,
            hypotheses_ou_calcul={
                "epouse_survivante": True,
                "pere_vivant": False,
                "mere_vivante": True,
                "nb_fils": 1,
                "nb_filles": 1,
            },
            avocat_cible=self.avocat,
            marquer_pret=True,
            transmettre_maintenant=True,
        )
        self.assertEqual(passeport.avocat, self.avocat)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_compte_gratuit_refuse_hors_acces_ouvert(self):
        reponse = self.client.get(reverse("dossiers:export_dossiers_palier3"))
        self.assertEqual(reponse.status_code, 403)
        reponse = self.client.get(reverse("dossiers:export_calendrier_palier3"))
        self.assertEqual(reponse.status_code, 403)
        with self.assertRaises(PermissionDenied):
            obtenir_vue_avocat_mre_h2(self.avocat)
        with self.assertRaises(ValidationError):
            preparer_dossier_succession_passeport(
                citoyen=Citoyen.objects.create(
                    utilisateur=Utilisateur.objects.create_user(
                        email="citoyen.gratuit.ferme@example.com",
                        password="MotDePasseTest123!",
                        role=ROLE_CITOYEN,
                    ),
                    nom_complet="Citoyen Ferme",
                    est_mre=True,
                ),
                hypotheses_ou_calcul={
                    "epouse_survivante": True,
                    "pere_vivant": False,
                    "mere_vivante": True,
                    "nb_fils": 1,
                    "nb_filles": 1,
                },
                avocat_cible=self.avocat,
                marquer_pret=True,
                transmettre_maintenant=True,
            )
