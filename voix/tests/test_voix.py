"""Tests des vues voix (F2) : page de saisie, reponse sur texte
corrige, endpoint de lecture.

Toutes les donnees de test sont CLAIREMENT FAUSSES et marquees
comme telles ("de test", "sans contenu juridique") : elles ne
contiennent aucun droit invente et ne servent qu'a verifier les
regles du module voix, dont le critere 4.2-2 : la reponse est
calculee a partir du texte corrige par l'utilisateur, jamais a
partir de la transcription brute.
"""
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase

from comptes.models import JetonAPI
from corpus.models import Domaine, QuestionVerifiee


def _points_test():
    """8 points de test, sans contenu juridique. Le point 1 porte
    une traduction arabe de test, le point 2 une traduction darija
    de test en ecriture arabe, pour verifier la lecture."""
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
        if numero == 1:
            point["ar"] = "نص اختبار عربي."
        if numero == 2:
            point["dar"] = "نص اختبار بالدارجة."
        points[str(numero)] = point
    return points


class VoixVuesTestCase(TestCase):
    """Base : 1 domaine de test et 2 questions de test."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test-voix",
            nom="Domaine de test voix",
            nombre_questions=2,
        )
        self.question_bail = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test sur le bail de test",
            points=_points_test(),
        )
        self.question_salaire = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question de test sur le salaire de test",
            points=_points_test(),
        )
        utilisateur = get_user_model().objects.create(
            email="api@exemple.ma"
        )
        utilisateur.set_password("motdepasse-test-123")
        utilisateur.save()
        _jeton, self.cle_jeton = JetonAPI.emettre(utilisateur)

    def _entete_jeton(self):
        """En-tete Authorization du jeton API de test."""
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def test_page_saisie_200_et_limites_visibles(self):
        """GET /voix/ : page affichee, limites honnetes visibles,
        voix choisie affichee, avertissement present."""
        reponse = self.client.get("/voix/")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn("La reconnaissance vocale darija est faible", contenu)
        self.assertIn("corrigez", contenu)
        self.assertIn(
            "jamais a partir de la transcription brute", contenu
        )
        self.assertIn("Jamal", contenu)
        # Lot 1 (2026-12-07) : les identifiants techniques des
        # voix ne s'affichent plus dans l'interface, seuls les
        # noms restent visibles.
        self.assertNotIn("ar-MA-JamalNeural", contenu)
        self.assertNotIn("ar-MA-MounaNeural", contenu)
        self.assertNotIn("Moulay", contenu)
        self.assertIn("Mouna", contenu)
        self.assertNotIn("Helio", contenu)
        self.assertIn("Information juridique générale", contenu)
        self.assertIn("ni enregistree ni conservee", contenu)

    def test_page_saisie_sans_tiret_cadratin(self):
        """La page ne contient ni tiret cadratin ni tiret
        demi-cadratin."""
        reponse = self.client.get("/voix/")
        contenu = reponse.content.decode("utf-8")
        self.assertNotIn("\u2014", contenu)
        self.assertNotIn("\u2013", contenu)

    def test_repondre_sans_jeton_401(self):
        """Sans jeton API : 401, message clair."""
        reponse = self.client.post(
            "/voix/repondre/",
            data=json.dumps(
                {"texte_corrige": "Question de test sur le bail de test"}
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("Token", reponse.json()["detail"])

    def test_repondre_web_get_405(self):
        """GET /voix/repondre-web/ : 405, POST seulement."""
        reponse = self.client.get("/voix/repondre-web/")
        self.assertEqual(reponse.status_code, 405)

    def test_repondre_web_json_vide_400(self):
        """POST JSON vide : 400 avec message clair."""
        reponse = self.client.post(
            "/voix/repondre-web/",
            data=json.dumps({}),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("texte_corrige", reponse.json()["erreur"])

    def test_repondre_web_formulaire_vide_400_pas_500(self):
        """Lot 1 (2026-12-07) : POST avec corps de formulaire
        (pas JSON) : 400 propre, jamais 500. Avant la correction,
        request.body levait RawPostDataException."""
        reponse = self.client.post("/voix/repondre-web/", data={})
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("erreur", reponse.json())

    def test_repondre_web_json_valide_inchange(self):
        """POST JSON valide : comportement inchange, reponse en
        8 points avec la source declaree."""
        reponse = self.client.post(
            "/voix/repondre-web/",
            data=json.dumps(
                {
                    "texte_corrige": "Question de test sur le bail de test",
                    "langue": "fr",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "reponse")
        self.assertEqual(donnees["question"]["id"], self.question_bail.id)
        self.assertEqual(len(donnees["points"]), 8)
        self.assertEqual(donnees["source_reponse"], "texte_corrige")

    def test_lecture_web_sans_mention_interne(self):
        """Lot 1 (2026-12-07) : le JSON de lecture ne porte plus
        la mention interne sur le choix de la voix."""
        reponse = self.client.get(
            f"/voix/lecture-web/{self.question_bail.id}/"
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertNotIn("choisie_le", donnees["voix"])
        self.assertNotIn("choisie_par", donnees["voix"])
        self.assertNotIn("Moulay", reponse.content.decode("utf-8"))

    def test_lecture_sans_jeton_401(self):
        reponse = self.client.get(
            f"/voix/lecture/{self.question_bail.id}/"
        )
        self.assertEqual(reponse.status_code, 401)

    def test_repondre_texte_corrige_exact(self):
        """Texte corrige exact : reponse en 8 points, source
        declaree, avertissement present."""
        reponse = self.client.post(
            "/voix/repondre/",
            data=json.dumps(
                {
                    "texte_corrige": "Question de test sur le bail de test",
                    "langue": "fr",
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "reponse")
        self.assertEqual(donnees["question"]["id"], self.question_bail.id)
        self.assertEqual(len(donnees["points"]), 8)
        self.assertEqual(donnees["source_reponse"], "texte_corrige")
        self.assertIn("Information juridique générale", donnees["avertissement"])

    def test_repondre_transcription_fausse_corrigee(self):
        """Critere 4.2-2 : transcription volontairement fausse,
        corrigee par l'utilisateur, reponse correcte. La
        transcription brute est ignoree."""
        reponse = self.client.post(
            "/voix/repondre/",
            data=json.dumps(
                {
                    "texte_corrige": "Question de test sur le bail de test",
                    "transcription_brute": (
                        "une phrase completement differente sans "
                        "rapport avec le bail"
                    ),
                    "langue": "fr",
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "reponse")
        self.assertEqual(donnees["question"]["id"], self.question_bail.id)
        self.assertEqual(donnees["source_reponse"], "texte_corrige")
        self.assertTrue(donnees["transcription_brute_ignoree"])

    def test_repondre_transcription_seule_refusee(self):
        """Une transcription seule, sans texte corrige, ne donne
        jamais de reponse : erreur 400."""
        reponse = self.client.post(
            "/voix/repondre/",
            data=json.dumps(
                {
                    "transcription_brute": (
                        "Question de test sur le bail de test"
                    ),
                    "langue": "fr",
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("texte_corrige", reponse.json()["erreur"])

    def test_repondre_texte_corrige_vide_refuse(self):
        """Texte corrige vide : erreur 400, aucune reponse."""
        reponse = self.client.post(
            "/voix/repondre/",
            data=json.dumps({"texte_corrige": "   ", "langue": "fr"}),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)

    def test_repondre_json_invalide_refuse(self):
        """Corps non JSON : erreur 400."""
        reponse = self.client.post(
            "/voix/repondre/",
            data="ceci n'est pas du json",
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)

    def test_repondre_je_ne_sais_pas(self):
        """Question sans correspondance : je ne sais pas, avec
        l'avertissement permanent."""
        reponse = self.client.post(
            "/voix/repondre/",
            data=json.dumps(
                {
                    "texte_corrige": "zebra quantique parapluie violet",
                    "langue": "fr",
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["statut"], "je_ne_sais_pas")
        self.assertEqual(donnees["points"], [])
        self.assertIn("Information juridique générale", donnees["avertissement"])

    def test_lecture_question_inconnue_404(self):
        """Lecture d'une question absente : 404."""
        reponse = self.client.get(
            "/voix/lecture/999999/", **self._entete_jeton()
        )
        self.assertEqual(reponse.status_code, 404)

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    def test_lecture_voix_et_etat(self, _identifiant):
        """Endpoint de lecture : voix Jamal (Azure, par defaut),
        langue dar, fournisseur Azure branche (identifiant simule
        present), point 1 pret, lecture disponible, message vide,
        points avec texte arabe quand il existe."""
        reponse = self.client.get(
            f"/voix/lecture/{self.question_bail.id}/",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["langue"], "dar")
        self.assertEqual(donnees["voix"]["id"], "ar-MA-JamalNeural")
        self.assertEqual(donnees["voix"]["nom"], "Jamal")
        self.assertTrue(donnees["voix"]["defaut"])
        self.assertEqual(donnees["voix"]["locale"], "ar-MA")
        self.assertEqual(donnees["fournisseur"], "azure")
        self.assertTrue(donnees["fournisseur_disponible"])
        self.assertTrue(donnees["disponible"])
        self.assertEqual(donnees["message"], "")
        self.assertEqual(len(donnees["points"]), 8)
        point_1 = donnees["points"][0]
        self.assertEqual(point_1["texte_arabe"], "نص اختبار عربي.")
        self.assertEqual(point_1["source"], "ar")
        self.assertTrue(point_1["pret"])
        point_2 = donnees["points"][1]
        self.assertEqual(point_2["texte_arabe"], "نص اختبار بالدارجة.")
        self.assertEqual(point_2["source"], "dar")
        point_3 = donnees["points"][2]
        self.assertIsNone(point_3["texte_arabe"])
        self.assertFalse(point_3["pret"])
