"""Tests du point I4 (page cockpit avocat F3, lot I)."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from communs.constantes import (
    DOSSIER_ACCEPTE,
    DOSSIER_NOUVEAU,
    PALIER_2,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from comptes.models import Avocat, Citoyen, Utilisateur
from dossiers.models import AlerteDelai, DossierF8


class TestPageCockpitAvocatF3I4(TestCase):
    """Verifie la protection d'acces, le tri par urgence et le masquage citoyen avant acceptation."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.i4@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Khadija Tazi",
            ville="Rabat",
        )

        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.i4@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Driss Benjelloun",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
        )

        maintenant = timezone.now()
        AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Alerte I4 normale (+10j)",
            date_limite=maintenant + timedelta(days=10),
            statut=AlerteDelai.STATUT_ACTIVE,
        )
        AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Alerte I4 rouge (moins de 48h)",
            date_limite=maintenant + timedelta(hours=12),
            statut=AlerteDelai.STATUT_ACTIVE,
        )

        DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier I4 en attente",
            ville="Rabat",
            faits_resumes="Faits non acceptes",
            statut=DOSSIER_NOUVEAU,
            consentement=True,
            date_limite_acceptation=maintenant + timedelta(hours=24),
        )
        DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier I4 accepte",
            ville="Rabat",
            faits_resumes="Faits acceptes",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
            date_limite_acceptation=maintenant + timedelta(days=5),
        )
        self.url = reverse("dossiers:page_cockpit_avocat_f3")

    def test_acces_refuse_anonyme_et_citoyen(self):
        # Lot 1 (2026-12-07) : l'anonyme est redirige vers la
        # connexion, avec retour vers le cockpit, au lieu d'un
        # 401 brut. Le citoyen connecte reste en 403.
        rep_anon = self.client.get(self.url)
        self.assertEqual(rep_anon.status_code, 302)
        self.assertIn("/comptes/se-connecter/", rep_anon["Location"])
        self.assertIn("next=/dossiers/cockpit-avocat/", rep_anon["Location"])

        self.client.force_login(self.user_citoyen)
        rep_citoyen = self.client.get(self.url)
        self.assertEqual(rep_citoyen.status_code, 403)

    def test_cockpit_avocat_affiche_tri_et_masque_identite_avant_acceptation(self):
        self.client.force_login(self.user_avocat)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Alerte I4 rouge (moins de 48h)")
        self.assertContains(reponse, "Identite masquee avant acceptation")
        self.assertContains(reponse, "Khadija Tazi")

    def test_cockpit_affiche_palier_et_sections_par_palier(self):
        """Lot 5 (test avocat live 2026-12-08) : le cockpit marque
        le palier du compte et le palier de chaque section."""
        self.client.force_login(self.user_avocat)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Votre palier : 2")
        self.assertContains(reponse, "Cockpit et outils")
        self.assertContains(reponse, "Bourse : palier 1")
        self.assertContains(reponse, "Analytics et exports : palier 3")
        self.assertContains(reponse, "Palier 2")

    def test_etiquettes_palier_alignees_sur_l_acces_ouvert(self):
        """Defaut 6 (test avocat live 2026-12-08) : un avocat
        Palier 1 voyait des etiquettes "Palier 2" sur des sections
        qu'il pouvait ouvrir en acces ouvert. En acces ouvert,
        l'etiquette dit que la section est ouverte a tous les
        paliers ; hors acces ouvert, elle dit le palier requis."""
        from django.test import override_settings

        from communs.constantes import PALIER_1

        avocat_palier1 = Utilisateur.objects.create_user(
            email="avocat.palier1.i4@example.com",
            password="MotDePasse2026!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=avocat_palier1,
            nom_complet="Palier Un",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_1,
        )
        self.client.force_login(avocat_palier1)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Palier 2 · accès ouvert")
        self.assertContains(reponse, "quel que soit le palier")
        with override_settings(MIZANE_ACCES_OUVERT=False):
            reponse_ferme = self.client.get(self.url)
            self.assertEqual(reponse_ferme.status_code, 200)
            self.assertNotContains(reponse_ferme, "accès ouvert")
