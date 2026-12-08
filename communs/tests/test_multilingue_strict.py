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

    def test_badge_hero_traduit_entier(self):
        # Badge hero « 100% sourcé au Bulletin officiel (sgg.gov.ma)
        # | Zéro IA inventée » : la protection des liens masquait
        # (sgg.gov.ma avant le passage du dictionnaire, donc seule
        # « Bulletin officiel » était traduite en ar/dar/en et le
        # reste du badge restait en français. Le badge doit être
        # entier dans la langue choisie, dans les 4 langues.
        badges = {
            "fr": "100% sourcé au Bulletin officiel (sgg.gov.ma)"
            " | Zéro IA inventée",
            "ar": "100% موثق من الجريدة الرسمية (sgg.gov.ma)"
            " | صفر ذكاء اصطناعي مختلق",
            "dar": "100% موثق من الجريدة الرسمية (sgg.gov.ma)"
            " | صفر ذكاء اصطناعي مختلق",
            "en": "100% sourced from the Official Bulletin (sgg.gov.ma)"
            " | Zero invented AI",
        }
        url = reverse("parcours:accueil")
        for langue, badge in badges.items():
            html = self.client.get(url, {"langue": langue}).content.decode(
                "utf-8"
            )
            self.assertIn(badge, html, f"badge en {langue}")
        for langue in ("ar", "dar", "en"):
            html = self.client.get(url, {"langue": langue}).content.decode(
                "utf-8"
            )
            self.assertNotIn("100% sourcé au", html, f"badge en {langue}")
            self.assertNotIn("Zéro IA inventée", html, f"badge en {langue}")

    def test_persistance_session(self):
        url = reverse("parcours:accueil")
        self.client.get(url, {"langue": "ar"})
        html = self.client.get(url).content.decode("utf-8")
        self.assertIn('dir="rtl"', html)
        self.assertIn('lang="ar"', html)


# Lot 2 (2026-12-07), langues 100 pour cent : les pages et formulaires
# corriges par le lot rendent en 4 langues sans fragment francais,
# les titres et points de la question 1 sont traduits, les fiches SOS
# sont localisees, et le nom d'appareil suit la langue.
from comptes.services_securite import nom_appareil_lisible
from communaute.donnees_sos import (
    avertissement_sos,
    bandeau_urgence,
    fiche_sos_localisee,
    lister_situations_crise,
)
from corpus.models import Domaine, QuestionVerifiee

PAGES_LOT2 = [
    "calculateurs:indemnite",
    "calculateurs:delais",
    "comptes:page_inscription",
    "parcours:abonnement",
    "parcours:page_domaines",
    "corpus:page_modeles",
    "communaute:page_sos",
    "communaute:page_crise",
    "corpus:page_bibliotheque",
    "avocats:page_avocats",
    "comptes:page_connexion",
    "parcours:accueil",
]

FRAGMENTS_LOT2 = [
    "Salaire mensuel moyen",
    "Ancienneté",
    "Délégué des salariés",
    "Catégorie (pour le préavis)",
    "Mise en demeure",
    "Sécurité de mon compte",
    "Codes de récupération",
    "Sessions actives",
    "Révoquer",
    "Droit de la famille",
    "Droit pénal",
    "Migration assistée",
    "Transcription candidate",
    "Note vocale darija",
    "Contrôle d'identité ou garde à vue",
    "Licenciement sur-le-champ",
    "Expulsion du logement",
    "Accident de la circulation",
    "Passage d'un commissaire de justice",
    "Had l'ma3loumat kat3tik",
]


class TestMultilingueLot2(TestCase):
    def test_pages_lot2_quatre_langues_sans_francais(self):
        import html as html_module
        import re

        def texte_visible(page):
            page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
            page = re.sub(r"<style.*?</style>", "", page, flags=re.S)
            page = re.sub(
                r'<span\b[^>]*data-sans-traduction[^>]*>.*?</span>',
                " ",
                page,
                flags=re.S | re.I,
            )
            page = re.sub(r"<[^>]+>", " ", page)
            return html_module.unescape(page)

        for nom in PAGES_LOT2:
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
                if langue != "fr":
                    texte = texte_visible(html)
                    for fragment in FRAGMENTS_LOT2:
                        # L'avertissement SOS en dar EST la darija
                        # romanisee (constante AVERTISSEMENT_SOS) :
                        # ce n'est pas un residu francais.
                        if langue == "dar" and fragment.startswith("Had l'"):
                            continue
                        self.assertNotIn(
                            fragment, texte, f"{fragment} sur {nom} en {langue}"
                        )

    def test_question_traduite_titre_et_points(self):
        domaine = Domaine.objects.create(
            slug="test-lot2",
            nom="Test lot 2",
            nom_i18n={"ar": "اختبار", "dar": "اختبار", "en": "Test"},
        )
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=1,
            intitule="Question de test ?",
            intitule_i18n={
                "ar": "سؤال اختبار ؟",
                "dar": "سؤال اختبار ؟",
                "en": "Test question?",
            },
            points={
                str(numero): {
                    "fr": f"Point {numero} en francais.",
                    "ar": f"النقطة {numero} بالعربية.",
                    "dar": f"النقطة {numero} بالدارجة.",
                    "en": f"Point {numero} in English.",
                }
                for numero in range(1, 9)
            },
        )
        for langue, titre in (
            ("ar", "سؤال اختبار ؟"),
            ("dar", "سؤال اختبار ؟"),
            ("en", "Test question?"),
        ):
            html = self.client.get(
                reverse("parcours:detail_parcours", args=[question.pk]),
                {"langue": langue},
            ).content.decode("utf-8")
            self.assertIn(titre, html, f"titre {langue}")
            self.assertNotIn("Question de test ?", html, f"titre fr en {langue}")
            self.assertNotIn(
                "Point 1 en francais.", html, f"point fr en {langue}"
            )
        html = self.client.get(
            reverse("parcours:questions_domaine", args=[domaine.slug]),
            {"langue": "en"},
        ).content.decode("utf-8")
        self.assertIn("Test question?", html)
        self.assertNotIn("Question de test ?", html)

    def test_fiches_sos_localisees(self):
        for langue, titre in (
            ("ar", "مراقبة الهوية أو الحراسة النظرية"),
            ("dar", "مراقبة الهوية ولا الحراسة النظرية"),
            ("en", "Identity check or police custody"),
        ):
            situations = lister_situations_crise(langue=langue)
            self.assertEqual(len(situations), 5)
            self.assertEqual(situations[0]["titre"], titre)
            self.assertNotIn(
                "Contrôle d'identité", situations[0]["titre"]
            )
            fiche = fiche_sos_localisee(
                {
                    "code": "SOS_1_CONTROLE_POLICE",
                    "titre": "Contrôle d'identité ou garde à vue",
                    "carte_courte": "Reste calme.",
                    "reflexes": ["Rester calme."],
                },
                langue=langue,
            )
            self.assertEqual(fiche["titre"], titre)
        self.assertIn("Mizane ma kat3awadch", avertissement_sos("dar"))
        self.assertNotIn("Mizane ma kat3awadch", avertissement_sos("fr"))
        self.assertNotIn("Mizane ma kat3awadch", avertissement_sos("en"))
        bandeau = bandeau_urgence("en")
        self.assertEqual(bandeau[0]["service"], "Civil Protection (fire / ambulance)")
        self.assertEqual(bandeau[0]["numero"], "15")

    def test_nom_appareil_multilingue(self):
        agent = (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
        )
        self.assertEqual(nom_appareil_lisible(agent), "Chrome sur Linux")
        self.assertEqual(
            nom_appareil_lisible(agent, langue="en"), "Chrome on Linux"
        )
        self.assertEqual(
            nom_appareil_lisible(agent, langue="ar"), "Chrome على Linux"
        )
        self.assertEqual(nom_appareil_lisible(""), "Appareil inconnu")
        self.assertEqual(
            nom_appareil_lisible("", langue="en"), "Unknown device"
        )

    def test_urls_visibles_non_traduites(self):
        """Les mots du dictionnaire ne doivent jamais etre traduits
        a l'interieur d'un lien ou d'un nom de fichier visible :
        loi-18-12-accidents-du-travail.ar.pdf reste intact en ar et
        en, alors que les mots autour sont traduits."""
        from communs.middleware_traductions import _traduire_html

        html = (
            "<p>Voir le fichier "
            "loi-18-12-accidents-du-travail.ar.pdf "
            "ou https://www.sgg.gov.ma/BO/bo_ar/2024/bo_6208_ar.pdf"
            "</p>"
        )
        for langue in ("en", "ar", "dar"):
            traduit = _traduire_html(html, langue)
            self.assertIn(
                "loi-18-12-accidents-du-travail.ar.pdf", traduit
            )
            self.assertIn(
                "https://www.sgg.gov.ma/BO/bo_ar/2024/bo_6208_ar.pdf",
                traduit,
            )
            self.assertNotIn("law-18-12", traduit)
            self.assertNotIn("employment.ar.pdf", traduit)
        traduit_en = _traduire_html(html, "en")
        self.assertIn("View le fichier", traduit_en)
