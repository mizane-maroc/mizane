"""Tests du service H5 (radar de delais croises, couleurs F4, feries et .ics)."""
from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from alertes.services import (
    COULEUR_ORANGE,
    COULEUR_ROUGE,
    NOTE_FETES_RELIGIEUSES,
)
from alertes.services_h5 import (
    construire_radar_delais_croises_h5,
    exporter_radar_ics_h5,
)
from calculateurs.services import DELAI_MISE_EN_DEMEURE
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import JourFerie
from dossiers.models import AlerteDelai, DossierF8


class RadarDelaisCroisesH5Tests(TestCase):
    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.h5@mizane.ma",
            password="MotDePasseValide123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Mehdi Alaoui",
            est_mre=True,
        )
        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.h5@mizane.ma",
            password="MotDePasseValide123!",
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Me Nadia Berrada",
            ville="Rabat",
            barreau="Rabat",
            palier=2,
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat,
            titre="Dossier foncier et sejour MRE",
            faits_resumes="Verification des delais et calendrier.",
            consentement=True,
        )

    def test_radar_croise_couleurs_f4_feries_sejour_et_export_ics(self):
        maintenant = timezone.now()
        JourFerie.objects.get_or_create(
            date=date(2027, 1, 11),
            defaults={"libelle": "Manifeste de l'Independance", "annee": 2027},
        )
        AlerteDelai.objects.create(
            avocat=self.avocat,
            dossier=self.dossier,
            libelle="Depot piece urgente",
            date_limite=maintenant + timedelta(hours=20),
        )
        AlerteDelai.objects.create(
            avocat=self.avocat,
            dossier=self.dossier,
            libelle="Audience preparatoire",
            date_limite=maintenant + timedelta(days=5),
        )

        radar = construire_radar_delais_croises_h5(
            dossier=self.dossier,
            fenetre_sejour_mre={
                "debut": date(2027, 1, 8),
                "fin": date(2027, 1, 15),
                "libelle": "Sejour famille au Maroc",
            },
            delais_catalogue=[
                {
                    "delai_id": DELAI_MISE_EN_DEMEURE,
                    "date_depart": date(2026, 12, 12),
                }
            ],
            maintenant=maintenant,
        )

        couleurs = [e["couleur_f4"] for e in radar["frise_chronologique"]]
        self.assertIn(COULEUR_ROUGE, couleurs)
        self.assertIn(COULEUR_ORANGE, couleurs)
        self.assertEqual(
            radar["note_fetes_religieuses"], NOTE_FETES_RELIGIEUSES
        )
        self.assertTrue(
            any(
                jf["date"] == "2027-01-11"
                for jf in radar["jours_feries_maroc"]
            )
        )

        ics = exporter_radar_ics_h5(radar)
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("BEGIN:VEVENT", ics)
        self.assertIn("Sejour famille au Maroc", ics)
        self.assertIn("END:VCALENDAR", ics)
