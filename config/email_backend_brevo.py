"""Backend courriel Brevo par API HTTPS.

Render gratuit bloque le SMTP sortant (ports 25, 465, 587) depuis
septembre 2025 : la connexion reste bloquee et le worker meurt sur
expiration. L'API HTTPS de Brevo passe par le port 443, qui reste
ouvert. Decision de Moulay le 12 decembre 2026 : Brevo gratuit.

La cle API vient de settings.BREVO_API_KEY, lue depuis la variable
d'environnement BREVO_API_KEY en production. Aucun secret dans le
code. Bibliotheque standard seulement (urllib, json) : aucune
dependance supplementaire.

Les pieces jointes ne sont pas gerees : aucun courriel de la
plateforme n'en utilise (mot de passe oublie, alertes de
connexion, notifications de transmission, tous en texte).
"""
import json
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

URL_API_BREVO = "https://api.brevo.com/v3/smtp/email"
DELAI_SECONDES = 10


def _adresse(nom_ou_adresse):
    """Transforme "Nom <adresse>" en dict Brevo {"name", "email"}."""
    nom, adresse = parseaddr(nom_ou_adresse)
    resultat = {"email": adresse}
    if nom:
        resultat["name"] = nom
    return resultat


class BrevoEmailBackend(BaseEmailBackend):
    """Envoie les courriels Django via l'API transactionnelle Brevo."""

    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.api_key = getattr(settings, "BREVO_API_KEY", "")

    def send_messages(self, email_messages):
        envoyes = 0
        for message in email_messages:
            try:
                self._envoyer(message)
            except Exception:
                if not self.fail_silently:
                    raise
            else:
                envoyes += 1
        return envoyes

    def _envoyer(self, message):
        charge = {
            "sender": _adresse(message.from_email),
            "to": [_adresse(adresse) for adresse in message.to],
            "subject": message.subject,
            "textContent": message.body,
        }
        if message.cc:
            charge["cc"] = [_adresse(adresse) for adresse in message.cc]
        if message.bcc:
            charge["bcc"] = [_adresse(adresse) for adresse in message.bcc]
        if message.reply_to:
            charge["replyTo"] = _adresse(message.reply_to[0])
        for contenu, type_mime in getattr(message, "alternatives", []):
            if type_mime == "text/html":
                charge["htmlContent"] = contenu
                break
        requete = urllib.request.Request(
            URL_API_BREVO,
            data=json.dumps(charge).encode("utf-8"),
            headers={
                "api-key": self.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(
            requete, timeout=DELAI_SECONDES
        ) as reponse:
            reponse.read()
