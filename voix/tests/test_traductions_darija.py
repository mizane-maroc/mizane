"""Tests de l'integration des 100 traductions darija (point 1)
dans la lecture vocale F2.

La commande est testee sur le vrai fichier JSON. Les 100
questions du lot sont creees en base de test a partir des
identifiants du JSON (domaine normalise vers Domaine.slug,
numero extrait de ``id``), avec des points vides : seule la
traduction darija du point 1 est fournie, comme dans la vraie
base tant que les points 2 a 8 ne sont pas traduits. Aucun
contenu juridique n'est invente ici : les textes testes sont
ceux du JSON valide par Moulay le 18 novembre 2026. Depuis
la reponse de fond Q89 du 18 novembre 2026, les 100 lignes
sont disponibles (n=75 active).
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
    _contient_ecriture_arabe,
    passages_lecture_point,
    preparer_lecture,
    texte_lecture_point,
)
from voix.management.commands.charger_traductions_darija import (
    normaliser_domaine,
)

CHEMIN_JSON = Path(
    "/home/hatch/workspace/mizane/"
    "traductions-darija-100-premieres.json"
)

def _charger_json():
    return json.loads(CHEMIN_JSON.read_text(encoding="utf-8"))


# Textes longs, decoupes en plusieurs passages : tout texte de
# plus de 800 caracteres (27 dans ce lot depuis la reponse de
# fond n=75 du 18 novembre 2026, dont les 4 deja decoupes a
# l'integration : n=4, n=10, n=54, n=55). Calcule a partir du
# JSON, jamais code en dur.
LOTS_LONGS = {
    entree["n"]: entree["id"]
    for entree in _charger_json()
    if len(entree["traduction_darija"]) > 800
}


class TraductionsDarijaTestCase(TestCase):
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
            email="api-darija@exemple.ma"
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

    def test_chargement_100_lignes_100_disponibles(self):
        """Commande sur le vrai JSON : 100 lignes, 100
        disponibles, 0 indisponible (n=75 active depuis la
        reponse de fond du 18 novembre 2026)."""
        self.assertEqual(TraductionDarija.objects.count(), 100)
        self.assertEqual(
            TraductionDarija.objects.filter(disponible=True).count(),
            100,
        )
        self.assertEqual(
            TraductionDarija.objects.filter(
                disponible=False
            ).count(),
            0,
        )

    def test_n75_disponible_avec_reponse_fond(self):
        """n=75 (MRE Q89) : reponse de fond activee le 18
        novembre 2026 (dahir 1-58-250, arts. 19 a 22), ligne
        disponible, texte egal a la nouvelle traduction du
        JSON, raison vide."""
        question = self._question_lot(75)
        traduction = question.traduction_darija
        self.assertEqual(traduction.numero_lot, 75)
        self.assertTrue(traduction.disponible)
        self.assertEqual(traduction.raison_indisponible, "")
        self.assertEqual(
            traduction.texte_darija,
            self.entrees_par_n[75]["traduction_darija"],
        )
        self.assertIn("المغرب ما كيمنعش", traduction.texte_darija)

    def test_correspondance_id_plusieurs_cas_dont_accent(self):
        """Correspondance id verifiee sur plusieurs cas, dont
        Copropriete (accent dans le JSON, slug sans accent)."""
        cas = {
            1: ("bail", 15),
            42: ("copropriete", 51),
            68: ("mre", 6),
            84: ("education", 1),
            100: ("successions", 30),
        }
        for numero_lot, (slug, numero) in cas.items():
            question = QuestionVerifiee.objects.get(
                domaine__slug=slug, numero=numero
            )
            self.assertEqual(
                question.traduction_darija.numero_lot, numero_lot
            )
            self.assertEqual(
                question.traduction_darija.texte_darija,
                self.entrees_par_n[numero_lot]["traduction_darija"],
            )

    def test_chargement_idempotent(self):
        """Relancer la commande ne cree aucune ligne en double."""
        call_command(
            "charger_traductions_darija",
            stdout=StringIO(),
            stderr=StringIO(),
        )
        self.assertEqual(TraductionDarija.objects.count(), 100)

    def test_aucune_traduction_vide_toutes_en_ecriture_arabe(self):
        """0 traduction vide ; tous les textes contiennent de
        l'ecriture arabe."""
        for traduction in TraductionDarija.objects.all():
            self.assertTrue(traduction.texte_darija.strip())
            self.assertTrue(
                _contient_ecriture_arabe(traduction.texte_darija),
                f"n={traduction.numero_lot} sans ecriture arabe",
            )

    def test_decoupage_textes_longs(self):
        """Les textes de plus de 800 caracteres : plus d'1
        passage, passages composes de phrases completes,
        concatenation egale au texte d'origine (espaces
        normalises), ordre preserve. Chaque passage fait 800
        caracteres au plus, sauf une phrase seule plus longue
        que le maximum, qui reste entiere."""
        for numero_lot in sorted(LOTS_LONGS):
            with self.subTest(n=numero_lot):
                question = self._question_lot(numero_lot)
                traduction = question.traduction_darija
                texte = self.entrees_par_n[numero_lot][
                    "traduction_darija"
                ]
                passages = traduction.passages
                self.assertGreater(len(passages), 1)
                self.assertEqual(
                    passages, decouper_passages(texte)
                )
                self.assertEqual(
                    " ".join(passages), " ".join(texte.split())
                )
                for passage in passages:
                    self.assertTrue(passage.strip())
                    self.assertLessEqual(len(passage), 800)
                    self.assertIn(passage[-1], ".!؟…")

    def test_autres_un_seul_passage(self):
        """Les autres traductions (800 caracteres ou moins)
        restent en un seul passage, egal au texte entier.
        Les comptes sont calcules depuis le JSON, jamais
        codes en dur (n=75 est un texte long depuis la
        reponse de fond du 18 novembre 2026)."""
        longues = TraductionDarija.objects.filter(
            numero_lot__in=LOTS_LONGS
        )
        self.assertEqual(longues.count(), len(LOTS_LONGS))
        autres = TraductionDarija.objects.exclude(
            numero_lot__in=LOTS_LONGS
        )
        self.assertEqual(autres.count(), 100 - len(LOTS_LONGS))
        for traduction in autres:
            self.assertEqual(len(traduction.passages), 1)
            self.assertEqual(
                traduction.passages[0], traduction.texte_darija
            )

    def test_decoupage_unite(self):
        """Decoupeur seul : texte vide, texte court, phrase seule
        plus longue que le maximum, ponctuation arabe."""
        self.assertEqual(decouper_passages(""), [])
        self.assertEqual(decouper_passages("   "), [])
        court = "نص قصير."
        self.assertEqual(decouper_passages(court), [court])
        longue = "كلمة " * 300 + "."
        passages = decouper_passages(longue.strip())
        self.assertEqual(len(passages), 1)
        self.assertEqual(passages[0], " ".join(longue.split()))
        texte = (
            "الجملة الأولى قصيرة. الجملة الثانية قصيرة أيضا! "
            "والثالثة تنتهي بعلامة استفهام؟ والرابعة بنقط الحذف… "
            "والخامسة عادية."
        )
        passages = decouper_passages(texte, longueur_max=40)
        self.assertGreater(len(passages), 1)
        self.assertEqual(
            " ".join(passages), " ".join(texte.split())
        )
        for passage in passages:
            self.assertTrue(passage.strip())

    def test_texte_lecture_point_1_priorite_traduction(self):
        """Point 1 : la traduction du modele separe passe avant
        la regle du corpus, avec la source dar."""
        question = self._question_lot(1)
        texte, source = texte_lecture_point(question, 1)
        self.assertEqual(
            texte,
            self.entrees_par_n[1]["traduction_darija"],
        )
        self.assertEqual(source, "dar")

    def test_passages_lecture_point_1(self):
        """Point 1 : liste des passages de la traduction ; point
        2 sans texte : liste vide."""
        question = self._question_lot(54)
        passages = passages_lecture_point(question, 1)
        self.assertEqual(
            passages, question.traduction_darija.passages
        )
        self.assertGreater(len(passages), 1)
        self.assertEqual(passages_lecture_point(question, 2), [])

    def test_endpoint_question_avec_traduction(self):
        """Endpoint : question avec traduction, faux fournisseur
        disponible : point1_pret vrai, passages presents,
        disponible vrai, message vide."""
        question = self._question_lot(1)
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
        self.assertTrue(donnees["point1_pret"])
        self.assertTrue(donnees["disponible"])
        self.assertEqual(donnees["message"], "")
        self.assertEqual(
            donnees["point1_passages"],
            question.traduction_darija.passages,
        )
        point_1 = donnees["points"][0]
        self.assertEqual(
            point_1["texte_arabe"],
            self.entrees_par_n[1]["traduction_darija"],
        )
        self.assertEqual(point_1["source"], "dar")
        self.assertTrue(point_1["pret"])
        self.assertEqual(
            point_1["passages"],
            question.traduction_darija.passages,
        )

    def test_preparer_lecture_point1_suffit(self):
        """Avec un faux fournisseur disponible, le point 1 pret
        suffit a rendre la lecture disponible, meme si les
        points 2 a 8 n'ont pas de texte : texte_pret reste faux
        (indicateur de completude), disponible est vrai."""
        question = self._question_lot(1)
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(question)
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        self.assertTrue(donnees["point1_pret"])
        self.assertFalse(donnees["texte_pret"])
        self.assertTrue(donnees["disponible"])
        self.assertEqual(donnees["message"], "")

    def test_question_sans_traduction_point1_non_pret(self):
        """Question sans traduction : point1_pret faux, message
        sur la traduction darija pas encore fournie."""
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
        self.assertFalse(donnees["point1_pret"])
        self.assertEqual(donnees["point1_passages"], [])
        self.assertFalse(donnees["disponible"])
        self.assertIn(
            "pas encore disponible pour cette question",
            donnees["message"],
        )

    def test_n75_point1_pret(self):
        """n=75 : reponse de fond activee, donc point1_pret
        vrai et lecture disponible."""
        question = self._question_lot(75)
        FOURNISSEURS_TTS["faux"] = FournisseurFaux
        try:
            with override_settings(MIZANE_TTS_FOURNISSEUR="faux"):
                donnees = preparer_lecture(question)
        finally:
            FOURNISSEURS_TTS.pop("faux", None)
        self.assertTrue(donnees["point1_pret"])
        self.assertTrue(donnees["disponible"])
        self.assertEqual(
            donnees["points"][0]["texte_arabe"],
            self.entrees_par_n[75]["traduction_darija"],
        )

    def test_cas_n19_n34_conserves_tels_quels(self):
        """n=19 (Travail Q20) : le chiffre 54 jours est
        confirme par le dahir 1-72-184, art. 37 (correction
        du 18 novembre 2026) : la mention « À VÉRIFIER »
        a disparu du texte et de la note. n=34 (Famille Q25,
        idda) : texte conserve tel quel, sans duree inventee."""
        texte_19 = self._question_lot(19).traduction_darija
        self.assertEqual(
            texte_19.texte_darija,
            self.entrees_par_n[19]["traduction_darija"],
        )
        self.assertIn("54", texte_19.texte_darija)
        self.assertIn("1-72-184", texte_19.texte_darija)
        self.assertNotIn("يتأكد", texte_19.texte_darija)
        texte_34 = self._question_lot(34).traduction_darija
        self.assertEqual(
            texte_34.texte_darija,
            self.entrees_par_n[34]["traduction_darija"],
        )
