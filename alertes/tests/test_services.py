"""Tests des services deterministes F4 (lot 2).

Criteres couverts : 4.3-2 (delai a 24h = rouge), 4.3-3 (delai a
5 jours = orange), 4.3-4 (date limite tombant un 1er janvier,
report au premier jour ouvrable suivant, mention affichee),
4.3-5 (fetes religieuses jamais codees en dur, note affichee).
Aucune donnee juridique inventee : les dates de test sont des
dates de test, les jours feries sont crees en base par le test.
"""
from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from alertes import services
from corpus.models import JourFerie


class TestCouleurDelai(TestCase):
    """Critere 4.3-2 (24h = rouge) et 4.3-3 (5 jours = orange)."""

    def test_delai_a_24h_rouge(self):
        limite = timezone.now() + timedelta(hours=24)
        self.assertEqual(
            services.couleur_delai(limite), services.COULEUR_ROUGE
        )

    def test_delai_a_5_jours_orange(self):
        limite = timezone.now() + timedelta(days=5)
        self.assertEqual(
            services.couleur_delai(limite), services.COULEUR_ORANGE
        )

    def test_delai_a_7_jours_orange(self):
        limite = timezone.now() + timedelta(days=7)
        self.assertEqual(
            services.couleur_delai(limite), services.COULEUR_ORANGE
        )

    def test_delai_a_8_jours_normal(self):
        limite = timezone.now() + timedelta(days=8)
        self.assertEqual(
            services.couleur_delai(limite), services.COULEUR_NORMALE
        )

    def test_delai_depasse(self):
        limite = timezone.now() - timedelta(hours=1)
        self.assertEqual(
            services.couleur_delai(limite), services.COULEUR_DEPASSEE
        )

    def test_delai_a_48h_orange(self):
        # Fenetre tranchee le 18 novembre 2026 (decision Lot 1
        # n. 10) : a 48h exactement, le delai n'est plus rouge,
        # il est orange. L'instant de reference est fige pour
        # que le test ne depende pas de l'horloge.
        maintenant = timezone.now()
        limite = maintenant + timedelta(hours=48)
        self.assertEqual(
            services.couleur_delai(limite, maintenant),
            services.COULEUR_ORANGE,
        )

    def test_delai_a_3_jours_orange(self):
        # Le creneau 48h-3 jours, autrefois "a confirmer", est
        # orange depuis la decision du 18 novembre 2026.
        maintenant = timezone.now()
        limite = maintenant + timedelta(days=3)
        self.assertEqual(
            services.couleur_delai(limite, maintenant),
            services.COULEUR_ORANGE,
        )
        self.assertIn(
            "48h",
            services.LIBELLES_COULEUR[services.COULEUR_ORANGE],
        )

    def test_plus_de_code_a_confirmer(self):
        # L'etat "a confirmer" est supprime : plus aucun delai
        # ne le renvoie, la fenetre est couverte sans trou.
        self.assertNotIn("a_confirmer", services.COULEURS)
        self.assertNotIn(
            "a_confirmer", services.LIBELLES_COULEUR
        )


class TestReportJoursFeries(TestCase):
    """Critere 4.3-4 : report au premier jour ouvrable suivant."""

    def test_date_limite_1er_janvier_reportee_au_2_janvier(self):
        # 1er janvier 2026 : jeudi. Report au vendredi 2 janvier.
        JourFerie.objects.create(
            date=date(2026, 1, 1),
            libelle="1er janvier",
            type_jour="fixe",
            annee=2026,
        )
        saisie, retenue, reporte, mention = (
            services.resoudre_date_limite(date(2026, 1, 1))
        )
        self.assertEqual(saisie, date(2026, 1, 1))
        self.assertEqual(retenue, date(2026, 1, 2))
        self.assertTrue(reporte)
        self.assertIn("1er janvier", mention)
        self.assertIn("2 janvier 2026", mention)
        self.assertIn("premier jour ouvrable", mention)

    def test_date_limite_1er_janvier_2027_reportee_au_lundi(self):
        # 1er janvier 2027 : vendredi, suivi d'un week-end.
        # Premier jour ouvrable suivant : lundi 4 janvier 2027.
        JourFerie.objects.create(
            date=date(2027, 1, 1),
            libelle="1er janvier",
            type_jour="fixe",
            annee=2027,
        )
        _, retenue, reporte, mention = services.resoudre_date_limite(
            date(2027, 1, 1)
        )
        self.assertEqual(retenue, date(2027, 1, 4))
        self.assertTrue(reporte)
        self.assertIn("4 janvier 2027", mention)

    def test_date_limite_samedi_reportee_au_lundi(self):
        # Samedi 21 novembre 2026 : report au lundi 23 novembre.
        self.assertEqual(date(2026, 11, 21).weekday(), 5)
        _, retenue, reporte, mention = services.resoudre_date_limite(
            date(2026, 11, 21)
        )
        self.assertEqual(retenue, date(2026, 11, 23))
        self.assertTrue(reporte)
        self.assertIn("samedi", mention)

    def test_date_limite_jour_ouvrable_sans_report(self):
        _, retenue, reporte, mention = services.resoudre_date_limite(
            date(2026, 11, 18)
        )
        self.assertEqual(retenue, date(2026, 11, 18))
        self.assertFalse(reporte)
        self.assertIsNone(mention)

    def test_calculer_date_limite_depart_plus_duree(self):
        # Depart mercredi 18 novembre 2026, duree 5 jours :
        # 23 novembre 2026 (lundi), aucun report.
        calculee, retenue, reporte, mention = (
            services.calculer_date_limite(date(2026, 11, 18), 5)
        )
        self.assertEqual(calculee, date(2026, 11, 23))
        self.assertEqual(retenue, date(2026, 11, 23))
        self.assertFalse(reporte)
        self.assertIsNone(mention)

    def test_calculer_date_limite_avec_report(self):
        # Depart 27 decembre 2026, duree 5 jours : 1er janvier 2027.
        JourFerie.objects.create(
            date=date(2027, 1, 1),
            libelle="1er janvier",
            type_jour="fixe",
            annee=2027,
        )
        calculee, retenue, reporte, mention = (
            services.calculer_date_limite(date(2026, 12, 27), 5)
        )
        self.assertEqual(calculee, date(2027, 1, 1))
        self.assertEqual(retenue, date(2027, 1, 4))
        self.assertTrue(reporte)


class TestTextesExacts(TestCase):
    """Textes exacts exiges par le cahier (4.3-5, avertissement)."""

    def test_avertissement_exact(self):
        self.assertEqual(
            services.AVERTISSEMENT,
            "information juridique générale, "
            "ne remplace pas la consultation d'un avocat",
        )

    def test_note_fetes_religieuses_exacte(self):
        self.assertEqual(
            services.NOTE_FETES_RELIGIEUSES,
            "Les fêtes religieuses dépendent du calendrier lunaire : "
            "dates à confirmer chaque année.",
        )

    def test_liste_jours_feries_fixes_exacte(self):
        # Exactement les 9 jours de la spec, aucun autre.
        self.assertEqual(len(services.JOURS_FERIES_FIXES), 9)
        jours = {(mois, jour) for mois, jour, _ in services.JOURS_FERIES_FIXES}
        self.assertEqual(
            jours,
            {
                (1, 1),
                (1, 11),
                (5, 1),
                (7, 30),
                (8, 14),
                (8, 20),
                (8, 21),
                (11, 6),
                (11, 18),
            },
        )

    def test_delai_restant_texte(self):
        maintenant = timezone.now()
        self.assertEqual(
            services.delai_restant_texte(
                maintenant + timedelta(days=5), maintenant
            ),
            "5 jours",
        )
        self.assertEqual(
            services.delai_restant_texte(
                maintenant - timedelta(hours=1), maintenant
            ),
            "delai depasse",
        )

    def test_formater_date_fr(self):
        self.assertEqual(
            services.formater_date_fr(date(2027, 1, 4)),
            "4 janvier 2027",
        )
