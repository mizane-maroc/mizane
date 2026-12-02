"""Tests du point F3 (cockpit avocat trie par urgence, lot F, P2)."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.test import TestCase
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
from dossiers.services_cockpit_avocat_f3 import construire_cockpit_avocat_f3


class TestCockpitAvocatF3(TestCase):
    """Verifie le tri par urgence F4/AlerteDelai, le masquage citoyen avant acceptation et l'acces."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.f3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Samira El Fassi",
            telephone="+212600000001",
            ville="Rabat",
        )

        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.f3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Mehdi Berrada",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
        )

        maintenant = timezone.now()
        self.alerte_normale = AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Alerte normale (+10j)",
            date_limite=maintenant + timedelta(days=10),
            statut=AlerteDelai.STATUT_ACTIVE,
        )
        self.alerte_rouge = AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Alerte rouge (<48h)",
            date_limite=maintenant + timedelta(hours=12),
            statut=AlerteDelai.STATUT_ACTIVE,
        )
        self.alerte_orange = AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Alerte orange (4j)",
            date_limite=maintenant + timedelta(days=4),
            statut=AlerteDelai.STATUT_ACTIVE,
        )

        self.dossier_non_accepte = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier en attente",
            ville="Rabat",
            faits_resumes="Faits en attente d'acceptation",
            statut=DOSSIER_NOUVEAU,
            consentement=True,
            date_limite_acceptation=maintenant + timedelta(hours=20),
        )
        self.dossier_accepte = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier accepte",
            ville="Rabat",
            faits_resumes="Faits acceptes",
            statut=DOSSIER_ACCEPTE,
            consentement=True,
            date_limite_acceptation=maintenant + timedelta(days=5),
        )

    def test_tri_urgence_et_masquage_identite_avant_acceptation(self):
        cockpit = construire_cockpit_avocat_f3(self.user_avocat)
        libelles_alertes = [a["libelle"] for a in cockpit["alertes_f4"]]
        self.assertEqual(
            libelles_alertes,
            [
                "Alerte rouge (<48h)",
                "Alerte orange (4j)",
                "Alerte normale (+10j)",
            ],
        )

        titres_dossiers = [d["dossier"]["titre"] for d in cockpit["dossiers_f8"]]
        self.assertEqual(
            titres_dossiers,
            ["Dossier en attente", "Dossier accepte"],
        )

        dossier_attente = cockpit["dossiers_f8"][0]["dossier"]
        self.assertEqual(
            dossier_attente["citoyen"]["nom_complet"],
            "Identite masquee avant acceptation",
        )

        dossier_ok = cockpit["dossiers_f8"][1]["dossier"]
        self.assertEqual(
            dossier_ok["citoyen"]["nom_complet"],
            "Samira El Fassi",
        )

    def test_refus_acces_non_avocat(self):
        with self.assertRaises(PermissionDenied):
            construire_cockpit_avocat_f3(self.user_citoyen)
