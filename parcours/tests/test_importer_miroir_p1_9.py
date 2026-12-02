"""Tests de la commande importer_miroir (P1.9).

Import depuis un fichier JSON au meme format que
parcours/donnees/miroir.json, rejet propre des fiches invalides,
idempotence, et audit (0 tiret dans le code, questions sans
ArticleBO signalees).

Les tirets interdits sont ecrits en echappement Unicode pour que
ce fichier lui-meme ne les contienne pas.
"""
import io
import json
import tempfile
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from corpus.models import Domaine, QuestionVerifiee
from parcours.models import ArgumentMiroir
from parcours.tests.test_miroir import creer_donnees_miroir

TIRET_CADRATIN = "\u2014"

CHEMIN_MIROIR_REEL = (
    Path(__file__).resolve().parent.parent / "donnees" / "miroir.json"
)


def _fiche_reelle(domaine, numero):
    """Une fiche du vrai fichier miroir.json, copiee en memoire."""
    donnees = json.loads(CHEMIN_MIROIR_REEL.read_text("utf-8"))
    for entree in donnees:
        if entree["domaine"] == domaine and entree["numero"] == numero:
            return json.loads(json.dumps(entree))
    raise AssertionError(f"Fiche absente du vrai fichier : {domaine} Q{numero}")


def _ecrire_json(dossier, nom, donnees):
    chemin = Path(dossier) / nom
    chemin.write_text(
        json.dumps(donnees, ensure_ascii=False), encoding="utf-8"
    )
    return nom


class TestImporterMiroir(TestCase):
    def setUp(self):
        creer_donnees_miroir()

    def test_import_valide_cree_3_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            nom = _ecrire_json(
                tmp, "miroir_test.json", [_fiche_reelle("travail", 13)]
            )
            with override_settings(BASE_DIR=tmp):
                sortie = io.StringIO()
                call_command(
                    "importer_miroir", fichier=nom, stdout=sortie
                )
            question = QuestionVerifiee.objects.get(
                domaine__slug="travail", numero=13
            )
            arguments = ArgumentMiroir.objects.filter(
                question=question
            ).order_by("ordre")
            self.assertEqual(arguments.count(), 3)
            self.assertEqual(
                [a.ordre for a in arguments], [1, 2, 3]
            )
            self.assertEqual(
                [a.article.loi_numero for a in arguments],
                ["65-99", "65-99", "65-99"],
            )
            self.assertEqual(
                [a.article.article_numero for a in arguments],
                ["65", "41", "532"],
            )
            self.assertIn("0 fiche(s) rejetee(s)", sortie.getvalue())

    def test_rejet_article_non_verifie_sans_planter(self):
        fiche = _fiche_reelle("travail", 13)
        fiche["arguments"][0]["article_numero"] = "9999"
        with tempfile.TemporaryDirectory() as tmp:
            nom = _ecrire_json(tmp, "miroir_test.json", [fiche])
            with override_settings(BASE_DIR=tmp):
                sortie = io.StringIO()
                erreurs = io.StringIO()
                call_command(
                    "importer_miroir",
                    fichier=nom,
                    stdout=sortie,
                    stderr=erreurs,
                )
            self.assertEqual(ArgumentMiroir.objects.count(), 0)
            self.assertIn("1 fiche(s) rejetee(s)", sortie.getvalue())
            self.assertIn("Article BO absent", erreurs.getvalue())
            self.assertIn("9999", erreurs.getvalue())

    def test_rejet_question_absente_sans_planter(self):
        fiche = _fiche_reelle("travail", 13)
        fiche["numero"] = 999
        with tempfile.TemporaryDirectory() as tmp:
            nom = _ecrire_json(tmp, "miroir_test.json", [fiche])
            with override_settings(BASE_DIR=tmp):
                sortie = io.StringIO()
                erreurs = io.StringIO()
                call_command(
                    "importer_miroir",
                    fichier=nom,
                    stdout=sortie,
                    stderr=erreurs,
                )
            self.assertEqual(ArgumentMiroir.objects.count(), 0)
            self.assertIn("1 fiche(s) rejetee(s)", sortie.getvalue())
            self.assertIn("Question absente", erreurs.getvalue())

    def test_rejet_article_non_ancre_sans_planter(self):
        # Art. 65 de la loi 65-99 existe mais n'est pas ancre dans
        # la question bail Q22 : la fiche doit etre rejetee.
        fiche = _fiche_reelle("bail", 22)
        for argument in fiche["arguments"]:
            argument["loi_numero"] = "65-99"
            argument["article_numero"] = "65"
        with tempfile.TemporaryDirectory() as tmp:
            nom = _ecrire_json(tmp, "miroir_test.json", [fiche])
            with override_settings(BASE_DIR=tmp):
                sortie = io.StringIO()
                erreurs = io.StringIO()
                call_command(
                    "importer_miroir",
                    fichier=nom,
                    stdout=sortie,
                    stderr=erreurs,
                )
            self.assertEqual(ArgumentMiroir.objects.count(), 0)
            self.assertIn("1 fiche(s) rejetee(s)", sortie.getvalue())
            self.assertIn("non ancre", erreurs.getvalue())

    def test_import_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            nom = _ecrire_json(
                tmp, "miroir_test.json", [_fiche_reelle("travail", 13)]
            )
            with override_settings(BASE_DIR=tmp):
                call_command("importer_miroir", fichier=nom)
                call_command("importer_miroir", fichier=nom)
            self.assertEqual(ArgumentMiroir.objects.count(), 3)

    def test_fichier_hors_base_dir_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                with self.assertRaises(CommandError):
                    call_command(
                        "importer_miroir", fichier="../hors_base.json"
                    )

    def test_fichier_absent_leve_command_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=tmp):
                with self.assertRaises(CommandError):
                    call_command(
                        "importer_miroir", fichier="absent.json"
                    )

    def test_fiche_valide_passe_malgre_fiche_rejetee(self):
        fiche_valide = _fiche_reelle("travail", 13)
        fiche_rejetee = _fiche_reelle("bail", 22)
        fiche_rejetee["arguments"][0]["article_numero"] = "9999"
        with tempfile.TemporaryDirectory() as tmp:
            nom = _ecrire_json(
                tmp, "miroir_test.json", [fiche_valide, fiche_rejetee]
            )
            with override_settings(BASE_DIR=tmp):
                sortie = io.StringIO()
                call_command(
                    "importer_miroir", fichier=nom, stdout=sortie
                )
            self.assertEqual(ArgumentMiroir.objects.count(), 3)
            self.assertIn("1 fiche(s) rejetee(s)", sortie.getvalue())


class TestAuditMiroir(TestCase):
    def test_audit_repertoire_propre_passe(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "code.py"
            chemin.write_text("x = 1\n", encoding="utf-8")
            with override_settings(BASE_DIR=tmp):
                sortie = io.StringIO()
                call_command(
                    "importer_miroir", audit=True, stdout=sortie
                )
            self.assertIn("Audit Miroir reussi", sortie.getvalue())

    def test_audit_fichier_sale_leve_command_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "code.py"
            chemin.write_text(
                "x = 'a " + TIRET_CADRATIN + " b'\n", encoding="utf-8"
            )
            with override_settings(BASE_DIR=tmp):
                with self.assertRaises(CommandError):
                    call_command("importer_miroir", audit=True)

    def test_audit_signale_question_sans_article_bo(self):
        domaine = Domaine.objects.create(
            slug="travail", nom="Travail", nombre_questions=1
        )
        QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=99,
            intitule="Question de test sans article",
        )
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "code.py"
            chemin.write_text("x = 1\n", encoding="utf-8")
            with override_settings(BASE_DIR=tmp):
                with self.assertRaises(CommandError) as contexte:
                    call_command("importer_miroir", audit=True)
            message = str(contexte.exception)
            self.assertIn("travail Q99", message)
            self.assertIn("sans ArticleBO", message)
