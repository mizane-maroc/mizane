"""Tests de la configuration Azure : voix Jamal par defaut,
Mouna en option (decision de Moulay le 18 novembre 2026,
"Ka nekhtar Jamal").

Fournisseur Azure branche depuis le 18 novembre 2026
(decision 18) : la synthese passe par l'API REST Azure AI
Speech, via le connecteur ``custom.azure-ai-speech``. Aucun
appel reseau reel dans ces tests : la presence de
l'identifiant est simulee (mock de
``_identifiant_azure_disponible``) et l'appel au programme
auxiliaire est simule (mock de ``subprocess.run``). Les tests
d'appel HTTP reel (mocke) vivent dans
``test_azure_branchement.py``. Aucune cle, aucun appel API reel.
"""
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from comptes.models import JetonAPI
from corpus.models import Domaine, QuestionVerifiee
from voix.tts import (
    FOURNISSEUR_AZURE,
    VOIX_JAMAL,
    VOIX_MOUNA,
    FournisseurTTSIndisponible,
    FournisseurTTSAzure,
    fournisseur_tts,
    preparer_lecture,
    resoudre_voix,
    voix_disponibles,
)


def _points_test():
    """8 points de test, sans contenu juridique. Le point 1
    porte un texte arabe de test, pour que le point 1 soit pret."""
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
        points[str(numero)] = point
    return points


class ResoudreVoixTestCase(TestCase):
    """Resolution d'une voix demandee : defaut, noms courts,
    identifiants complets, voix inconnue rejetee."""

    def test_sans_demande_jamal_par_defaut(self):
        """Sans demande (None, vide, espaces) : Jamal."""
        self.assertEqual(resoudre_voix(None), VOIX_JAMAL)
        self.assertEqual(resoudre_voix(""), VOIX_JAMAL)
        self.assertEqual(resoudre_voix("   "), VOIX_JAMAL)

    def test_noms_courts_insensibles_a_la_casse(self):
        """Noms courts "jamal" et "mouna", quelle que soit la
        casse, resolus vers les identifiants complets."""
        self.assertEqual(resoudre_voix("jamal"), VOIX_JAMAL)
        self.assertEqual(resoudre_voix("Jamal"), VOIX_JAMAL)
        self.assertEqual(resoudre_voix("mouna"), VOIX_MOUNA)
        self.assertEqual(resoudre_voix("Mouna"), VOIX_MOUNA)
        self.assertEqual(resoudre_voix("MOUNA"), VOIX_MOUNA)

    def test_identifiants_complets(self):
        """Identifiants Azure complets acceptes tels quels."""
        self.assertEqual(
            resoudre_voix("ar-MA-JamalNeural"), VOIX_JAMAL
        )
        self.assertEqual(
            resoudre_voix("ar-MA-MounaNeural"), VOIX_MOUNA
        )
        self.assertEqual(
            resoudre_voix("AR-MA-MOUNANEURAL"), VOIX_MOUNA
        )

    def test_voix_inconnue_rejetee_avec_message_clair(self):
        """Une voix inconnue leve ValueError, avec un message
        qui nomme la voix demandee et liste les deux voix
        disponibles. Jamais de repli silencieux, jamais de voix
        inventee."""
        for inconnue in ("helio", "aria", "inexistante", "zebra"):
            with self.assertRaises(ValueError) as contexte:
                resoudre_voix(inconnue)
            message = str(contexte.exception)
            self.assertIn("Voix inconnue", message)
            self.assertIn(inconnue, message)
            self.assertIn("Jamal", message)
            self.assertIn("Mouna", message)
            self.assertIn("ar-MA-JamalNeural", message)
            self.assertIn("ar-MA-MounaNeural", message)

    def test_liste_voix_disponibles(self):
        """La liste expose Jamal (par defaut) puis Mouna (en
        option), dans cet ordre, sans autre voix."""
        disponibles = voix_disponibles()
        self.assertEqual(
            disponibles,
            [
                {"id": VOIX_JAMAL, "nom": "Jamal", "defaut": True},
                {"id": VOIX_MOUNA, "nom": "Mouna", "defaut": False},
            ],
        )


class FournisseurAzureTestCase(TestCase):
    """Fournisseur Azure : branche, choisi par defaut, voix
    Jamal. La presence de l'identifiant est simulee."""

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    def test_fournisseur_par_defaut_azure_voix_jamal(
        self, _identifiant
    ):
        """Sans reglage, le fournisseur est Azure, disponible
        (identifiant simule present), avec la voix Jamal."""
        fournisseur = fournisseur_tts()
        self.assertIsInstance(fournisseur, FournisseurTTSAzure)
        self.assertEqual(fournisseur.nom, FOURNISSEUR_AZURE)
        self.assertEqual(fournisseur.nom, "azure")
        self.assertTrue(fournisseur.disponible())
        self.assertEqual(fournisseur.voix_id, VOIX_JAMAL)

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=False
    )
    def test_synthetiser_azure_sans_identifiant_leve_indisponible(
        self, _identifiant
    ):
        """Synthetiser sans identifiant (simule absent) leve une
        erreur claire qui nomme Azure, sans appeler le
        programme auxiliaire."""
        fournisseur = fournisseur_tts()
        with self.assertRaises(FournisseurTTSIndisponible) as contexte:
            fournisseur.synthetiser("نص اختبار.")
        self.assertIn("Azure", str(contexte.exception))

    def test_reglage_voix_mouna_respecte(self):
        """Le reglage MIZANE_TTS_VOIX_DARIJA accepte le nom
        court "mouna" et resout vers l'identifiant complet."""
        with override_settings(MIZANE_TTS_VOIX_DARIJA="mouna"):
            fournisseur = fournisseur_tts()
            self.assertEqual(fournisseur.voix_id, VOIX_MOUNA)

    def test_reglage_voix_inconnue_refusee(self):
        """Un reglage de voix inconnue (par exemple l'ancienne
        voix Helio, qui n'est pas une voix Azure) est refuse
        avec ValueError, jamais utilise en silence."""
        with override_settings(MIZANE_TTS_VOIX_DARIJA="helio"):
            with self.assertRaises(ValueError):
                fournisseur_tts()


class PreparerLectureVoixTestCase(TestCase):
    """Contrat de lecture : voix par defaut Jamal, choix Mouna
    respecte, voix inconnue rejetee."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test-jamal",
            nom="Domaine de test Jamal",
            nombre_questions=1,
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test Jamal",
            points=_points_test(),
        )

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    def test_voix_par_defaut_jamal(self, _identifiant):
        """Sans voix demandee : Jamal, marque par defaut,
        locale ar-MA, liste des deux voix exposee. Fournisseur
        disponible (identifiant simule present) et point 1 pret :
        lecture disponible, message vide."""
        donnees = preparer_lecture(self.question)
        voix = donnees["voix"]
        self.assertEqual(voix["id"], VOIX_JAMAL)
        self.assertEqual(voix["nom"], "Jamal")
        self.assertTrue(voix["defaut"])
        self.assertEqual(voix["locale"], "ar-MA")
        self.assertEqual(voix["langue_synthese"], "ar")
        self.assertEqual(
            voix["voix_disponibles"],
            [
                {"id": VOIX_JAMAL, "nom": "Jamal", "defaut": True},
                {"id": VOIX_MOUNA, "nom": "Mouna", "defaut": False},
            ],
        )
        self.assertEqual(donnees["fournisseur"], "azure")
        self.assertTrue(donnees["fournisseur_disponible"])
        self.assertTrue(donnees["disponible"])
        self.assertEqual(donnees["message"], "")

    def test_voix_mouna_choisie_explicitement(self):
        """Voix demandee "mouna" (nom court) : Mouna, marque
        en option, Jamal reste liste en premier."""
        donnees = preparer_lecture(self.question, voix_demandee="mouna")
        voix = donnees["voix"]
        self.assertEqual(voix["id"], VOIX_MOUNA)
        self.assertEqual(voix["nom"], "Mouna")
        self.assertFalse(voix["defaut"])
        self.assertEqual(voix["locale"], "ar-MA")
        self.assertEqual(
            voix["voix_disponibles"][0]["id"], VOIX_JAMAL
        )

    def test_voix_mouna_identifiant_complet(self):
        """Voix demandee par identifiant complet : Mouna."""
        donnees = preparer_lecture(
            self.question, voix_demandee="ar-MA-MounaNeural"
        )
        self.assertEqual(donnees["voix"]["id"], VOIX_MOUNA)
        self.assertEqual(donnees["voix"]["nom"], "Mouna")

    def test_voix_inconnue_leve_valueerror(self):
        """Voix demandee inconnue : ValueError avec le message
        clair, pas de plantage, pas de voix inventee."""
        with self.assertRaises(ValueError) as contexte:
            preparer_lecture(self.question, voix_demandee="helio")
        self.assertIn("Voix inconnue", str(contexte.exception))
        self.assertIn("Mouna", str(contexte.exception))


class LectureEndpointVoixTestCase(TestCase):
    """Endpoint GET /voix/lecture/<id>/?voix= : choix expose,
    voix inconnue refusee en 400."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test-jamal-endpoint",
            nom="Domaine de test Jamal endpoint",
            nombre_questions=1,
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test Jamal endpoint",
            points=_points_test(),
        )
        utilisateur = get_user_model().objects.create(
            email="jamal@exemple.ma"
        )
        utilisateur.set_password("motdepasse-test-123")
        utilisateur.save()
        _jeton, self.cle_jeton = JetonAPI.emettre(utilisateur)

    def _entete_jeton(self):
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def test_endpoint_sans_parametre_jamal(self):
        """Sans parametre : Jamal par defaut."""
        reponse = self.client.get(
            f"/voix/lecture/{self.question.id}/",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["voix"]["id"], VOIX_JAMAL)
        self.assertEqual(donnees["voix"]["nom"], "Jamal")
        self.assertTrue(donnees["voix"]["defaut"])

    def test_endpoint_voix_mouna(self):
        """Parametre ?voix=mouna : Mouna, en option."""
        reponse = self.client.get(
            f"/voix/lecture/{self.question.id}/?voix=mouna",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["voix"]["id"], VOIX_MOUNA)
        self.assertEqual(donnees["voix"]["nom"], "Mouna")
        self.assertFalse(donnees["voix"]["defaut"])

    def test_endpoint_voix_inconnue_400_clair(self):
        """Parametre ?voix=inexistante : 400, message clair qui
        liste les voix disponibles, sans plantage."""
        reponse = self.client.get(
            f"/voix/lecture/{self.question.id}/?voix=inexistante",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)
        erreur = reponse.json()["erreur"]
        self.assertIn("Voix inconnue", erreur)
        self.assertIn("Jamal", erreur)
        self.assertIn("Mouna", erreur)

    def test_page_saisie_choix_voix_visible_sans_helio(self):
        """La page /voix/ propose le choix Jamal / Mouna
        (boutons radio) et ne mentionne plus Helio."""
        reponse = self.client.get("/voix/")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn('name="voix"', contenu)
        self.assertIn('value="jamal"', contenu)
        self.assertIn('value="mouna"', contenu)
        self.assertIn("Jamal", contenu)
        self.assertIn("Mouna", contenu)
        self.assertNotIn("Helio", contenu)
