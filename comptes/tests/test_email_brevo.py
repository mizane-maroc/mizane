"""Tests du backend courriel Brevo (API HTTPS).

Aucun appel reseau reel : urllib.request.urlopen est remplace par
un mock dans chaque test. On verifie la requete construite
(adresse, en-tetes, delai, charge JSON) et le comportement en cas
d'erreur, avec fail_silently True et False.
"""
import json
import urllib.error
from unittest import mock

from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.test import SimpleTestCase, override_settings

from config.email_backend_brevo import BrevoEmailBackend

CLE_TEST = "cle-de-test-fictive"
CHEMIN_URLOPEN = "config.email_backend_brevo.urllib.request.urlopen"


def _urlopen_ok():
    """Mock urlopen qui simule une reponse Brevo reussie."""
    reponse = mock.MagicMock()
    reponse.__enter__.return_value.read.return_value = (
        b'{"messageId": "test"}'
    )
    return mock.MagicMock(return_value=reponse)


def _erreur_api():
    """Erreur HTTP 401, comme une cle API refusee par Brevo."""
    return urllib.error.HTTPError(
        "https://api.brevo.com/v3/smtp/email",
        401,
        "Unauthorized",
        hdrs=None,
        fp=None,
    )


@override_settings(BREVO_API_KEY=CLE_TEST)
class TestBackendBrevo(SimpleTestCase):
    def test_payload_correct(self):
        message = EmailMessage(
            subject="Reinitialisation de votre mot de passe Mizane",
            body="Bonjour,\n\nVoici votre lien de reinitialisation.",
            from_email="Mizane <mizane.maroc@gmail.com>",
            to=[
                "citoyen@exemple.ma",
                "Sara Benali <sara@exemple.ma>",
            ],
            cc=["copie@exemple.ma"],
            bcc=["cache@exemple.ma"],
            reply_to=["reponses@exemple.ma"],
        )
        with mock.patch(CHEMIN_URLOPEN, _urlopen_ok()) as urlopen:
            envoyes = BrevoEmailBackend().send_messages([message])

        self.assertEqual(envoyes, 1)
        urlopen.assert_called_once()
        requete = urlopen.call_args.args[0]
        self.assertEqual(
            requete.full_url, "https://api.brevo.com/v3/smtp/email"
        )
        self.assertEqual(requete.get_method(), "POST")
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 10)
        en_tetes = {k.lower(): v for k, v in requete.headers.items()}
        self.assertEqual(en_tetes["api-key"], CLE_TEST)
        self.assertEqual(en_tetes["content-type"], "application/json")

        charge = json.loads(requete.data.decode("utf-8"))
        self.assertEqual(
            charge["sender"],
            {"name": "Mizane", "email": "mizane.maroc@gmail.com"},
        )
        self.assertEqual(
            charge["to"],
            [
                {"email": "citoyen@exemple.ma"},
                {"name": "Sara Benali", "email": "sara@exemple.ma"},
            ],
        )
        self.assertEqual(charge["cc"], [{"email": "copie@exemple.ma"}])
        self.assertEqual(charge["bcc"], [{"email": "cache@exemple.ma"}])
        self.assertEqual(
            charge["replyTo"], {"email": "reponses@exemple.ma"}
        )
        self.assertEqual(
            charge["subject"],
            "Reinitialisation de votre mot de passe Mizane",
        )
        self.assertEqual(
            charge["textContent"],
            "Bonjour,\n\nVoici votre lien de reinitialisation.",
        )
        self.assertNotIn("htmlContent", charge)

    def test_alternative_html_transmise(self):
        message = EmailMultiAlternatives(
            subject="Alerte de connexion Mizane",
            body="Nouvelle connexion a votre compte Mizane.",
            from_email="mizane.maroc@gmail.com",
            to=["citoyen@exemple.ma"],
        )
        message.attach_alternative(
            "<p>Nouvelle connexion a votre compte Mizane.</p>",
            "text/html",
        )
        with mock.patch(CHEMIN_URLOPEN, _urlopen_ok()) as urlopen:
            envoyes = BrevoEmailBackend().send_messages([message])

        self.assertEqual(envoyes, 1)
        charge = json.loads(
            urlopen.call_args.args[0].data.decode("utf-8")
        )
        self.assertEqual(
            charge["sender"], {"email": "mizane.maroc@gmail.com"}
        )
        self.assertEqual(
            charge["textContent"],
            "Nouvelle connexion a votre compte Mizane.",
        )
        self.assertEqual(
            charge["htmlContent"],
            "<p>Nouvelle connexion a votre compte Mizane.</p>",
        )
        self.assertNotIn("cc", charge)
        self.assertNotIn("bcc", charge)
        self.assertNotIn("replyTo", charge)

    def test_erreur_api_fail_silently_true(self):
        message = EmailMessage(
            subject="Test",
            body="Corps",
            from_email="mizane.maroc@gmail.com",
            to=["citoyen@exemple.ma"],
        )
        backend = BrevoEmailBackend(fail_silently=True)
        with mock.patch(CHEMIN_URLOPEN, side_effect=_erreur_api()):
            envoyes = backend.send_messages([message])
        self.assertEqual(envoyes, 0)

    def test_erreur_api_fail_silently_false(self):
        message = EmailMessage(
            subject="Test",
            body="Corps",
            from_email="mizane.maroc@gmail.com",
            to=["citoyen@exemple.ma"],
        )
        backend = BrevoEmailBackend(fail_silently=False)
        with mock.patch(CHEMIN_URLOPEN, side_effect=_erreur_api()):
            with self.assertRaises(urllib.error.HTTPError):
                backend.send_messages([message])

    def test_erreur_reseau_fail_silently_true(self):
        message = EmailMessage(
            subject="Test",
            body="Corps",
            from_email="mizane.maroc@gmail.com",
            to=["citoyen@exemple.ma"],
        )
        backend = BrevoEmailBackend(fail_silently=True)
        with mock.patch(
            CHEMIN_URLOPEN,
            side_effect=urllib.error.URLError("connexion refusee"),
        ):
            envoyes = backend.send_messages([message])
        self.assertEqual(envoyes, 0)

    def test_un_echec_ne_bloque_pas_les_autres(self):
        messages = [
            EmailMessage(
                subject="Premier",
                body="Corps",
                from_email="mizane.maroc@gmail.com",
                to=["un@exemple.ma"],
            ),
            EmailMessage(
                subject="Deuxieme",
                body="Corps",
                from_email="mizane.maroc@gmail.com",
                to=["deux@exemple.ma"],
            ),
        ]
        backend = BrevoEmailBackend(fail_silently=True)
        reponse = mock.MagicMock()
        reponse.__enter__.return_value.read.return_value = b"{}"
        with mock.patch(
            CHEMIN_URLOPEN,
            side_effect=[_erreur_api(), reponse],
        ):
            envoyes = backend.send_messages(messages)
        self.assertEqual(envoyes, 1)
