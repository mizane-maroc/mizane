"""Audit global 0 tiret sur tout le code de la plateforme.

Usage : python manage.py audit_zero_tiret [--chemin <sous-chemin>]

Scanne tous les fichiers .py, .html, .txt, .json, .md, .css et .js
a partir de settings.BASE_DIR, jamais du repertoire courant.
L'option --chemin limite le scan a un sous-chemin relatif, qui
doit rester dans BASE_DIR (un chemin qui en sort est refuse).

Dossiers ignores : .git, __pycache__, migrations, staticfiles,
media, node_modules, venv, .venv.

En cas d'occurrence d'un tiret cadratin (U+2014) ou d'un
demi-cadratin (U+2013), la commande sort en echec (CommandError)
avec la liste fichier:ligne. Sinon elle affiche 0 tiret interdit.

Les deux caracteres interdits sont ecrits ici en echappement
Unicode pour que ce fichier lui-meme ne les contienne pas.
"""
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

TIRET_CADRATIN = "\u2014"
TIRET_DEMI_CADRATIN = "\u2013"

EXTENSIONS_VERIFIEES = {
    ".py",
    ".html",
    ".txt",
    ".json",
    ".md",
    ".css",
    ".js",
}

DOSSIERS_IGNORES = {
    ".git",
    "__pycache__",
    "migrations",
    "staticfiles",
    "media",
    "node_modules",
    "venv",
    ".venv",
}


class Command(BaseCommand):
    help = (
        "Audit 0 tiret : aucun tiret cadratin ni demi-cadratin dans "
        "le code, a partir de settings.BASE_DIR. Sort en echec avec "
        "la liste fichier:ligne quand une occurrence est trouvee."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--chemin",
            type=str,
            default=None,
            help=(
                "Sous-chemin relatif a auditer dans BASE_DIR "
                "(defaut : tout BASE_DIR)."
            ),
        )

    def handle(self, *args, **options):
        racine = Path(settings.BASE_DIR).resolve()
        cible = racine
        if options.get("chemin"):
            cible = (racine / options["chemin"]).resolve()
            if not cible.is_relative_to(racine):
                raise CommandError(
                    "Option --chemin refusee : le chemin doit rester "
                    "dans BASE_DIR."
                )
        if not cible.exists():
            raise CommandError(
                "Chemin a auditer introuvable : " + str(cible) + "."
            )
        if cible.is_file():
            fichiers = [cible]
        else:
            fichiers = []
            for dossier_courant, sous_dossiers, noms in os.walk(cible):
                sous_dossiers[:] = [
                    d for d in sous_dossiers if d not in DOSSIERS_IGNORES
                ]
                for nom in noms:
                    if Path(nom).suffix.lower() in EXTENSIONS_VERIFIEES:
                        fichiers.append(Path(dossier_courant) / nom)

        occurrences = []
        fichiers_scannes = 0
        for chemin in sorted(fichiers):
            fichiers_scannes += 1
            try:
                lignes = chemin.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for numero, ligne in enumerate(lignes, start=1):
                if TIRET_CADRATIN in ligne or TIRET_DEMI_CADRATIN in ligne:
                    occurrences.append(f"{chemin}:{numero}")

        if occurrences:
            self.stderr.write(
                self.style.ERROR(
                    "ECHEC TIRETS ("
                    + str(len(occurrences))
                    + " occurrence(s)) :"
                )
            )
            for occurrence in occurrences:
                self.stderr.write(self.style.ERROR("  - " + occurrence))
            raise CommandError(
                "Audit 0 tiret echoue : "
                + str(len(occurrences))
                + " tiret(s) interdit(s) dans "
                + str(fichiers_scannes)
                + " fichier(s) analyses. Occurrences : "
                + "; ".join(occurrences)
            )
        self.stdout.write(
            self.style.SUCCESS(
                "Audit 0 tiret reussi : 0 tiret interdit dans "
                + str(fichiers_scannes)
                + " fichier(s) analyses."
            )
        )
