"""Tests du modele DetailDelai (lot 2, F4)."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from alertes.models import DetailDelai
from comptes.models import Avocat
from dossiers.models import AlerteDelai

Utilisateur = get_user_model()


def _creer_avocat(email="avocat-test@exemple.ma"):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password("MotDePasseSolide2026!")
    utilisateur.save()
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=1,
    )


class TestDetailDelai(TestCase):
    def test_creation_detail_lie_a_une_alerte(self):
        avocat = _creer_avocat()
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai de test",
            date_limite=timezone.now() + timezone.timedelta(days=5),
        )
        detail = DetailDelai.objects.create(
            alerte=alerte,
            type_delai="recours de test",
            date_depart=None,
            duree_jours=None,
            date_limite_saisie=None,
            reporte=False,
            mention_report="",
        )
        self.assertEqual(detail.alerte, alerte)
        self.assertEqual(alerte.detail, detail)
        self.assertEqual(str(detail), "Detail de Delai de test (recours de test)")
        self.assertIn("type_delai", DetailDelai.DONNEES_PERSONNELLES)

    def test_suppression_alerte_supprime_le_detail(self):
        avocat = _creer_avocat()
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai de test",
            date_limite=timezone.now() + timezone.timedelta(days=5),
        )
        DetailDelai.objects.create(
            alerte=alerte, type_delai="reponse de test"
        )
        alerte.delete()
        self.assertEqual(DetailDelai.objects.count(), 0)
