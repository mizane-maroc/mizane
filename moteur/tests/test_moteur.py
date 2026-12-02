"""Tests du moteur deterministe.

Toutes les donnees de test sont CLAIREMENT FAUSSES et marquees
comme telles ("de test", "sans contenu juridique") : elles ne
contiennent aucun droit invente et ne servent qu'a verifier les
regles du moteur.
"""
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase

from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from moteur.models import HistoriqueRecherche
from moteur.services import MoteurReponses, repondre


def _points_test(numero_question, avec_traduction_arabe=False):
    """8 points de test, sans contenu juridique. Le point 1 de la
    question 2 porte une traduction arabe de test, pour verifier
    le cas ou la traduction existe."""
    points = {}
    for numero in range(1, 9):
        point = {
            "fr": (
                f"Point de test {numero} : texte de test sans "
                "contenu juridique."
            ),
            "ar": None,
            "dar": None,
            "en": None,
        }
        if avec_traduction_arabe and numero == 1:
            point["ar"] = "Texte de test en arabe."
        points[str(numero)] = point
    return points


class MoteurTestCase(TestCase):
    """Base : 1 domaine de test et 3 questions de test."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test",
            nom="Domaine de test",
            nombre_questions=3,
        )
        self.questions = []
        for numero in range(1, 4):
            question = QuestionVerifiee.objects.create(
                domaine=self.domaine,
                numero=numero,
                intitule=f"Question de test numero {numero}",
                points=_points_test(
                    numero, avec_traduction_arabe=(numero == 2)
                ),
            )
            self.questions.append(question)
        self.q1, self.q2, self.q3 = self.questions
        self.article_test = ArticleBO.objects.create(
            loi_numero="TEST-1",
            loi_nom="Loi de test sans contenu juridique",
            article_numero="1",
            texte_arabe="Texte de test.",
            traduction_francaise="Texte de test.",
            bo_numero="TEST-BO",
            bo_page="1",
            domaine=self.domaine,
        )
        self.q1.articles.add(self.article_test)
        self.moteur = MoteurReponses()
        # create_user du gestionnaire par defaut exige un username :
        # le modele Utilisateur n'en a pas, donc creation directe.
        self.utilisateur = get_user_model().objects.create(
            email="test@example.com",
        )
        self.utilisateur.set_password("motdepasse-test-123")
        self.utilisateur.save()

    def test_normalisation_accents_casse_espaces(self):
        normalise = self.moteur.normaliser(
            "  QUESTION   de Test, Numero 1 ! "
        )
        self.assertEqual(normalise, "question de test numero 1")

    def test_normalisation_accents(self):
        self.assertEqual(
            self.moteur.normaliser("Eleve a Noel, facon cafe"),
            "eleve a noel facon cafe",
        )

    def test_normalisation_vide(self):
        self.assertEqual(self.moteur.normaliser(""), "")
        self.assertEqual(self.moteur.normaliser(None), "")

    def test_normalisation_sans_synonyme_invente(self):
        # La table de synonymes darija est vide : un mot inconnu
        # ressort tel quel, jamais remplace par un mot invente.
        self.assertEqual(self.moteur.normaliser("motinconnu"), "motinconnu")

    def test_recherche_trouve_la_bonne_question(self):
        resultat = repondre("Question de test numero 1", langue="fr")
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q1.id)
        self.assertEqual(resultat["score"], 1.0)
        self.assertEqual(len(resultat["points"]), 8)

    def test_recherche_trouve_la_bonne_question_malgre_accents_et_casse(self):
        resultat = repondre("QUESTION de test NUMERO 2", langue="fr")
        self.assertEqual(resultat["statut"], "reponse")
        self.assertEqual(resultat["question"]["id"], self.q2.id)

    def test_recherche_je_ne_sais_pas(self):
        resultat = repondre(
            "sujet sans aucun rapport xyzabc", langue="fr"
        )
        self.assertEqual(resultat["statut"], "je_ne_sais_pas")
        self.assertIsNone(resultat["question"])
        self.assertEqual(resultat["points"], [])
        self.assertEqual(resultat["sources"], [])

    def test_recherche_liste_proches(self):
        # Les 4 jetons sont dans les 3 intitules : 3 resultats a
        # 0.8, donc une liste de proches, pas une reponse tranchee.
        resultat = repondre("Question de test numero", langue="fr")
        self.assertEqual(resultat["statut"], "liste_proches")
        self.assertIsNone(resultat["question"])
        self.assertEqual(len(resultat["questions_proches"]), 3)
        self.assertEqual(
            [p["id"] for p in resultat["questions_proches"]],
            [self.q1.id, self.q2.id, self.q3.id],
        )

    def test_recherche_filtre_domaine(self):
        # rechercher renvoie tous les candidats scores (le seuil
        # s'applique dans selectionner) : la bonne question est en
        # tete avec 1.0, les deux autres suivent a 0.8.
        trouves = self.moteur.rechercher(
            "question de test numero 1", domaine="test"
        )
        self.assertEqual(len(trouves), 3)
        self.assertEqual(trouves[0][0].id, self.q1.id)
        self.assertEqual(trouves[0][1], 1.0)
        self.assertEqual(
            self.moteur.rechercher(
                "question de test numero 1", domaine="autre"
            ),
            [],
        )

    def test_recherche_limite(self):
        trouves = self.moteur.rechercher(
            "question de test numero", limite=1
        )
        self.assertEqual(len(trouves), 1)

    def test_selectionner_seuil(self):
        choix_bas = self.moteur.selectionner(
            [(self.q1, 0.4)], seuil=0.5
        )
        self.assertEqual(choix_bas["statut"], "je_ne_sais_pas")
        choix_haut = self.moteur.selectionner(
            [(self.q1, 0.6)], seuil=0.5
        )
        self.assertEqual(choix_haut["statut"], "reponse")
        self.assertEqual(choix_haut["question"].id, self.q1.id)

    def test_determinisme_repondre(self):
        premier = repondre("Question de test numero 1", langue="fr")
        second = repondre("Question de test numero 1", langue="fr")
        self.assertEqual(premier, second)

    def test_determinisme_rechercher(self):
        premier = self.moteur.rechercher("question de test numero")
        second = self.moteur.rechercher("question de test numero")
        self.assertEqual(
            [(q.id, s) for q, s in premier],
            [(q.id, s) for q, s in second],
        )

    def test_rendu_format_8_points_ordre_et_avertissement(self):
        rendu = self.moteur.rendre(self.q1, "fr")
        self.assertEqual(
            [point["numero"] for point in rendu["points"]],
            [1, 2, 3, 4, 5, 6, 7, 8],
        )
        self.assertEqual(
            rendu["avertissement"],
            settings.MIZANE_AVERTISSEMENT["fr"],
        )
        self.assertFalse(rendu["traduction_manquante"])
        self.assertEqual(rendu["question_id"], self.q1.id)
        self.assertEqual(rendu["domaine"], "test")

    def test_rendu_sources(self):
        rendu = self.moteur.rendre(self.q1, "fr")
        self.assertEqual(len(rendu["sources"]), 1)
        self.assertEqual(rendu["sources"][0]["loi_numero"], "TEST-1")
        self.assertEqual(rendu["sources"][0]["article_numero"], "1")

    def test_rendu_repli_francais_quand_traduction_manque(self):
        rendu = self.moteur.rendre(self.q1, "ar")
        self.assertTrue(rendu["traduction_manquante"])
        premier = rendu["points"][0]
        self.assertTrue(premier["traduction_manquante"])
        self.assertEqual(
            premier["texte"],
            "Point de test 1 : texte de test sans contenu juridique.",
        )

    def test_rendu_traduction_presente_pas_de_repli_pour_ce_point(self):
        rendu = self.moteur.rendre(self.q2, "ar")
        premier = rendu["points"][0]
        self.assertFalse(premier["traduction_manquante"])
        self.assertEqual(premier["texte"], "Texte de test en arabe.")

    def test_tracabilite_reponse(self):
        avant = HistoriqueRecherche.objects.count()
        repondre("Question de test numero 1", langue="fr")
        self.assertEqual(HistoriqueRecherche.objects.count(), avant + 1)
        ligne = HistoriqueRecherche.objects.latest("cree_le")
        self.assertEqual(
            ligne.question_texte, "Question de test numero 1"
        )
        self.assertEqual(ligne.statut_reponse, "reponse")
        self.assertEqual(ligne.question_selectionnee.id, self.q1.id)
        self.assertIsNone(ligne.utilisateur)
        self.assertEqual(ligne.version_corpus, self.q1.version)

    def test_tracabilite_je_ne_sais_pas_et_utilisateur(self):
        repondre(
            "sujet sans aucun rapport xyzabc",
            langue="fr",
            utilisateur=self.utilisateur,
        )
        ligne = HistoriqueRecherche.objects.latest("cree_le")
        self.assertEqual(ligne.statut_reponse, "je_ne_sais_pas")
        self.assertIsNone(ligne.question_selectionnee)
        self.assertEqual(ligne.utilisateur, self.utilisateur)

    def test_recevoir_question_conserve_le_texte_tel_quel(self):
        recue = self.moteur.recevoir_question(
            "  QUESTION de Test, Numero 1 ! ", langue="fr"
        )
        self.assertEqual(
            recue["question_texte"], "  QUESTION de Test, Numero 1 ! "
        )
        with self.assertRaises(ValueError):
            self.moteur.recevoir_question("   ", langue="fr")


class MoteurApiTestCase(TestCase):
    """API JSON : domaines, question, recherche, erreurs 404."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test",
            nom="Domaine de test",
            nombre_questions=3,
        )
        self.questions = []
        for numero in range(1, 4):
            question = QuestionVerifiee.objects.create(
                domaine=self.domaine,
                numero=numero,
                intitule=f"Question de test numero {numero}",
                points=_points_test(numero),
            )
            self.questions.append(question)
        self.q1 = self.questions[0]

    def test_api_liste_domaines(self):
        reponse = self.client.get("/api/domaines/")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["total"], 1)
        self.assertEqual(donnees["domaines"][0]["slug"], "test")
        self.assertEqual(donnees["domaines"][0]["nombre_questions"], 3)

    def test_api_detail_domaine_avec_questions_paginees(self):
        reponse = self.client.get("/api/domaines/test/")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["domaine"]["slug"], "test")
        self.assertEqual(len(donnees["questions"]), 3)
        self.assertEqual(donnees["pagination"]["total"], 3)
        self.assertEqual(donnees["pagination"]["page"], 1)

    def test_api_detail_domaine_404_propre(self):
        reponse = self.client.get("/api/domaines/inconnu/")
        self.assertEqual(reponse.status_code, 404)
        self.assertIn("erreur", reponse.json())

    def test_api_detail_question_8_points(self):
        reponse = self.client.get(f"/api/questions/{self.q1.id}/")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(len(donnees["points"]), 8)
        self.assertEqual(
            donnees["avertissement"],
            settings.MIZANE_AVERTISSEMENT["fr"],
        )

    def test_api_detail_question_langue_ar_repli(self):
        reponse = self.client.get(
            f"/api/questions/{self.q1.id}/?langue=ar"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.json()["traduction_manquante"])

    def test_api_detail_question_404_propre(self):
        reponse = self.client.get("/api/questions/999999/")
        self.assertEqual(reponse.status_code, 404)
        self.assertIn("erreur", reponse.json())

    def test_api_recherche_reponse(self):
        reponse = self.client.post(
            "/api/recherche/",
            data=json.dumps(
                {"question": "Question de test numero 1", "langue": "fr"}
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "reponse")
        self.assertEqual(donnees["question"]["id"], self.q1.id)
        self.assertEqual(len(donnees["points"]), 8)

    def test_api_recherche_je_ne_sais_pas(self):
        reponse = self.client.post(
            "/api/recherche/",
            data=json.dumps(
                {"question": "sujet sans aucun rapport xyzabc"}
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["statut"], "je_ne_sais_pas")

    def test_api_recherche_trace_ligne(self):
        avant = HistoriqueRecherche.objects.count()
        self.client.post(
            "/api/recherche/",
            data=json.dumps({"question": "Question de test numero 1"}),
            content_type="application/json",
        )
        self.assertEqual(HistoriqueRecherche.objects.count(), avant + 1)

    def test_api_recherche_question_manquante_400(self):
        reponse = self.client.post(
            "/api/recherche/",
            data=json.dumps({}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("erreur", reponse.json())

    def test_api_recherche_json_invalide_400(self):
        reponse = self.client.post(
            "/api/recherche/",
            data="{pas du json",
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("erreur", reponse.json())
