"""Tests de libelles du module voix : 0 tiret cadratin, 0 tiret
demi-cadratin, et 0 mention de la transcription du darija
presentee comme une fonction du produit (critere 4.2-4).

La phrase interdite est construite par concatenation dans ce
fichier, pour qu'elle n'apparaisse jamais en clair dans le code
du module, ce test compris.
"""
from pathlib import Path

from django.test import SimpleTestCase

RACINE_VOIX = Path(__file__).resolve().parent.parent
EXTENSIONS = {".py", ".html", ".md"}
# Phrase interdite, construite en deux morceaux.
MOT_1 = "transcription"
MOT_2 = "automatique"
PHRASE_INTERDITE = MOT_1 + " " + MOT_2


class LibellesVoixTestCase(SimpleTestCase):
    """Parcourt tous les fichiers du module voix et verifie les
    libelles, sans toucher a la base de donnees."""

    def _fichiers_module(self):
        fichiers = []
        for chemin in sorted(RACINE_VOIX.rglob("*")):
            if chemin.is_file() and chemin.suffix in EXTENSIONS:
                fichiers.append(chemin)
        return fichiers

    def test_aucun_tiret_cadratin_ni_demi_cadratin(self):
        """0 tiret cadratin et 0 tiret demi-cadratin dans tout le
        module voix."""
        fautes = []
        for chemin in self._fichiers_module():
            contenu = chemin.read_text(encoding="utf-8")
            if "\u2014" in contenu or "\u2013" in contenu:
                fautes.append(str(chemin))
        self.assertEqual(fautes, [])

    def test_aucune_mention_phrase_interdite(self):
        """0 mention de la phrase interdite dans tout le module
        voix (code, gabarits, documentation)."""
        fautes = []
        for chemin in self._fichiers_module():
            contenu = chemin.read_text(encoding="utf-8")
            if PHRASE_INTERDITE in contenu.lower():
                fautes.append(str(chemin))
        self.assertEqual(fautes, [])
