"""Tests du decoupage generalise (23 textes longs) et de la
lecture continue (chapitres qui s'enchainent).

Decision de Moulay le 18 novembre 2026, apres l'etude Mayer
(principe de segmentation) : tout texte de plus de 800
caracteres est decoupe en passages courts, et la lecture les
enchaine automatiquement, comme les chapitres d'un livre audio.
L'utilisateur peut mettre en pause, revenir a un chapitre
precis et reecouter un seul passage. Le contrat de la lecture
continue est expose par l'endpoint (champ ``lecture_continue``)
; l'enchainement automatique cote navigateur (fin de passage
suivant, pause, retour a un chapitre, reecoute d'un seul
passage) est implemente dans le gabarit ``voix/saisie.html``
(aperçu avec la voix du navigateur, clairement etiquete : ce
n'est pas la voix Jamal choisie).
"""
import json
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from comptes.models import JetonAPI
from corpus.models import Domaine, QuestionVerifiee
from voix.decoupage import LONGUEUR_MAX_PASSAGE, decouper_passages
from voix.models import TraductionDarija
from voix.tests.test_traductions_darija import (
    CHEMIN_JSON,
    LOTS_LONGS,
    _charger_json,
    normaliser_domaine,
)
from voix.tests.test_tts import FOURNISSEURS_TTS, FournisseurFaux
from voix.tts import preparer_lecture

# Les 23 textes decoupes par ce lot : plus de 800 caracteres,
# en un seul passage avant la generalisation (22 a l'origine,
# plus n=75 depuis la reponse de fond du 18 novembre 2026).
LOTS_NOUVEAUX = {
    numero_lot for numero_lot in LOTS_LONGS
    if numero_lot not in {4, 10, 54, 55}
}


class DecoupageLectureContinueTestCase(TestCase):
    """Base : les 100 questions du lot, puis chargement."""

    @classmethod
    def setUpTestData(cls):
        cls.entrees = _charger_json()
        cls.entrees_par_n = {
            entree["n"]: entree for entree in cls.entrees
        }
        domaines = {}
        for entree in cls.entrees:
            slug = normaliser_domaine(entree["domaine"])
            if slug not in domaines:
                domaines[slug] = Domaine.objects.create(
                    slug=slug,
                    nom=entree["domaine"],
                    nombre_questions=0,
                )
        for entree in cls.entrees:
            numero = int(entree["id"].rsplit("Q", 1)[1])
            QuestionVerifiee.objects.create(
                domaine=domaines[
                    normaliser_domaine(entree["domaine"])
                ],
                numero=numero,
                intitule=entree["question_fr"],
                points={},
            )
        call_command(
            "charger_traductions_darija",
            stdout=StringIO(),
            stderr=StringIO(),
        )
        utilisateur = get_user_model().objects.create(
            email="api-lecture-continue@exemple.ma"
        )
        utilisateur.set_password("motdepasse-test-123")
        utilisateur.save()
        _jeton, cls.cle_jeton = JetonAPI.emettre(utilisateur)

    def _question_lot(self, numero_lot):
        entree = self.entrees_par_n[numero_lot]
        return QuestionVerifiee.objects.get(
            domaine__slug=normaliser_domaine(entree["domaine"]),
            numero=int(entree["id"].rsplit("Q", 1)[1]),
        )

    def _entete_jeton(self):
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def test_les_nouveaux_decoupes(self):
        """Les textes de plus de 800 caracteres, en un seul
        passage avant ce lot, sont maintenant decoupes : plus
        d'1 passage, concatenation egale au texte d'origine
        (espaces normalises), ordre preserve. Chaque passage
        fait 800 caracteres au plus (aucune phrase seule plus
        longue que le maximum dans ces textes), et chaque
        passage non final finit par une ponctuation de fin de
        phrase."""
        self.assertEqual(len(LOTS_NOUVEAUX), 23)
        for numero_lot in sorted(LOTS_NOUVEAUX):
            with self.subTest(n=numero_lot):
                question = self._question_lot(numero_lot)
                traduction = question.traduction_darija
                texte = self.entrees_par_n[numero_lot][
                    "traduction_darija"
                ]
                self.assertGreater(len(texte), 800)
                passages = traduction.passages
                self.assertGreater(len(passages), 1)
                self.assertEqual(
                    passages, decouper_passages(texte)
                )
                self.assertEqual(
                    " ".join(passages), " ".join(texte.split())
                )
                for index, passage in enumerate(passages):
                    self.assertTrue(passage.strip())
                    self.assertLessEqual(
                        len(passage), LONGUEUR_MAX_PASSAGE
                    )
                    if index < len(passages) - 1:
                        self.assertIn(passage[-1], ".!؟…")

    def test_total_passages_137(self):
        """Apres generalisation : 111 passages avant (4 longues
        decoupes) + 24 passages supplementaires des 22 nouveaux
        (46 passages au lieu de 22 textes en un seul passage)
        + 2 passages supplementaires de n=75 (reponse de fond
        du 18 novembre 2026, 3 passages au lieu d'1)
        = 137 passages au total, sur 100 traductions."""
        total = sum(
            len(traduction.passages)
            for traduction in TraductionDarija.objects.all()
        )
        self.assertEqual(total, 137)
        self.assertEqual(
            TraductionDarija.objects.filter(
                numero_lot__in=LOTS_LONGS
            ).count(),
            27,
        )

    def test_lecture_continue_api(self):
        """Contrat de lecture continue : mode
        continue_automatique, nombre de passages, chapitres
        dans l'ordre (index, longueur, texte) identiques aux
        passages du point 1. La concatenation des chapitres
        reproduit le texte darija."""
        question = self._question_lot(67)
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(question)
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        lecture = donnees["lecture_continue"]
        self.assertEqual(lecture["mode"], "continue_automatique")
        passages = question.traduction_darija.passages
        self.assertEqual(lecture["nombre_passages"], len(passages))
        self.assertEqual(len(passages), 3)
        chapitres = lecture["chapitres"]
        self.assertEqual(len(chapitres), 3)
        for index, chapitre in enumerate(chapitres):
            self.assertEqual(chapitre["index"], index)
            self.assertEqual(
                chapitre["texte"], passages[index]
            )
            self.assertEqual(
                chapitre["longueur"], len(passages[index])
            )
        self.assertEqual(
            " ".join(
                chapitre["texte"] for chapitre in chapitres
            ),
            " ".join(
                question.traduction_darija.texte_darija.split()
            ),
        )

    def test_lecture_continue_indisponible_sans_traduction(self):
        """Question sans traduction : lecture continue
        indisponible, 0 chapitre, 0 passage."""
        question = QuestionVerifiee.objects.create(
            domaine=Domaine.objects.get(slug="bail"),
            numero=999,
            intitule="Question de test sans traduction",
            points={},
        )
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(question)
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        lecture = donnees["lecture_continue"]
        self.assertEqual(lecture["mode"], "indisponible")
        self.assertEqual(lecture["nombre_passages"], 0)
        self.assertEqual(lecture["chapitres"], [])
        self.assertFalse(donnees["point1_pret"])
        self.assertFalse(donnees["disponible"])

    def test_lecture_continue_n75_disponible(self):
        """n=75 (MRE Q89) : reponse de fond activee le 18
        novembre 2026, donc lecture continue disponible avec
        les chapitres de la nouvelle traduction."""
        question = self._question_lot(75)
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(question)
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        lecture = donnees["lecture_continue"]
        passages = question.traduction_darija.passages
        self.assertEqual(lecture["mode"], "continue_automatique")
        self.assertEqual(lecture["nombre_passages"], len(passages))
        self.assertEqual(
            [chapitre["texte"] for chapitre in lecture["chapitres"]],
            passages,
        )
        self.assertTrue(donnees["point1_pret"])

    def test_endpoint_lecture_continue(self):
        """Endpoint : la charge utile porte le contrat de
        lecture continue (mode, nombre, chapitres dans
        l'ordre), avec le faux fournisseur disponible."""
        question = self._question_lot(19)
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                reponse = self.client.get(
                    f"/voix/lecture/{question.id}/",
                    **self._entete_jeton(),
                )
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        lecture = donnees["lecture_continue"]
        self.assertEqual(lecture["mode"], "continue_automatique")
        self.assertEqual(lecture["nombre_passages"], 3)
        self.assertEqual(
            [chapitre["index"] for chapitre in lecture["chapitres"]],
            [0, 1, 2],
        )
        self.assertEqual(
            [chapitre["texte"] for chapitre in lecture["chapitres"]],
            donnees["point1_passages"],
        )
        self.assertTrue(donnees["disponible"])
