"""Audit avant livraison : 0 tiret, 0 IA generative, hebergement Maroc.

Usage : python manage.py audit_livraison [--racine <dossier>]

Trois controles, tous bloquants. La commande sort en echec
(code non nul, CommandError) quand un controle echoue : un
deploiement qui l'appelle ne passe pas. C'est la correction du
defaut B1 du Lot 7 (l'audit propose affichait ECHEC puis sortait
avec le code 0).

1. Tirets : aucun tiret cadratin ni demi-cadratin dans le code et
   les contenus de la plateforme. Les deux caracteres sont ecrits
   ici en echappement Unicode pour que ce fichier lui-meme ne les
   contienne pas.
2. IA generative : aucun appel a une IA generative externe, avec
   des motifs larges (imports, appels SDK, URL des API, cles
   d'API). C'est la correction du defaut B2 du Lot 7 (seuls 5
   motifs exacts etaient detectes : `import openai` ou
   `openai.OpenAI()` passaient). Azure AI Speech (synthese vocale,
   deja branchee) n'est pas une IA generative et n'est pas visee.
3. Hebergement : la base de donnees et les hotes autorises de la
   configuration active designent le Maroc (domaine .ma) ou le
   poste local en developpement. C'est la correction du defaut B3
   du Lot 7 (l'hebergement n'etait pas verifie du tout).

Perimetre : toute l'arborescence sous --racine (defaut : racine du
projet Django), sauf les dossiers ignores (depots, caches,
environnements virtuels, fichiers generes et televersements des
utilisateurs, qui ne sont pas du contenu de la plateforme).
Les fichiers .env et .yaml sont scannes comme les autres.
"""
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

TIRET_CADRATIN = "\u2014"
TIRET_DEMI_CADRATIN = "\u2013"

EXTENSIONS_VERIFIEES = {
    ".py",
    ".html",
    ".js",
    ".json",
    ".md",
    ".txt",
    ".yaml",
    ".yml",
}

DOSSIERS_IGNORES = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "staticfiles",
    "media",
}

# Le fichier de la commande est ignore : il contient par
# construction les motifs a detecter (noms des fournisseurs et
# formes d'appel). Le scanner ne peut pas se scanner lui-meme.
FICHIERS_IGNORES = {"audit_livraison.py"}

# Motifs d'appel a une IA generative externe. Chaque motif est une
# expression reguliere insensible a la casse, testee ligne par
# ligne. La liste couvre les SDK usuels (OpenAI, Anthropic, Google
# Generative AI et Vertex AI, Cohere, Mistral, Hugging Face,
# OpenRouter, Together), leurs imports, leurs appels et les URL de
# leurs API, ainsi que les noms de variables de cles d'API.
MOTIFS_IA = [
    ("import openai", re.compile(r"\bimport\s+openai\b", re.I)),
    ("from openai", re.compile(r"\bfrom\s+openai\b", re.I)),
    (
        "appel openai",
        re.compile(r"\bopenai\s*\.\s*(OpenAI|ChatCompletion|Client)\b"),
    ),
    ("api.openai.com", re.compile(r"api\.openai\.com", re.I)),
    ("openai.com", re.compile(r"openai\.com", re.I)),
    ("import anthropic", re.compile(r"\bimport\s+anthropic\b", re.I)),
    ("from anthropic", re.compile(r"\bfrom\s+anthropic\b", re.I)),
    (
        "appel anthropic",
        re.compile(r"\banthropic\s*\.\s*(Anthropic|Client)\b"),
    ),
    ("api.anthropic.com", re.compile(r"api\.anthropic\.com", re.I)),
    ("generativeai", re.compile(r"\bgenerativeai\b", re.I)),
    (
        "appel genai",
        re.compile(r"\bgenai\s*\.\s*(GenerativeModel|configure)\b"),
    ),
    ("vertexai", re.compile(r"\bvertexai\b", re.I)),
    ("gemini", re.compile(r"\bgemini\b", re.I)),
    (
        "api generativelanguage",
        re.compile(r"generativelanguage\.googleapis\.com", re.I),
    ),
    (
        "import cohere",
        re.compile(r"\b(import\s+cohere|from\s+cohere)\b", re.I),
    ),
    ("appel cohere", re.compile(r"\bcohere\s*\.\s*Client\b")),
    ("api.cohere.ai", re.compile(r"api\.cohere\.ai", re.I)),
    (
        "import mistralai",
        re.compile(r"\b(import\s+mistralai|from\s+mistralai)\b", re.I),
    ),
    ("api.mistral.ai", re.compile(r"api\.mistral\.ai", re.I)),
    ("huggingface", re.compile(r"\bhuggingface\b", re.I)),
    (
        "api huggingface",
        re.compile(r"api-inference\.huggingface\.co", re.I),
    ),
    ("openrouter", re.compile(r"openrouter\.ai", re.I)),
    ("together", re.compile(r"api\.together\.xyz", re.I)),
    (
        "cle API IA generative",
        re.compile(
            r"\b(OPENAI|ANTHROPIC|GEMINI|GOOGLE_AI|COHERE|MISTRAL)"
            r"_API_KEY\b"
        ),
    ),
]

HOTES_LOCAUX = {"localhost", "127.0.0.1", "::1", "testserver"}


def _est_fichier_a_scanner(nom_fichier):
    """Vrai pour les extensions verifiees et les fichiers .env."""
    if nom_fichier == ".env" or nom_fichier.startswith(".env."):
        return True
    return Path(nom_fichier).suffix.lower() in EXTENSIONS_VERIFIEES


def _hote_autorise(hote):
    """Vrai si l'hote est local (developpement) ou marocain (.ma)."""
    hote = (hote or "").strip().lower().lstrip("*.")
    if not hote:
        return True
    if hote in HOTES_LOCAUX or hote.startswith("127."):
        return True
    return hote.endswith(".ma")


def verifier_hebergement():
    """Controle l'hebergement dans la configuration active.

    Renvoie la liste des erreurs. Une base sans hote (SQLite
    locale) et une liste d'hotes autorises vide sont celles du
    developpement local : elles passent.
    """
    erreurs = []
    base = settings.DATABASES.get("default", {})
    hote_base = (base.get("HOST") or "").strip()
    if hote_base and not _hote_autorise(hote_base):
        erreurs.append(
            "Base de donnees hors Maroc : HOST="
            + hote_base
            + " (attendu : domaine .ma ou poste local)."
        )
    for hote in settings.ALLOWED_HOSTS:
        if not _hote_autorise(hote):
            erreurs.append(
                "Hote autorise hors Maroc : "
                + str(hote)
                + " (attendu : domaine .ma ou poste local)."
            )
    return erreurs


def _hote_url_base_donnees(valeur):
    """Hote d'une URL de base de donnees, ou None."""
    try:
        return urlparse(valeur.strip()).hostname
    except (ValueError, AttributeError):
        return None


class Command(BaseCommand):
    help = (
        "Audit avant livraison : 0 tiret cadratin/demi-cadratin, "
        "0 appel a une IA generative, hebergement au Maroc. Sort "
        "en echec (code non nul) quand un controle echoue."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--racine",
            type=str,
            default=None,
            help="Dossier racine a auditer (defaut : racine du projet).",
        )

    def handle(self, *args, **options):
        racine = Path(options["racine"] or settings.BASE_DIR)
        erreurs_tirets = []
        erreurs_ia = []
        erreurs_hebergement = verifier_hebergement()
        fichiers_scannes = 0

        for dossier_courant, sous_dossiers, fichiers in os.walk(
            racine
        ):
            sous_dossiers[:] = [
                d
                for d in sous_dossiers
                if d not in DOSSIERS_IGNORES
            ]
            for nom_fichier in fichiers:
                if nom_fichier in FICHIERS_IGNORES:
                    continue
                if not _est_fichier_a_scanner(nom_fichier):
                    continue
                chemin = Path(dossier_courant) / nom_fichier
                fichiers_scannes += 1
                try:
                    lignes = chemin.read_text(encoding="utf-8").splitlines()
                except (UnicodeDecodeError, OSError):
                    continue
                est_env = nom_fichier == ".env" or nom_fichier.startswith(
                    ".env."
                )
                for numero, ligne in enumerate(lignes, start=1):
                    if (
                        TIRET_CADRATIN in ligne
                        or TIRET_DEMI_CADRATIN in ligne
                    ):
                        erreurs_tirets.append(
                            f"{chemin}:{numero}"
                        )
                    for nom_motif, motif in MOTIFS_IA:
                        if motif.search(ligne):
                            erreurs_ia.append(
                                f"{chemin}:{numero} ({nom_motif})"
                            )
                    if est_env and "DATABASE_URL" in ligne:
                        valeur = ligne.split("=", 1)[-1].strip().strip(
                            "\"'"
                        )
                        hote = _hote_url_base_donnees(valeur)
                        if hote and not _hote_autorise(hote):
                            erreurs_hebergement.append(
                                f"{chemin}:{numero} : base de donnees "
                                f"hors Maroc dans DATABASE_URL "
                                f"(hote {hote})."
                            )

        total = (
            len(erreurs_tirets)
            + len(erreurs_ia)
            + len(erreurs_hebergement)
        )
        if total:
            if erreurs_tirets:
                self.stderr.write(
                    self.style.ERROR(
                        f"ECHEC TIRETS ({len(erreurs_tirets)} "
                        "occurrences) :"
                    )
                )
                for erreur in erreurs_tirets[:20]:
                    self.stderr.write(self.style.ERROR(f"  - {erreur}"))
            if erreurs_ia:
                self.stderr.write(
                    self.style.ERROR(
                        f"ECHEC IA GENERATIVE ({len(erreurs_ia)} "
                        "occurrences) :"
                    )
                )
                for erreur in erreurs_ia[:20]:
                    self.stderr.write(self.style.ERROR(f"  - {erreur}"))
            if erreurs_hebergement:
                self.stderr.write(
                    self.style.ERROR(
                        "ECHEC HEBERGEMENT "
                        f"({len(erreurs_hebergement)} erreurs) :"
                    )
                )
                for erreur in erreurs_hebergement:
                    self.stderr.write(self.style.ERROR(f"  - {erreur}"))
            raise CommandError(
                f"Audit echoue : {total} erreur(s) sur "
                f"{fichiers_scannes} fichier(s) analyses."
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Audit reussi : {fichiers_scannes} fichier(s) "
                "analyses, 0 tiret, 0 appel IA, hebergement Maroc."
            )
        )
