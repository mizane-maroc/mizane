"""Tests de l'interface de verification de signature CMI.

Couvre : le comportement de l'implementation provisoire (identique
a l'ancien module), la facade signer/verifier conservee, le point
de remplacement unique (creer_verificateur) et le verificateur
CMI non implemente en attendant l'affiliation.
"""
import inspect

from django.test import TestCase

from paiements.models import StatutWebhook
from paiements.services_webhook import traiter_confirmation_webhook
from paiements.signature_webhook import (
    VerificateurCMI,
    VerificateurHMACProvisoire,
    VerificateurSignature,
    creer_verificateur,
    signer,
    verifier,
)

SECRET = "test-cmi"
CORPS = b'{"paiement_id": 1, "reference_paiement": "REF-1"}'


class TestFacadeProvisoire(TestCase):
    """La facade signer/verifier se comporte comme avant."""

    def test_signature_valide(self):
        self.assertTrue(verifier(SECRET, CORPS, signer(SECRET, CORPS)))

    def test_signature_invalide(self):
        self.assertFalse(verifier(SECRET, CORPS, "mauvaise"))

    def test_signature_autre_secret(self):
        self.assertFalse(
            verifier(SECRET, CORPS, signer("autre-secret", CORPS))
        )

    def test_prefixe_sha256_accepte(self):
        signature = "sha256=" + signer(SECRET, CORPS)
        self.assertTrue(verifier(SECRET, CORPS, signature))

    def test_prefixe_sha256_majuscules_accepte(self):
        signature = "SHA256=" + signer(SECRET, CORPS)
        self.assertTrue(verifier(SECRET, CORPS, signature))

    def test_secret_vide_refuse_tout(self):
        self.assertFalse(verifier("", CORPS, signer(SECRET, CORPS)))

    def test_signature_vide_refusee(self):
        self.assertFalse(verifier(SECRET, CORPS, ""))
        self.assertFalse(verifier(SECRET, CORPS, None))

    def test_corps_texte_accepte(self):
        corps_texte = CORPS.decode("utf-8")
        self.assertTrue(
            verifier(SECRET, corps_texte, signer(SECRET, CORPS))
        )


class TestVerificateurHMACProvisoire(TestCase):
    """L'implementation provisoire derriere l'interface."""

    def test_signature_valide(self):
        verificateur = VerificateurHMACProvisoire(SECRET)
        self.assertTrue(
            verificateur.verifier(CORPS, signer(SECRET, CORPS))
        )

    def test_signature_invalide(self):
        verificateur = VerificateurHMACProvisoire(SECRET)
        self.assertFalse(verificateur.verifier(CORPS, "mauvaise"))

    def test_prefixe_sha256_accepte(self):
        verificateur = VerificateurHMACProvisoire(SECRET)
        signature = "sha256=" + signer(SECRET, CORPS)
        self.assertTrue(verificateur.verifier(CORPS, signature))

    def test_secret_vide_refuse_tout(self):
        verificateur = VerificateurHMACProvisoire("")
        self.assertTrue(isinstance(verificateur, VerificateurSignature))
        self.assertFalse(
            verificateur.verifier(CORPS, signer(SECRET, CORPS))
        )

    def test_herite_de_l_interface(self):
        self.assertTrue(
            issubclass(VerificateurHMACProvisoire, VerificateurSignature)
        )


class TestInterfaceDeBase(TestCase):
    """La classe de base est une interface, pas une implementation."""

    def test_verifier_leve_not_implemented(self):
        with self.assertRaises(NotImplementedError):
            VerificateurSignature().verifier(CORPS, "abc")


class TestPointDeRemplacementUnique(TestCase):
    """creer_verificateur est le seul point de remplacement."""

    def test_fabrique_renvoie_le_provisoire(self):
        verificateur = creer_verificateur(SECRET)
        self.assertIsInstance(verificateur, VerificateurHMACProvisoire)
        self.assertIsInstance(verificateur, VerificateurSignature)
        self.assertTrue(
            verificateur.verifier(CORPS, signer(SECRET, CORPS))
        )

    def test_point_de_remplacement_documente(self):
        docstring = inspect.getdoc(creer_verificateur) or ""
        self.assertIn("POINT DE REMPLACEMENT UNIQUE", docstring)
        self.assertIn("VerificateurCMI", docstring)

    def test_un_seul_appel_de_verification_dans_le_service(self):
        # Le service ne connait que l'interface : un seul appel
        # a creer_verificateur et un seul a verifier.
        source = inspect.getsource(traiter_confirmation_webhook)
        self.assertEqual(source.count("creer_verificateur("), 1)
        self.assertEqual(source.count(".verifier("), 1)
        self.assertNotIn("signature_webhook.verifier(", source)


class TestVerificateurCMI(TestCase):
    """Le vrai verificateur CMI attend l'affiliation."""

    def test_verifier_leve_not_implemented(self):
        verificateur = VerificateurCMI(SECRET)
        with self.assertRaises(NotImplementedError):
            verificateur.verifier(CORPS, "abc")

    def test_message_liste_ce_que_cmi_doit_fournir(self):
        verificateur = VerificateurCMI(SECRET)
        try:
            verificateur.verifier(CORPS, "abc")
        except NotImplementedError as erreur:
            message = str(erreur)
        else:
            self.fail("NotImplementedError attendu")
        for attendu in (
            "documentation d'affiliation",
            "format de la signature",
            "nom de l'en-tete",
            "algorithme",
            "endpoint de notification",
            "cles de signature",
        ):
            self.assertIn(attendu, message)

    def test_documentation_liste_les_elements_requis(self):
        docstring = inspect.getdoc(VerificateurCMI) or ""
        for attendu in (
            "format de la signature",
            "nom de l'en-tete",
            "algorithme",
            "endpoint de notification",
        ):
            self.assertIn(attendu, docstring)

    def test_herite_de_l_interface(self):
        self.assertTrue(issubclass(VerificateurCMI, VerificateurSignature))


class TestPointDAppelService(TestCase):
    """Le service passe par l'interface, sans changer de
    comportement : meme ordre des controles, memes codes."""

    def test_signature_valide_puis_json_invalide(self):
        corps = b"pas du json"
        resultat = traiter_confirmation_webhook(
            "cmi", corps, signer(SECRET, corps), SECRET
        )
        self.assertEqual(resultat.code, StatutWebhook.DEMANDE_INVALIDE)
        self.assertEqual(resultat.http_status, 400)

    def test_signature_invalide_403(self):
        resultat = traiter_confirmation_webhook(
            "cmi", CORPS, "mauvaise", SECRET
        )
        self.assertEqual(resultat.code, StatutWebhook.SIGNATURE_INVALIDE)
        self.assertEqual(resultat.http_status, 403)

    def test_secret_vide_403(self):
        resultat = traiter_confirmation_webhook(
            "cmi", CORPS, signer(SECRET, CORPS), ""
        )
        self.assertEqual(resultat.code, StatutWebhook.SECRET_NON_CONFIGURE)
        self.assertEqual(resultat.http_status, 403)
