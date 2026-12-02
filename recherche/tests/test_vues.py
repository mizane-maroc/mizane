"""Tests des vues de recherche F1 (Lot 2) : page, API, détail,
page Mes réponses consultées, service worker.

Toutes les données de test sont CLAIREMENT FAUSSES et marquées
comme telles ("de test", "sans contenu juridique") : elles ne
contiennent aucun droit inventé. L'apostrophe des textes affichés
est échappée en HTML (&#x27;) : les vérifications de texte exact
passent par html.unescape pour comparer le texte visible.
"""
import html
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase

from comptes.models import JetonAPI
from corpus.models import Domaine, QuestionVerifiee

PHRASE_HORS_LIGNE = (
    "Ce qui n'est pas téléchargé n'est pas disponible hors ligne."
)


def _points_test():
    """8 points de test, sans contenu juridique."""
    return {
        str(numero): {
            "fr": (
                f"Point de test {numero} : texte de test sans "
                "contenu juridique."
            ),
            "ar": None,
            "dar": None,
            "en": None,
        }
        for numero in range(1, 9)
    }


class RechercheVuesTestCase(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test",
            nom="Domaine de test",
            nombre_questions=3,
        )
        Domaine.objects.create(
            slug="zanzibar",
            nom="Zanzibar",
            nombre_questions=0,
        )
        self.questions = []
        for numero in range(1, 4):
            question = QuestionVerifiee.objects.create(
                domaine=self.domaine,
                numero=numero,
                intitule=f"Question de test numero {numero}",
                points=_points_test(),
            )
            self.questions.append(question)
        self.q1 = self.questions[0]
        utilisateur = get_user_model().objects.create(
            email="api@exemple.ma"
        )
        utilisateur.set_password("motdepasse-test-123")
        utilisateur.save()
        _jeton, self.cle_jeton = JetonAPI.emettre(utilisateur)

    def _entete_jeton(self):
        """En-tete Authorization du jeton API de test."""
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def _texte_visible(self, reponse):
        """Texte visible de la page, sans échappement HTML."""
        return html.unescape(reponse.content.decode("utf-8"))

    def test_page_sans_question_affiche_le_formulaire(self):
        reponse = self.client.get("/recherche/")
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Recherche juridique", texte)
        self.assertIn("Votre question", texte)
        self.assertIn("Mes réponses consultées", texte)

    def test_page_reponse_8_points_et_avertissement(self):
        reponse = self.client.get(
            "/recherche/?q=Question de test numero 1"
        )
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Réponse vérifiée", texte)
        self.assertEqual(texte.count("<li><strong>Point "), 8)
        self.assertIn("Information juridique generale", texte)
        self.assertIn(
            "avocat inscrit a un barreau marocain", texte
        )
        self.assertNotIn("\u2014", texte)
        self.assertNotIn("\u2013", texte)

    def test_page_reponse_langue_arabe_avertissement_arabe(self):
        reponse = self.client.get(
            "/recherche/?q=Question de test numero 1&langue=ar"
        )
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn(
            settings.MIZANE_AVERTISSEMENT["ar"], texte
        )

    def test_page_liste_proches_avec_liens_detail(self):
        reponse = self.client.get(
            "/recherche/?q=Question de test numero"
        )
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Plusieurs questions proches", texte)
        for question in self.questions:
            self.assertIn(
                f"/recherche/questions/{question.id}/", texte
            )

    def test_page_je_ne_sais_pas_sans_domaine_proche(self):
        reponse = self.client.get(
            "/recherche/?q=sujet sans aucun rapport xyzabc"
        )
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Je ne sais pas.", texte)
        self.assertIn("Aucun domaine proche trouvé", texte)
        self.assertIn("Information juridique generale", texte)

    def test_page_je_ne_sais_pas_avec_domaine_proche(self):
        reponse = self.client.get("/recherche/?q=zanzibar xyzabc")
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Je ne sais pas.", texte)
        self.assertIn("Domaines proches", texte)
        self.assertIn("Zanzibar", texte)

    def test_detail_question_8_points_et_avertissement(self):
        reponse = self.client.get(
            f"/recherche/questions/{self.q1.id}/"
        )
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Question de test numero 1", texte)
        self.assertEqual(texte.count("<li><strong>Point "), 8)
        self.assertIn("Information juridique generale", texte)
        self.assertIn("Aucune source liée", texte)

    def test_detail_question_introuvable_404(self):
        reponse = self.client.get("/recherche/questions/999999/")
        self.assertEqual(reponse.status_code, 404)
        self.assertIn(
            "Question introuvable.",
            self._texte_visible(reponse),
        )

    def test_api_recherche_sans_jeton_401(self):
        reponse = self.client.post(
            "/recherche/api/",
            data=json.dumps({"question": "Question de test numero 1"}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("Token", reponse.json()["detail"])

    def test_api_recherche_jeton_invalide_401(self):
        reponse = self.client.post(
            "/recherche/api/",
            data=json.dumps({"question": "Question de test numero 1"}),
            content_type="application/json",
            HTTP_AUTHORIZATION="Token jeton-invalide-de-test",
        )
        self.assertEqual(reponse.status_code, 401)

    def test_api_recherche_reponse(self):
        reponse = self.client.post(
            "/recherche/api/",
            data=json.dumps(
                {"question": "Question de test numero 1", "langue": "fr"}
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "reponse")
        self.assertEqual(donnees["question"]["id"], self.q1.id)
        self.assertEqual(len(donnees["points"]), 8)
        self.assertEqual(donnees["domaines_proches"], [])
        self.assertEqual(
            donnees["avertissement"],
            settings.MIZANE_AVERTISSEMENT["fr"],
        )

    def test_api_recherche_je_ne_sais_pas_domaines_proches(self):
        reponse = self.client.post(
            "/recherche/api/",
            data=json.dumps({"question": "zanzibar xyzabc"}),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "je_ne_sais_pas")
        self.assertEqual(
            donnees["domaines_proches"],
            [{"slug": "zanzibar", "nom": "Zanzibar", "score": 0.5}],
        )

    def test_api_recherche_get(self):
        reponse = self.client.get(
            "/recherche/api/?question=Question de test numero 2",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["statut"], "reponse")

    def test_api_recherche_question_manquante_400(self):
        reponse = self.client.post(
            "/recherche/api/",
            data=json.dumps({}),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("erreur", reponse.json())

    def test_api_recherche_json_invalide_400(self):
        reponse = self.client.post(
            "/recherche/api/",
            data="{pas du json",
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)

    def test_mes_reponses_vide_puis_remplie(self):
        reponse = self.client.get("/recherche/mes-reponses/")
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn(PHRASE_HORS_LIGNE, texte)
        self.assertIn("Lecture hors ligne", texte)
        self.assertIn("pas encore consulté de réponse", texte)
        self.client.get("/recherche/?q=Question de test numero 1")
        reponse = self.client.get("/recherche/mes-reponses/")
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_visible(reponse)
        self.assertIn("Question de test numero 1", texte)
        self.assertIn(
            f"/recherche/questions/{self.q1.id}/", texte
        )

    def test_mes_reponses_phrase_exacte_toutes_langues(self):
        for langue in ("fr", "ar", "dar", "en"):
            with self.subTest(langue=langue):
                reponse = self.client.get(
                    f"/recherche/mes-reponses/?langue={langue}"
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertIn(
                    PHRASE_HORS_LIGNE,
                    self._texte_visible(reponse),
                )

    def test_mes_reponses_separees_par_utilisateur(self):
        utilisateur_modele = get_user_model()
        premier = utilisateur_modele.objects.create(
            email="premier@example.com"
        )
        premier.set_password("motdepasse-test-123")
        premier.save()
        second = utilisateur_modele.objects.create(
            email="second@example.com"
        )
        second.set_password("motdepasse-test-123")
        second.save()
        self.client.force_login(premier)
        self.client.get("/recherche/?q=Question de test numero 1")
        reponse = self.client.get("/recherche/mes-reponses/")
        self.assertIn(
            "Question de test numero 1",
            self._texte_visible(reponse),
        )
        self.client.force_login(second)
        reponse = self.client.get("/recherche/mes-reponses/")
        self.assertNotIn(
            "Question de test numero 1",
            self._texte_visible(reponse),
        )

    def test_service_worker(self):
        reponse = self.client.get("/recherche/sw.js")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("javascript", reponse["Content-Type"])
        texte = reponse.content.decode("utf-8")
        self.assertIn("mizane-recherche-v1", texte)
        self.assertIn("/recherche/mes-reponses/", texte)
        self.assertIn("/recherche/questions/", texte)


class RechercheZeroTiretTestCase(TestCase):
    """0 tiret cadratin et 0 tiret demi-cadratin dans les fichiers
    écrits par ce lot (code, gabarits, service worker, textes). Le
    contenu du corpus, importé tel que vérifié, n'est pas concerné
    ici : il est compté, pas réécrit."""

    def test_aucun_tiret_dans_les_fichiers_du_lot(self):
        import pathlib

        racine = pathlib.Path(__file__).resolve().parents[1]
        fichiers = list(racine.rglob("*.py"))
        fichiers += list(racine.rglob("*.html"))
        fichiers += list(racine.rglob("*.js"))
        # Le seul fichier hors application touché par ce lot :
        # moteur/services.py, normalisation seulement.
        fichiers.append(racine.parent / "moteur" / "services.py")
        fichiers = [
            chemin
            for chemin in fichiers
            if "__pycache__" not in str(chemin)
        ]
        fautifs = []
        for chemin in fichiers:
            contenu = chemin.read_text(encoding="utf-8")
            if "\u2014" in contenu or "\u2013" in contenu:
                fautifs.append(str(chemin))
        self.assertEqual(fautifs, [])
