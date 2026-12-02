"""Tests de l'interface fournisseur TTS (voix/tts.py).

Aucun appel reseau reel dans ces tests : le fournisseur par
defaut est Azure, branche via le connecteur, et la presence de
l'identifiant est simulee (mock de
``_identifiant_azure_disponible``) ; le fournisseur de test est
une fausse classe en memoire, qui prouve seulement que
l'interface est interchangeable. Aucune cle, aucun appel API
reel.
"""
from unittest import mock

from django.test import TestCase, override_settings

from corpus.models import Domaine, QuestionVerifiee
from voix import tts
from voix.tts import (
    FOURNISSEURS_TTS,
    FournisseurTTS,
    FournisseurTTSIndisponible,
    FournisseurTTSNonBranche,
    FournisseurTTSAzure,
    _contient_ecriture_arabe,
    fournisseur_tts,
    preparer_lecture,
    texte_lecture_point,
)


def _points_test(complets=False):
    """8 points de test, sans contenu juridique."""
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
        if complets:
            point["ar"] = "نص اختبار عربي."
        points[str(numero)] = point
    return points


class FournisseurFaux(FournisseurTTS):
    """Faux fournisseur de test, en memoire, sans reseau."""

    nom = "faux"

    def disponible(self):
        return True

    def synthetiser(self, texte_arabe):
        return b"audio de test"


class TtsInterfaceTestCase(TestCase):
    """Base : 1 domaine et 2 questions de test."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="test-tts",
            nom="Domaine de test TTS",
            nombre_questions=2,
        )
        self.question_incomplete = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test TTS incomplete",
            points=_points_test(complets=False),
        )
        self.question_complete = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question de test TTS complete",
            points=_points_test(complets=True),
        )

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    def test_fournisseur_par_defaut_azure_branche(
        self, _identifiant
    ):
        """Sans reglage, le fournisseur est Azure, branche
        (identifiant simule present), avec la voix Jamal, sans
        variante, langue ar."""
        fournisseur = fournisseur_tts()
        self.assertIsInstance(fournisseur, FournisseurTTSAzure)
        self.assertEqual(fournisseur.nom, "azure")
        self.assertTrue(fournisseur.disponible())
        self.assertEqual(fournisseur.voix_id, "ar-MA-JamalNeural")
        self.assertIsNone(fournisseur.variante)
        self.assertEqual(fournisseur.langue, "ar")

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=False
    )
    def test_fournisseur_azure_indisponible_sans_identifiant(
        self, _identifiant
    ):
        """Sans identifiant (simule absent), le fournisseur
        Azure est indisponible, avec la voix Jamal quand meme."""
        fournisseur = fournisseur_tts()
        self.assertIsInstance(fournisseur, FournisseurTTSAzure)
        self.assertFalse(fournisseur.disponible())
        self.assertEqual(fournisseur.voix_id, "ar-MA-JamalNeural")

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=False
    )
    def test_preparer_leve_indisponible(self, _identifiant):
        """Preparer avec le fournisseur indisponible (identifiant
        simule absent) leve une erreur claire, sans appel
        reseau."""
        fournisseur = fournisseur_tts()
        with self.assertRaises(FournisseurTTSIndisponible):
            fournisseur.preparer("نص اختبار.")

    def test_preparer_texte_vide_refuse(self):
        """Preparer avec un texte vide leve ValueError, meme avec
        un fournisseur disponible."""
        fournisseur = FournisseurFaux()
        with self.assertRaises(ValueError):
            fournisseur.preparer("   ")

    def test_synthetiser_non_branche_leve_indisponible(self):
        """Synthetiser avec le fournisseur non branche leve une
        erreur claire."""
        fournisseur = FournisseurTTSNonBranche()
        with self.assertRaises(FournisseurTTSIndisponible):
            fournisseur.synthetiser("نص اختبار.")

    def test_fournisseur_interchangeable(self):
        """Un fournisseur enregistre sous un nom et choisi par
        reglage remplace le fournisseur par defaut, et preparer
        renvoie la demande (texte, voix, langue, variante)."""
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                fournisseur = fournisseur_tts()
                self.assertIsInstance(fournisseur, FournisseurFaux)
                self.assertTrue(fournisseur.disponible())
                demande = fournisseur.preparer("نص اختبار.")
                self.assertEqual(demande["texte"], "نص اختبار.")
                self.assertEqual(demande["voix"], "ar-MA-JamalNeural")
                self.assertEqual(demande["langue"], "ar")
                self.assertIsNone(demande["variante"])
                self.assertEqual(demande["fournisseur"], "faux")
                self.assertEqual(
                    fournisseur.synthetiser("نص اختبار."),
                    b"audio de test",
                )
        finally:
            FOURNISSEURS_TTS.pop("faux", None)

    def test_fournisseur_inconnu_replie_non_branche(self):
        """Un nom de fournisseur inconnu replie sur non branche,
        jamais sur une erreur obscure."""
        with override_settings(MIZANE_TTS_FOURNISSEUR="inexistant"):
            fournisseur = fournisseur_tts()
            self.assertIsInstance(fournisseur, FournisseurTTSNonBranche)
            self.assertFalse(fournisseur.disponible())

    def test_contient_ecriture_arabe(self):
        """Detection de l'ecriture arabe : arabe vrai, darija
        romanise et francais faux."""
        self.assertTrue(_contient_ecriture_arabe("السلام."))
        self.assertTrue(
            _contient_ecriture_arabe("Salam, ana mouwatin. السلام.")
        )
        self.assertFalse(_contient_ecriture_arabe("Salam, ana mouwatin."))
        self.assertFalse(_contient_ecriture_arabe("Bonjour."))
        self.assertFalse(_contient_ecriture_arabe(""))
        self.assertFalse(_contient_ecriture_arabe(None))

    def test_texte_lecture_point_priorites(self):
        """Regle de choix du texte : darija en ecriture arabe
        d'abord, puis arabe standard, puis rien."""
        question = self.question_incomplete
        texte, source = texte_lecture_point(question, 1)
        self.assertIsNone(texte)
        self.assertIsNone(source)
        question.points["1"]["ar"] = "نص عربي."
        texte, source = texte_lecture_point(question, 1)
        self.assertEqual(texte, "نص عربي.")
        self.assertEqual(source, "ar")
        question.points["1"]["dar"] = "Salam romanise."
        texte, source = texte_lecture_point(question, 1)
        self.assertEqual(texte, "نص عربي.")
        self.assertEqual(source, "ar")
        question.points["1"]["dar"] = "سلام بالدارجة."
        texte, source = texte_lecture_point(question, 1)
        self.assertEqual(texte, "سلام بالدارجة.")
        self.assertEqual(source, "dar")

    def test_preparer_lecture_texte_manquant(self):
        """Fournisseur disponible mais point 1 sans texte : lecture
        indisponible, message sur la traduction darija manquante.
        La lecture F2 lit le point 1 : c'est lui qui decide de la
        disponibilite, pas les 8 points ensemble."""
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(self.question_incomplete)
                self.assertTrue(donnees["fournisseur_disponible"])
                self.assertFalse(donnees["texte_pret"])
                self.assertFalse(donnees["point1_pret"])
                self.assertFalse(donnees["disponible"])
                self.assertIn(
                    "pas encore disponible pour cette question",
                    donnees["message"],
                )
                self.assertIn(
                    "pas encore ete fournie", donnees["message"]
                )
        finally:
            FOURNISSEURS_TTS.pop("faux", None)

    def test_preparer_lecture_complete_disponible(self):
        """Fournisseur disponible et point 1 pret : lecture
        disponible, message vide, point 1 pret. Le point 1 est
        pret ici grace au texte arabe du corpus ; les 8 points
        prets gardent ``texte_pret`` vrai."""
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(self.question_complete)
                self.assertTrue(donnees["disponible"])
                self.assertTrue(donnees["point1_pret"])
                self.assertTrue(donnees["texte_pret"])
                self.assertEqual(donnees["message"], "")
                self.assertEqual(
                    donnees["voix"]["id"], "ar-MA-JamalNeural"
                )
                self.assertIsNone(donnees["voix"]["variante"])
                self.assertEqual(len(donnees["points"]), 8)
                self.assertTrue(
                    all(point["pret"] for point in donnees["points"])
                )
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
