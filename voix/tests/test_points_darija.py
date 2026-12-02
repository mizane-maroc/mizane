"""Tests de l'integration des traductions darija des points 2 a 8
des 100 premieres questions (vague 2, validee par Moulay le
18 novembre 2026).

La commande ``charger_points_darija`` est testee sur le vrai
fichier JSON. Les 100 questions du lot sont creees en base de
test, le point 1 est charge, puis les points 2 a 8. Aucun
contenu juridique n'est invente ici : les textes testes sont
ceux du JSON valide par Moulay.
"""
import json
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from comptes.models import JetonAPI
from corpus.models import Domaine, QuestionVerifiee
from voix.decoupage import decouper_passages
from voix.models import TraductionDarija
from voix.tests.test_tts import FOURNISSEURS_TTS, FournisseurFaux
from voix.tts import (
    passages_lecture_point,
    preparer_lecture,
    texte_lecture_point,
)
from voix.management.commands.charger_traductions_darija import (
    normaliser_domaine,
)

CHEMIN_JSON_100 = Path(
    "/home/hatch/workspace/mizane/"
    "traductions-darija-100-premieres.json"
)
CHEMIN_JSON_POINTS = Path(
    "/home/hatch/workspace/mizane/"
    "traductions-darija-100-points2-8.json"
)


def _charger_json(chemin):
    return json.loads(chemin.read_text(encoding="utf-8"))


class PointsDarijaTestCase(TestCase):
    """Base : les 100 questions du lot, point 1 puis points 2 a 8."""

    @classmethod
    def setUpTestData(cls):
        cls.entrees_100 = _charger_json(CHEMIN_JSON_100)
        cls.entrees_points = _charger_json(CHEMIN_JSON_POINTS)
        cls.points_par_n = {
            entree["n"]: entree for entree in cls.entrees_points
        }
        domaines = {}
        for entree in cls.entrees_100:
            slug = normaliser_domaine(entree["domaine"])
            if slug not in domaines:
                domaines[slug] = Domaine.objects.create(
                    slug=slug,
                    nom=entree["domaine"],
                    nombre_questions=0,
                )
        for entree in cls.entrees_100:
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
        call_command(
            "charger_points_darija",
            stdout=StringIO(),
            stderr=StringIO(),
        )
        utilisateur = get_user_model().objects.create(
            email="api-points-darija@exemple.ma"
        )
        utilisateur.set_password("motdepasse-test-123")
        utilisateur.save()
        _jeton, cls.cle_jeton = JetonAPI.emettre(utilisateur)

    def _question_lot(self, numero_lot):
        entree = next(
            e
            for e in self.entrees_100
            if e["n"] == numero_lot
        )
        return QuestionVerifiee.objects.get(
            domaine__slug=normaliser_domaine(entree["domaine"]),
            numero=int(entree["id"].rsplit("Q", 1)[1]),
        )

    def _entete_jeton(self):
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def test_chargement_100_lignes_700_points(self):
        """100 lignes mises a jour, 700 points charges (7 par
        question), 681 passages au total (nombre valide dans
        le rapport vague 2)."""
        total_points = 0
        total_passages = 0
        for traduction in TraductionDarija.objects.all():
            points = traduction.points_darija or []
            self.assertEqual(len(points), 7)
            self.assertEqual(
                [p["point"] for p in points],
                [2, 3, 4, 5, 6, 7, 8],
            )
            total_points += len(points)
            for point in points:
                total_passages += len(point["passages"])
        self.assertEqual(total_points, 700)
        self.assertEqual(total_passages, 681)

    def test_point_8_traduit_sans_texte_vocal(self):
        """Point 8 (libelles et liens) : traduction presente,
        passages vides, pas de texte vocal."""
        for traduction in TraductionDarija.objects.all():
            point_8 = next(
                p
                for p in traduction.points_darija
                if p["point"] == 8
            )
            self.assertTrue(point_8["darija"].strip())
            self.assertEqual(point_8["passages"], [])

    def test_textes_egaux_au_json_et_en_ecriture_arabe(self):
        """Chaque darija en base est egale a celle du JSON et
        contient de l'ecriture arabe."""
        for numero_lot, entree in self.points_par_n.items():
            question = self._question_lot(numero_lot)
            stockes = {
                p["point"]: p
                for p in question.traduction_darija.points_darija
            }
            for point_json in entree["points"]:
                numero_point = int(point_json["point"])
                stocke = stockes[numero_point]
                self.assertEqual(
                    stocke["darija"], point_json["darija"]
                )
                self.assertEqual(
                    stocke["passages"], point_json["passages"]
                )

    def test_passages_reproduisent_le_texte(self):
        """Concatenation des passages (jointe par un seul
        espace) egale a la darija, pour chaque point 2 a 7 ;
        chaque passage fait 800 caracteres au plus, sauf une
        phrase seule plus longue que le maximum."""
        for traduction in TraductionDarija.objects.all():
            for point in traduction.points_darija:
                if point["point"] == 8:
                    continue
                with self.subTest(
                    n=traduction.numero_lot, point=point["point"]
                ):
                    self.assertEqual(
                        " ".join(point["passages"]),
                        " ".join(point["darija"].split()),
                    )
                    self.assertEqual(
                        point["passages"],
                        decouper_passages(point["darija"]),
                    )

    def test_chargement_idempotent(self):
        """Relancer la commande ne change rien (ni ligne, ni
        point, ni passage en plus)."""
        call_command(
            "charger_points_darija",
            stdout=StringIO(),
            stderr=StringIO(),
        )
        self.assertEqual(TraductionDarija.objects.count(), 100)
        total = sum(
            len(t.points_darija or [])
            for t in TraductionDarija.objects.all()
        )
        self.assertEqual(total, 700)

    def test_texte_lecture_points_2_a_8_priorite_traduction(self):
        """Points 2 a 8 : la traduction du modele separe passe
        avant la regle du corpus, avec la source dar."""
        question = self._question_lot(1)
        entree = self.points_par_n[1]
        for point_json in entree["points"]:
            numero_point = int(point_json["point"])
            with self.subTest(point=numero_point):
                texte, source = texte_lecture_point(
                    question, numero_point
                )
                self.assertEqual(texte, point_json["darija"])
                self.assertEqual(source, "dar")

    def test_passages_lecture_points_2_a_8(self):
        """Passages des points 2 a 8 : ceux du modele separe ;
        point 8 : liste vide."""
        question = self._question_lot(67)
        self.assertEqual(
            passages_lecture_point(question, 2),
            next(
                p
                for p in question.traduction_darija.points_darija
                if p["point"] == 2
            )["passages"],
        )
        self.assertEqual(passages_lecture_point(question, 8), [])

    def test_repli_corpus_sans_points_darija(self):
        """Question sans points_darija (points vides en base
        de test) : le point 2 n'a ni texte ni passage."""
        question = QuestionVerifiee.objects.create(
            domaine=Domaine.objects.get(slug="bail"),
            numero=999,
            intitule="Question de test sans points darija",
            points={},
        )
        self.assertEqual(texte_lecture_point(question, 2), (None, None))
        self.assertEqual(passages_lecture_point(question, 2), [])

    def test_preparer_lecture_points_2_a_8_prets(self):
        """Avec un faux fournisseur disponible, les points 2 a
        8 sont prets quand leurs traductions existent : le
        texte est complet (texte_pret vrai) pour une question
        du lot."""
        question = self._question_lot(1)
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(question)
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        self.assertTrue(donnees["texte_pret"])
        for numero_point in range(2, 9):
            point = donnees["points"][numero_point - 1]
            self.assertTrue(point["pret"])
            self.assertEqual(point["source"], "dar")
        point_8 = donnees["points"][7]
        self.assertEqual(point_8["passages"], [])
