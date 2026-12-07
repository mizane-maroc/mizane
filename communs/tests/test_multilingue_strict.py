"""Test multilingue strict : 100 pour cent de l'interface dans la
langue choisie, aucun mot laissé dans une autre langue.

Pages principales rendues avec ?langue=fr, en, ar, dar : statut 200,
dir rtl pour ar et dar, ltr pour fr et en, aucun marqueur darija en
mode fr, en ou ar, aucune chaîne d'interface française nouvelle
restée non traduite en mode en ou ar, persistance de la langue en
session après le premier choix.
"""
from django.test import TestCase
from django.urls import reverse

PAGES = [
    "parcours:accueil",
    "recherche:page_recherche",
    "mre:accueil",
    "tribunal:accueil",
    "calculateurs:index",
]

MARQUEURS_DARIJA = [
    "3ref 7e9ek",
    "9elleb daba",
    "Sme3",
    "Jarreb",
    "Moul l-kra",
    "Chno kay-gol",
    "Ana Citoyen",
    "Ana Avocat",
    "Ana MRE",
]

CHAINES_FRANCAISES = [
    "Questions sourcées BO",
    "Articles du Bulletin officiel",
    "Tribunaux géolocalisés",
    "Commission sur les avocats",
    "Urgence Droit (SOS Terrain)",
    "Trouver un avocat (0% commission)",
    "Espace MRE : tes droits au Maroc à distance",
    "Calculateurs juridiques marocains",
    "Carte judiciaire du Maroc",
    "Recherche juridique sourcée BO",
    "100% sourcé au Bulletin officiel",
]


class TestMultilingueStrict(TestCase):
    def test_pages_principales_quatre_langues(self):
        for nom in PAGES:
            url = reverse(nom)
            for langue in ("fr", "en", "ar", "dar"):
                reponse = self.client.get(url, {"langue": langue})
                self.assertEqual(
                    reponse.status_code, 200, f"{nom} langue={langue}"
                )
                html = reponse.content.decode("utf-8")
                if langue in ("ar", "dar"):
                    self.assertIn('dir="rtl"', html, f"{nom} {langue}")
                else:
                    self.assertIn('dir="ltr"', html, f"{nom} {langue}")
                self.assertIn(f'lang="{langue}"', html, f"{nom} {langue}")

    def test_aucun_marqueur_darija_hors_darija(self):
        url = reverse("parcours:accueil")
        for langue in ("fr", "en", "ar"):
            html = self.client.get(url, {"langue": langue}).content.decode(
                "utf-8"
            )
            for marqueur in MARQUEURS_DARIJA:
                self.assertNotIn(marqueur, html, f"{marqueur} en {langue}")

    def test_aucune_chaine_francaise_non_traduite(self):
        for nom in PAGES:
            url = reverse(nom)
            for langue in ("en", "ar", "dar"):
                html = self.client.get(url, {"langue": langue}).content.decode(
                    "utf-8"
                )
                for chaine in CHAINES_FRANCAISES:
                    self.assertNotIn(chaine, html, f"{chaine} en {langue}")

    def test_aucun_fragment_francais_accueil(self):
        import html as html_module
        import re

        def texte_visible(page):
            page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
            page = re.sub(r"<style.*?</style>", "", page, flags=re.S)
            page = re.sub(r"<[^>]+>", " ", page)
            return html_module.unescape(page)

        url = reverse("parcours:accueil")
        fragments_ar_dar = [
            "100 المجالs",
            "مجالs",
            "المستوىs",
            "0% commission",
            "délais",
            "libre",
            "abusif",
            "et héritage",
            "tous les",
            "Afficher tous les",
            "DH/an",
            "Accès complet",
            "calculateurs",
            "coffre-fort",
            "alertes et parcours",
            "Cabinet",
            "rédacteur d'actes",
            "entre confrères",
            "Centralise tes dossiers",
            "Mizane donne",
            "J ai compris",
            "Avocats (0%)",
            "100 Domaines",
        ]
        for langue in ("ar", "dar"):
            html = texte_visible(
                self.client.get(url, {"langue": langue}).content.decode(
                    "utf-8"
                )
            )
            for fragment in fragments_ar_dar:
                self.assertNotIn(fragment, html, f"{fragment} en {langue}")
        html_en = texte_visible(
            self.client.get(url, {"langue": "en"}).content.decode("utf-8")
        )
        for fragment in (
            "délais",
            "Cabinet",
            "Avocats",
            "Domaines",
            "tous les",
            "entre confrères",
            "abusif",
            "libre",
            "tryears",
            "Verifiedd",
            "rédacteur",
            "DH/an",
            "Mizane donne",
        ):
            self.assertNotIn(fragment, html_en, f"{fragment} en en")

    def test_persistance_session(self):
        url = reverse("parcours:accueil")
        self.client.get(url, {"langue": "ar"})
        html = self.client.get(url).content.decode("utf-8")
        self.assertIn('dir="rtl"', html)
        self.assertIn('lang="ar"', html)
