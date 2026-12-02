"""Tests de la commande charger_jours_feries (lot 2, F4).

La commande alimente corpus.JourFerie avec exactement les 9 jours
feries fixes de la spec. Aucune fete religieuse n'est chargee.
"""
from datetime import date

from django.core.management import call_command
from django.test import TestCase

from corpus.models import JourFerie


class TestChargerJoursFeries(TestCase):
    def test_charge_exactement_9_jours_fixes(self):
        call_command("charger_jours_feries", annee=2027)
        jours = JourFerie.objects.filter(annee=2027).order_by("date")
        self.assertEqual(jours.count(), 9)
        self.assertEqual(
            [jour.date for jour in jours],
            [
                date(2027, 1, 1),
                date(2027, 1, 11),
                date(2027, 5, 1),
                date(2027, 7, 30),
                date(2027, 8, 14),
                date(2027, 8, 20),
                date(2027, 8, 21),
                date(2027, 11, 6),
                date(2027, 11, 18),
            ],
        )

    def test_tous_les_jours_sont_de_type_fixe(self):
        call_command("charger_jours_feries", annee=2027)
        self.assertEqual(
            JourFerie.objects.filter(annee=2027)
            .exclude(type_jour="fixe")
            .count(),
            0,
        )

    def test_commande_idempotente(self):
        call_command("charger_jours_feries", annee=2027)
        call_command("charger_jours_feries", annee=2027)
        self.assertEqual(JourFerie.objects.filter(annee=2027).count(), 9)

    def test_annees_independantes(self):
        call_command("charger_jours_feries", annee=2026)
        call_command("charger_jours_feries", annee=2027)
        self.assertEqual(JourFerie.objects.count(), 18)
