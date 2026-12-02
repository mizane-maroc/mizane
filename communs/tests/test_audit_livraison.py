"""Tests de la commande audit_livraison (Lot 7, reecrite).

La commande sort en echec (CommandError, code non nul) quand un
controle echoue : c'est le comportement attendu du "blocage
automatique" promis par le Lot 7, que l'audit propose ne faisait
pas (defaut B1).
"""
import tempfile
import warnings
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

# L'audit lit settings.DATABASES directement, sans ouvrir de
# connexion : l'avertissement Django sur le remplacement de
# DATABASES vise les connexions deja ouvertes, il ne s'applique
# pas aux tests d'hebergement de ce module. Filtre cible sur ce
# message exact, pour ce module seulement.
warnings.filterwarnings(
    "ignore",
    message="Overriding setting DATABASES can lead to unexpected behavior",
    category=UserWarning,
)


def _ecrire(dossier, nom, contenu):
    chemin = Path(dossier) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


class TestsAuditLivraison(TestCase):
    @override_settings(ALLOWED_HOSTS=["mizane.ma", "www.mizane.ma"])
    def test_projet_propre_reussit(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "code.py", "x = 1\n")
            _ecrire(tmp, "page.html", "<p>Bonjour</p>\n")
            _ecrire(tmp, "notes.md", "# Titre\n")
            call_command("audit_livraison", racine=tmp)

    def test_tiret_cadratin_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "code.py", "x = 'a \u2014 b'\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_demi_tiret_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "contenu.md", "titre \u2013 suite\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_import_openai_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "ia.py", "import " + "openai\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_appel_openai_moderne_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "ia.py", "client = openai." + "OpenAI()\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_anthropic_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "ia.py", "from " + "anthro" + "pic import " + "Anthro" + "pic\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_gemini_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(
                tmp, "ia.py", "from google import " + "generative" + "ai\n"
            )
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_url_api_openai_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(
                tmp,
                "ia.py",
                "url = \"https://" + "api.openai" + ".com/v1/chat\"\n",
            )
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_cle_api_dans_env_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, ".env", "OPENAI" + "_API_KEY=sk-test\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    def test_yaml_scanne(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "config.yaml", "cle: valeur \u2014 suite\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    @override_settings(ALLOWED_HOSTS=["mizane.ma", "www.mizane.ma"])
    def test_env_sans_ia_reussit(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(
                tmp, ".env", "DATABASE_URL=sqlite:///db.sqlite3\n"
            )
            call_command("audit_livraison", racine=tmp)

    @override_settings(
        DATABASES={
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "HOST": "db.france.example.com",
                "NAME": "mizane",
            }
        }
    )
    def test_hebergement_base_hors_maroc_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "code.py", "x = 1\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    @override_settings(ALLOWED_HOSTS=["example.com"])
    def test_hebergement_hotes_hors_maroc_fait_echouer(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "code.py", "x = 1\n")
            with self.assertRaises(CommandError):
                call_command("audit_livraison", racine=tmp)

    @override_settings(
        DATABASES={
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "HOST": "db.mizane.ma",
                "NAME": "mizane",
            }
        },
        ALLOWED_HOSTS=["mizane.ma", "www.mizane.ma"],
    )
    def test_hebergement_maroc_reussit(self):
        with tempfile.TemporaryDirectory() as tmp:
            _ecrire(tmp, "code.py", "x = 1\n")
            call_command("audit_livraison", racine=tmp)
