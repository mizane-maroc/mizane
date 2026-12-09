"""Tests du service H2 (vue dediee avocat MRE)."""
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings

from communs.constantes import PALIER_1, PALIER_2, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Specialite, Utilisateur
from dossiers.models import DossierF8, Passeport
from dossiers.services_h2 import obtenir_vue_avocat_mre_h2
from journal.models import JournalHorodate


class VueAvocatMreH2Tests(TestCase):
    def setUp(self):
        self.spec_mre, _ = Specialite.objects.get_or_create(nom="mre")
        self.spec_travail, _ = Specialite.objects.get_or_create(nom="travail")

        self.user_avocat_mre = Utilisateur.objects.create_user(
            email="avocat.mre.h2@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.avocat_mre = Avocat.objects.create(
            utilisateur=self.user_avocat_mre,
            nom_complet="Me Samira Benali",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )
        self.avocat_mre.specialites.add(self.spec_mre)

        self.user_citoyen_mre = Utilisateur.objects.create_user(
            email="citoyen.mre.h2@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen_mre = Citoyen.objects.create(
            utilisateur=self.user_citoyen_mre,
            nom_complet="Tariq Mansouri",
            telephone="+33600000011",
            ville="Lyon",
            pays_residence="France",
            est_mre=True,
        )

        self.dossier_mre = DossierF8.objects.create(
            citoyen=self.citoyen_mre,
            avocat=self.avocat_mre,
            titre="Succession et bien immobilier MRE",
            specialite=self.spec_mre,
            ville="Lyon",
            faits_resumes="Demande d'accompagnement MRE.",
            consentement=True,
        )
        self.passeport_transmis = Passeport.objects.create(
            citoyen=self.citoyen_mre,
            avocat=self.avocat_mre,
            personne_confiance_nom="Nadia Mansouri",
            personne_confiance_contact="+212600000022",
            inventaire_patrimoine=[{"reference": "Maison Tanger"}],
            statut=Passeport.STATUT_TRANSMIS,
        )

    def test_vue_avocat_mre_retourne_dossiers_et_passeports_avec_masquage_f8(self):
        vue = obtenir_vue_avocat_mre_h2(self.avocat_mre)

        self.assertEqual(len(vue["dossiers_f8"]), 1)
        self.assertEqual(
            vue["dossiers_f8"][0]["citoyen"]["nom_complet"],
            "Identite masquee avant acceptation",
        )
        self.assertEqual(
            vue["dossiers_f8"][0]["citoyen"]["telephone"],
            "Masque avant acceptation",
        )
        self.assertEqual(len(vue["passeports_mre"]), 1)
        self.assertEqual(
            vue["passeports_mre"][0]["id"], str(self.passeport_transmis.pk)
        )
        self.assertFalse(vue["depot_automatique"])
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_CONSULTATION_VUE_MRE,
                acteur=self.user_avocat_mre,
            ).exists()
        )

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_refus_avocat_sans_specialite_mre_ou_palier_1(self):
        user_non_mre = Utilisateur.objects.create_user(
            email="avocat.nonmre.h2@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        avocat_non_mre = Avocat.objects.create(
            utilisateur=user_non_mre,
            nom_complet="Me Rachid Fassi",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
        )
        avocat_non_mre.specialites.add(self.spec_travail)

        with self.assertRaises(PermissionDenied):
            obtenir_vue_avocat_mre_h2(avocat_non_mre)

        avocat_palier1 = Avocat.objects.create(
            utilisateur=Utilisateur.objects.create_user(
                email="avocat.p1.h2@mizane.ma",
                password="MotDePasseValide123!",
                role=ROLE_AVOCAT,
            ),
            nom_complet="Me Leila Kettani",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_1,
        )
        avocat_palier1.specialites.add(self.spec_mre)

        with self.assertRaises(PermissionDenied):
            obtenir_vue_avocat_mre_h2(avocat_palier1)

    def test_palier1_mre_accepte_en_acces_ouvert(self):
        """Decision Moulay 2026-12-08 : Gratuit = palier 3 le temps
        des tests ; un avocat palier 1 a la specialite mre accede a
        la vue MRE tant que l'acces ouvert est actif."""
        avocat_palier1 = Avocat.objects.create(
            utilisateur=Utilisateur.objects.create_user(
                email="avocat.p1.ouvert.h2@mizane.ma",
                password="MotDePasseValide123!",
                role=ROLE_AVOCAT,
            ),
            nom_complet="Me Leila Kettani",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_1,
        )
        avocat_palier1.specialites.add(self.spec_mre)
        vue = obtenir_vue_avocat_mre_h2(avocat_palier1)
        self.assertIn("dossiers_f8", vue)
