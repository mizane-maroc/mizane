"""Tests du service H4 (continuite multilingue familiale sur le parcours MRE)."""
from django.test import TestCase

from communs.constantes import (
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
)
from mre.services_h4 import (
    LANGUES_PARCOURS_MRE,
    obtenir_contexte_multilingue_mre_h4,
)

PLAGES_ARABES = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)


def _contient_script_arabe(texte):
    for ch in texte or "":
        code = ord(ch)
        for debut, fin in PLAGES_ARABES:
            if debut <= code <= fin:
                return True
    return False


class ContinuiteMultilingueMreH4Tests(TestCase):
    def test_quatre_langues_couvertes_avec_limites_honnetes(self):
        self.assertEqual(
            LANGUES_PARCOURS_MRE,
            (LANGUE_FR, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN),
        )
        for langue in LANGUES_PARCOURS_MRE:
            ctx = obtenir_contexte_multilingue_mre_h4(langue=langue)
            self.assertEqual(ctx["langue"], langue)
            self.assertTrue(len(ctx["avertissement_general"]) > 0)
            self.assertTrue(len(ctx["rappel_sans_depot_auto"]) > 0)
            self.assertTrue(len(ctx["etiquette_succession"]) > 0)
            self.assertTrue(len(ctx["rappel_validation"]) > 0)
            self.assertTrue(len(ctx["mention_signature"]) > 0)
            self.assertGreaterEqual(len(ctx["limites_honnetes"]), 3)

    def test_darija_et_arabe_en_ecriture_arabe_rtl(self):
        for langue in (LANGUE_AR, LANGUE_DARIJA):
            ctx = obtenir_contexte_multilingue_mre_h4(langue=langue)
            self.assertEqual(ctx["direction"], "rtl")
            self.assertTrue(_contient_script_arabe(ctx["titre_parcours"]))
            self.assertTrue(
                _contient_script_arabe(ctx["avertissement_general"])
            )
            self.assertTrue(
                _contient_script_arabe(ctx["etiquette_succession"])
            )
            for limite in ctx["limites_honnetes"]:
                self.assertTrue(_contient_script_arabe(limite))

    def test_langue_inconnue_levee_value_error(self):
        with self.assertRaises(ValueError):
            obtenir_contexte_multilingue_mre_h4(langue="it")
