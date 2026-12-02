"""Tests du branchement Azure AI Speech (decision 18).

Deux couches, sans appel reseau reel :
- le programme auxiliaire du connecteur
  (``custom.azure-ai-speech/bin/synthetiser.py``) : construction
  SSML, en-tetes Azure, erreurs HTTP, avec l'ouverture reseau
  simulee ;
- le fournisseur Django ``FournisseurTTSAzure`` : appel au
  programme auxiliaire simule (mock de ``subprocess.run``),
  identifiant simule (mock de ``_identifiant_azure_disponible``).

Aucune cle, aucun appel API reel. Le substitut utilise dans
les tests est factice (``hsurr:factice``), jamais une vraie
valeur.
"""
import importlib.util
import io
import subprocess
import sys
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
import dynamic_credentials  # noqa: E402  (chemin ajoute ci-dessus)

from django.test import TestCase

from voix.tts import (
    AZURE_FORMAT_SORTIE,
    FournisseurTTSIndisponible,
    FournisseurTTSAzure,
    _identifiant_azure_disponible,
    _nettoyer_message,
)

CHEMIN_HELPER = (
    Path.home()
    / "workspace"
    / "custom-connectors"
    / "custom.azure-ai-speech"
    / "bin"
    / "synthetiser.py"
)


def _charger_helper():
    """Charge le programme auxiliaire comme un module, sans
    l'executer."""
    spec = importlib.util.spec_from_file_location(
        "synthetiser_helper", str(CHEMIN_HELPER)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _ReponseFausse:
    """Reponse HTTP simulee, lisible par morceaux."""

    def __init__(self, octets):
        self._octets = octets

    def read(self, taille=-1):
        if not self._octets:
            return b""
        sortie, self._octets = self._octets, b""
        return sortie

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _OuvreurFaux:
    """Ouvreur simule : renvoie la reponse, ou leve l'erreur,
    et garde la derniere requete pour verifier les en-tetes."""

    def __init__(self, reponse_ou_erreur):
        self._reponse = reponse_ou_erreur
        self.derniere_requete = None

    def open(self, requete, timeout=None):
        self.derniere_requete = requete
        if isinstance(self._reponse, Exception):
            raise self._reponse
        return self._reponse


def _en_tetes(requete):
    """En-tetes de la requete, cles en minuscules."""
    return {
        cle.lower(): valeur for cle, valeur in requete.header_items()
    }


class HelperSsmlTestCase(TestCase):
    """Construction SSML : voix, langue, echappement."""

    def setUp(self):
        self.helper = _charger_helper()

    def test_ssml_jamal_ar_ma(self):
        """SSML Jamal : langue ar-MA, nom de voix complet,
        texte present."""
        ssml = self.helper.construire_ssml(
            "السلام.", "ar-MA-JamalNeural"
        )
        self.assertIn('xml:lang="ar-MA"', ssml)
        self.assertIn('name="ar-MA-JamalNeural"', ssml)
        self.assertIn("السلام.", ssml)
        self.assertTrue(ssml.startswith("<speak"))
        self.assertTrue(ssml.endswith("</speak>"))

    def test_ssml_mouna(self):
        """SSML Mouna : meme langue, autre nom de voix."""
        ssml = self.helper.construire_ssml(
            "السلام.", "ar-MA-MounaNeural"
        )
        self.assertIn('name="ar-MA-MounaNeural"', ssml)
        self.assertNotIn("Jamal", ssml)

    def test_ssml_echappe_les_balises(self):
        """Un texte avec < > & est echappe : aucune injection
        de balise SSML."""
        ssml = self.helper.construire_ssml(
            "a <b> & c", "ar-MA-JamalNeural"
        )
        self.assertIn("a &lt;b&gt; &amp; c", ssml)
        self.assertNotIn("<b>", ssml)

    def test_redirection_refusee(self):
        """Le gestionnaire de redirection refuse : jamais de
        suivi automatique sur une requete authentifiee."""
        gestionnaire = self.helper.SansRedirection()
        with self.assertRaises(RuntimeError):
            gestionnaire.redirect_request(None, None, None, None)

    def test_nettoyer_retire_substitut(self):
        """Le nettoyage retire un substitut hsurr: d'un
        message."""
        nettoye = self.helper._nettoyer(
            "cle hsurr:factice123 fin"
        )
        self.assertNotIn("hsurr:", nettoye)
        self.assertNotIn("factice123", nettoye)
        self.assertIn("[identifiant]", nettoye)


class HelperSyntheseTestCase(TestCase):
    """Appel HTTP du programme auxiliaire, reseau simule."""

    def setUp(self):
        self.helper = _charger_helper()

    def _simuler(self, reponse_ou_erreur):
        """Simule l'ouverture reseau et l'ajout du substitut
        (valeur factice). Renvoie l'ouvreur simule."""
        ouvreur = _OuvreurFaux(reponse_ou_erreur)

        def faux_surrogate(requete, nom, allowed_hosts):
            requete.add_header(
                "Ocp-Apim-Subscription-Key", "hsurr:factice"
            )

        correctifs = [
            mock.patch.object(
                self.helper,
                "add_surrogate_to_request",
                side_effect=faux_surrogate,
            ),
            mock.patch.object(
                self.helper.urllib.request,
                "build_opener",
                return_value=ouvreur,
            ),
        ]
        for correctif in correctifs:
            correctif.start()
            self.addCleanup(correctif.stop)
        return ouvreur

    def test_synthese_200_renvoie_audio_et_en_tetes(self):
        """Reponse 200 : octets audio renvoyes ; la requete
        porte les bons en-tetes (cle, SSML, format MP3)."""
        ouvreur = self._simuler(_ReponseFausse(b"audio-mp3"))
        audio = self.helper.synthetiser(
            "السلام.", "ar-MA-JamalNeural"
        )
        self.assertEqual(audio, b"audio-mp3")
        requete = ouvreur.derniere_requete
        self.assertEqual(
            requete.full_url, self.helper.URL_SYNTHESE
        )
        self.assertEqual(requete.get_method(), "POST")
        en_tetes = _en_tetes(requete)
        self.assertEqual(
            en_tetes["ocp-apim-subscription-key"], "hsurr:factice"
        )
        self.assertEqual(
            en_tetes["content-type"], "application/ssml+xml"
        )
        self.assertEqual(
            en_tetes["x-microsoft-outputformat"],
            "audio-16khz-128kbitrate-mono-mp3",
        )
        self.assertIn(
            b"ar-MA-JamalNeural", requete.data
        )

    def test_synthese_401_erreur_claire(self):
        """Reponse 401 : RuntimeError avec le statut, sans
        identifiant dans le message."""
        erreur = urllib.error.HTTPError(
            self.helper.URL_SYNTHESE,
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"error":{"code":"401"}}'),
        )
        self._simuler(erreur)
        with self.assertRaises(RuntimeError) as contexte:
            self.helper.synthetiser("السلام.", "ar-MA-JamalNeural")
        message = str(contexte.exception)
        self.assertIn("401", message)
        self.assertNotIn("hsurr:", message)

    def test_synthese_texte_vide_refuse(self):
        """Texte vide : ValueError, sans appel reseau."""
        ouvreur = self._simuler(_ReponseFausse(b"audio-mp3"))
        with self.assertRaises(ValueError):
            self.helper.synthetiser("   ", "ar-MA-JamalNeural")
        self.assertIsNone(ouvreur.derniere_requete)

    def test_lister_voix_200(self):
        """Liste des voix : GET sur le point de terminaison
        des voix, octets JSON renvoyes."""
        ouvreur = self._simuler(_ReponseFausse(b"[]"))
        corps = self.helper.lister_voix()
        self.assertEqual(corps, b"[]")
        requete = ouvreur.derniere_requete
        self.assertEqual(requete.full_url, self.helper.URL_VOIX)
        self.assertEqual(requete.get_method(), "GET")
        self.assertIsNone(requete.data)


class FournisseurAzureBrancheTestCase(TestCase):
    """Fournisseur Django : appel au programme auxiliaire
    simule, identifiant simule."""

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    @mock.patch("voix.tts.subprocess.run")
    def test_synthetiser_renvoie_audio(
        self, faux_run, _identifiant
    ):
        """Succes du programme auxiliaire : octets audio
        renvoyes ; le texte part par l'entree standard, avec
        la voix et le format en arguments."""
        faux_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=b"audio-mp3", stderr=b""
        )
        fournisseur = FournisseurTTSAzure(voix_id="mouna")
        audio = fournisseur.synthetiser("السلام.")
        self.assertEqual(audio, b"audio-mp3")
        appel = faux_run.call_args
        arguments = appel.args[0]
        self.assertIn("synthetiser.py", arguments[1])
        self.assertIn("--voix", arguments)
        self.assertIn("ar-MA-MounaNeural", arguments)
        self.assertIn("--format", arguments)
        self.assertIn(AZURE_FORMAT_SORTIE, arguments)
        self.assertEqual(
            appel.kwargs["input"], "السلام.".encode("utf-8")
        )
        self.assertTrue(appel.kwargs["capture_output"])

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    @mock.patch("voix.tts.subprocess.run")
    def test_synthetiser_echec_helper_erreur_claire(
        self, faux_run, _identifiant
    ):
        """Echec du programme auxiliaire : erreur claire, sans
        substitut dans le message."""
        faux_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout=b"",
            stderr=b"erreur : Azure Speech a repondu HTTP 401",
        )
        fournisseur = FournisseurTTSAzure()
        with self.assertRaises(
            FournisseurTTSIndisponible
        ) as contexte:
            fournisseur.synthetiser("السلام.")
        message = str(contexte.exception)
        self.assertIn("401", message)
        self.assertNotIn("hsurr:", message)

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    @mock.patch("voix.tts.subprocess.run")
    def test_synthetiser_audio_vide_erreur_claire(
        self, faux_run, _identifiant
    ):
        """Audio vide malgre un succes apparent : erreur
        claire."""
        faux_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=b"", stderr=b""
        )
        fournisseur = FournisseurTTSAzure()
        with self.assertRaises(FournisseurTTSIndisponible):
            fournisseur.synthetiser("السلام.")

    def test_synthetiser_texte_vide_refuse(self):
        """Texte vide : ValueError, sans appel au programme
        auxiliaire."""
        fournisseur = FournisseurTTSAzure()
        with self.assertRaises(ValueError):
            fournisseur.synthetiser("   ")

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=False
    )
    @mock.patch("voix.tts.subprocess.run")
    def test_synthetiser_sans_identifiant_ne_lance_rien(
        self, faux_run, _identifiant
    ):
        """Sans identifiant : erreur claire, le programme
        auxiliaire n'est pas lance."""
        fournisseur = FournisseurTTSAzure()
        with self.assertRaises(FournisseurTTSIndisponible):
            fournisseur.synthetiser("السلام.")
        faux_run.assert_not_called()

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    @mock.patch("voix.tts.CHEMIN_HELPER_AZURE", Path("/tmp/inexistant-synthetiser.py"))
    def test_synthetiser_helper_absent_erreur_claire(
        self, _identifiant
    ):
        """Programme auxiliaire absent : erreur claire, pas de
        plantage."""
        fournisseur = FournisseurTTSAzure()
        with self.assertRaises(FournisseurTTSIndisponible):
            fournisseur.synthetiser("السلام.")

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=True
    )
    def test_disponible_vrai_avec_identifiant(self, _identifiant):
        """Identifiant present (simule) : disponible vrai."""
        self.assertTrue(FournisseurTTSAzure().disponible())

    @mock.patch(
        "voix.tts._identifiant_azure_disponible", return_value=False
    )
    def test_disponible_faux_sans_identifiant(self, _identifiant):
        """Identifiant absent (simule) : disponible faux."""
        self.assertFalse(FournisseurTTSAzure().disponible())

    def test_nettoyer_message_retire_substitut(self):
        """Le nettoyage retire un substitut hsurr: d'un
        message."""
        nettoye = _nettoyer_message("cle hsurr:factice fin")
        self.assertNotIn("hsurr:", nettoye)
        self.assertNotIn("factice", nettoye)
        self.assertIn("[identifiant]", nettoye)

    def test_identifiant_disponible_ne_leve_jamais(self):
        """Quand le mecanisme d'identifiant leve une erreur,
        la verification renvoie Faux au lieu de lever."""
        with mock.patch.object(
            dynamic_credentials,
            "dynamic_credential_entry",
            side_effect=Exception("authd absent"),
        ):
            self.assertFalse(_identifiant_azure_disponible())
