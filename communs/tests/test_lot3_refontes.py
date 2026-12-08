"""Tests lot 3 (2026-12-07) : refontes King du top 5 de l'audit.

Page 1 : /corpus/redacteur/ (hero King, formulaire en cartes, champ
fichier traduit). Les autres pages du lot sont ajoutees dans ce
fichier au fil des commits.
"""
from django.test import TestCase
from django.urls import reverse

from corpus.models import ModeleActe


class RedacteurKingTests(TestCase):
    def setUp(self):
        self.modele_mise = ModeleActe.objects.create(
            type_acte=ModeleActe.TYPE_MISE_EN_DEMEURE,
            texte_modele="Mise en demeure de {nom}, a {ville}.",
            statut="actif",
        )
        self.modele_conclusions = ModeleActe.objects.create(
            type_acte=ModeleActe.TYPE_CONCLUSIONS,
            texte_modele="Conclusions de {nom}, objet {objet}.",
            statut="actif",
        )
        self.url = reverse("corpus:page_redacteur")

    def test_redacteur_quatre_langues_hero_et_champ_fichier_traduit(self):
        for langue in ("fr", "en", "ar", "dar"):
            reponse = self.client.get(self.url, {"langue": langue})
            self.assertEqual(reponse.status_code, 200, langue)
            self.assertContains(reponse, "king-fullbleed", msg_prefix=langue)
            # Le libelle natif du navigateur ne doit jamais apparaitre :
            # le partiel traduit affiche "Choose a file" en anglais.
            self.assertNotContains(reponse, "Choose File", msg_prefix=langue)
            if langue != "en":
                # En anglais, "No file chosen" est la traduction correcte.
                self.assertNotContains(
                    reponse, "No file chosen", msg_prefix=langue
                )
            html = reponse.content.decode("utf-8")
            if langue in ("ar", "dar"):
                self.assertIn('dir="rtl"', html, langue)
            else:
                self.assertIn('dir="ltr"', html, langue)

    def test_redacteur_preselection_modele_et_type(self):
        reponse = self.client.get(
            self.url, {"modele": str(self.modele_conclusions.id)}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            f'value="{self.modele_conclusions.id}" selected',
        )
        reponse = self.client.get(self.url, {"type": "mise_en_demeure"})
        self.assertEqual(reponse.status_code, 200)
        # La vue preselectionne le premier modele de ce type (id le
        # plus petit) : on verifie que l'option selectionnee est bien
        # une mise en demeure, quel que soit son id.
        import re

        html = reponse.content.decode("utf-8")
        selection = re.search(r'value="(\d+)" selected', html)
        self.assertIsNotNone(selection, "aucune option preselectionnee")
        modele_choisi = ModeleActe.objects.get(pk=int(selection.group(1)))
        self.assertEqual(
            modele_choisi.type_acte, ModeleActe.TYPE_MISE_EN_DEMEURE
        )

    def test_redacteur_post_modele_genere_apercu(self):
        reponse = self.client.post(
            self.url,
            {
                "modele": str(self.modele_conclusions.id),
                "nom": "Test Nom",
                "ville": "Casablanca",
                "date": "2026-12-07",
                "objet": "Test objet",
                "faits": "Faits test.",
                "pieces": "Pieces test.",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Texte préparé")
        self.assertContains(reponse, "Conclusions de Test Nom")


class VerificateurKingTests(TestCase):
    def test_verificateur_quatre_langues_hero_filtre_cartes(self):
        from corpus.models import Domaine

        Domaine.objects.create(nom="Domaine de test", slug="domaine-de-test")
        url = reverse("parcours:accueil_verificateur")
        for langue in ("fr", "en", "ar", "dar"):
            reponse = self.client.get(url, {"langue": langue})
            self.assertEqual(reponse.status_code, 200, langue)
            self.assertContains(reponse, "king-fullbleed", msg_prefix=langue)
            self.assertContains(
                reponse, "verificateur-filter", msg_prefix=langue
            )
            self.assertContains(
                reponse, "verificateur-item", msg_prefix=langue
            )
            html = reponse.content.decode("utf-8")
            if langue in ("ar", "dar"):
                self.assertIn('dir="rtl"', html, langue)
        reponse = self.client.get(url, {"langue": "fr"})
        self.assertContains(
            reponse, "Le vérificateur ne donne ni pièce ni conclusion."
        )
        self.assertContains(reponse, "Domaine de test")
        self.assertContains(reponse, "Voir les questions")

    def test_verificateur_detail_question_200(self):
        from parcours.tests.utilitaires import creer_question

        question = creer_question(
            "1. Etape un de test. 2. Etape deux de test.",
            "Piece un de test. Piece deux de test.",
        )
        reponse = self.client.get(
            reverse("parcours:detail_verificateur", args=[question.id])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Etape un de test")


class TraducteurKingTests(TestCase):
    def test_traducteur_quatre_langues_hero_fichier(self):
        url = reverse("communaute:page_traducteur_f1")
        for langue in ("fr", "en", "ar", "dar"):
            reponse = self.client.get(url, {"langue": langue})
            self.assertEqual(reponse.status_code, 200, langue)
            self.assertContains(reponse, "king-fullbleed", msg_prefix=langue)
            self.assertContains(
                reponse, "data-champ-fichier", msg_prefix=langue
            )
            self.assertNotContains(reponse, "Choose File", msg_prefix=langue)
            if langue in ("ar", "dar"):
                self.assertIn(
                    'dir="rtl"', reponse.content.decode("utf-8"), langue
                )
        reponse = self.client.get(url, {"langue": "fr"})
        self.assertContains(reponse, "Traducteur d'actes")
        self.assertContains(reponse, "Analyser les clauses")
        self.assertContains(reponse, "Choisir un fichier")

    def test_traducteur_post_analyser_orange(self):
        reponse = self.client.post(
            reverse("communaute:page_traducteur_f1"),
            {
                "action": "analyser",
                "texte": "Signature avec clause de solidarite.",
                "langue": "fr",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "ORANGE")
        self.assertContains(reponse, "king-fullbleed")


class PasseportKingTests(TestCase):
    def test_passeport_quatre_langues_hero_cartes(self):
        for url in (
            reverse("dossiers:page_passeport"),
            reverse("dossiers:page_passeport_preuves"),
        ):
            for langue in ("fr", "en", "ar", "dar"):
                reponse = self.client.get(url, {"langue": langue})
                self.assertEqual(reponse.status_code, 200, (url, langue))
                self.assertContains(
                    reponse, "page-hero", msg_prefix="%s %s" % (url, langue)
                )
                self.assertContains(
                    reponse, "king-card", msg_prefix="%s %s" % (url, langue)
                )
                if langue in ("ar", "dar"):
                    self.assertIn(
                        'dir="rtl"',
                        reponse.content.decode("utf-8"),
                        "%s %s" % (url, langue),
                    )
        reponse = self.client.get(
            reverse("dossiers:page_passeport"), {"langue": "fr"}
        )
        self.assertContains(reponse, "Remplir le passeport")
        self.assertContains(reponse, "Connecte-toi pour créer ton passeport")
        reponse = self.client.get(
            reverse("dossiers:page_passeport_preuves"), {"langue": "fr"}
        )
        self.assertContains(
            reponse, "Connecte-toi pour créer ton passeport de preuves"
        )

    def test_passeport_post_brouillon_citoyen(self):
        from dossiers.tests.test_lot6_vues_passeport import creer_citoyen

        citoyen = creer_citoyen()
        self.client.force_login(citoyen.utilisateur)
        reponse = self.client.post(
            reverse("dossiers:page_passeport"),
            {
                "personne_confiance_nom": "Test Nom",
                "personne_confiance_contact": "test@example.ma",
                "membres_famille": "epouse",
                "inventaire_patrimoine": "maison",
                "situation_familiale": "note test",
                "action": "brouillon",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Test Nom")
        self.assertContains(reponse, "king-card")

    def test_passeport_preuves_post_creer_citoyen(self):
        from dossiers.tests.test_lot6_vues_passeport import creer_citoyen

        citoyen = creer_citoyen()
        self.client.force_login(citoyen.utilisateur)
        reponse = self.client.post(
            reverse("dossiers:page_passeport_preuves"),
            {
                "action": "creer",
                "titre": "Preuves test lot3",
                "type_situation": "situation",
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Preuves test lot3")
        self.assertContains(reponse, "Mes passeports")
        reponse = self.client.get(
            reverse("dossiers:page_passeport_preuves"), {"langue": "fr"}
        )
        self.assertContains(reponse, "Créer un passeport")


class GrapheKingTests(TestCase):
    def setUp(self):
        from parcours.tests.utilitaires import creer_question

        self.question = creer_question(
            "1. Etape un de test. 2. Etape deux de test.",
            "Piece un de test. Piece deux de test.",
        )

    def test_graphe_quatre_langues_sans_code_interne(self):
        url = reverse("corpus:page_graphe_question_g2", args=[self.question.id])
        for langue in ("fr", "en", "ar", "dar"):
            reponse = self.client.get(url, {"langue": langue})
            self.assertEqual(reponse.status_code, 200, langue)
            self.assertContains(reponse, "king-fullbleed", msg_prefix=langue)
            self.assertContains(
                reponse, "graphe-noeud", msg_prefix=langue
            )
            self.assertNotContains(
                reponse, "cite_article_bo", msg_prefix=langue
            )
            self.assertNotContains(
                reponse, "appartient_au_domaine", msg_prefix=langue
            )
            self.assertNotContains(reponse, "[question]", msg_prefix=langue)
            self.assertNotContains(
                reponse, "[article_bo]", msg_prefix=langue
            )
            if langue in ("ar", "dar"):
                self.assertIn(
                    'dir="rtl"', reponse.content.decode("utf-8"), langue
                )
        reponse = self.client.get(url, {"langue": "fr"})
        self.assertContains(reponse, "Graphe juridique de la question")
        self.assertContains(reponse, "Question de test numero 1")
        self.assertContains(reponse, "Piece un de test")
        self.assertContains(reponse, "Liens du graphe")
        self.assertContains(reponse, "Catalogue des délais")

    def test_graphe_question_introuvable_404(self):
        reponse = self.client.get(
            reverse("corpus:page_graphe_question_g2", args=[999999])
        )
        self.assertEqual(reponse.status_code, 404)
        self.assertContains(
            reponse, "Question introuvable.", status_code=404
        )
