"""Passerelle WhatsApp reelle : API Cloud WhatsApp Business de Meta.

Documentation officielle utilisee :
- demarrage :
  https://developers.facebook.com/docs/whatsapp/cloud-api/get-started
- envoi de messages (reference) :
  https://developers.facebook.com/docs/whatsapp/cloud-api/reference/messages
- templates :
  https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-message-templates
- codes d'erreur :
  https://developers.facebook.com/docs/whatsapp/cloud-api/support/error-codes

Regle Meta centrale, documentee dans ces pages : un message initie
par l'entreprise (comme le rappel J-3, envoye sans que l'utilisateur
vienne de nous ecrire) exige un template approuve par Meta. Un
message libre n'est autorise que dans la fenetre de 24 heures qui
suit un message entrant de l'utilisateur. Cette passerelle envoie
donc toujours un template, jamais un texte libre.

Fonctionnement :
- POST https://graph.facebook.com/<version>/<numero_id>/messages
  avec un jeton Bearer et un corps JSON (messaging_product,
  destinataire en chiffres seuls sans +, type template, nom du
  template, langue, un parametre de corps = le texte du rappel).
- le destinataire est normalise en chiffres seuls (indicatif pays
  inclus, sans +, sans espace, sans tiret), comme l'exige Meta.
- le template par defaut est "mizane_rappel_j3", a creer dans
  WhatsApp Manager en langue "fr", categorie UTILITY, avec un seul
  parametre de corps {{1}} qui recoit le texte du rappel. Il doit
  etre approuve par Meta avant tout envoi reel. Le nom est
  surchargeable par MIZANE_WHATSAPP_TEMPLATE.
- version d'API epinglee : v26.0 (version courante au moment de
  l'ecriture, juillet 2026). La mettre a jour deliberement, jamais
  en suivant une version par defaut.
- sans token configure, envoyer() refuse proprement : jamais
  d'envoi silencieux, jamais de faux succes. Toute erreur HTTP,
  Meta ou reseau est retournee en (False, message), jamais levee.
- urllib de la bibliotheque standard seulement : requests n'est
  pas installe dans la plateforme. Aucune donnee de carte ici.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings

from paiements.services_rappels import (
    PasserelleWhatsApp,
)

VERSION_GRAPH_API = "v26.0"
URL_BASE_GRAPH = "https://graph.facebook.com"
TEMPLATE_DEFAUT = "mizane_rappel_j3"
LANGUE_TEMPLATE = "fr"
DELAI_HTTP_SECONDES = 10


def _extraire_message_erreur_meta(corps):
    """Message d'erreur lisible depuis un corps de reponse Meta.

    Meta renvoie {"error": {"message": "...", "code": ...}}.
    Si le corps n'est pas du JSON exploitable, le texte brut
    (tronque) sert de message. Jamais vide."""
    if not corps:
        return "Erreur Meta sans detail."
    try:
        donnees = json.loads(corps)
    except (ValueError, TypeError):
        texte = corps.decode("utf-8", "replace") if isinstance(
            corps, (bytes, bytearray)
        ) else str(corps)
        return texte.strip()[:200] or "Erreur Meta sans detail."
    if isinstance(donnees, dict):
        erreur = donnees.get("error") or {}
        if isinstance(erreur, dict):
            message = erreur.get("message")
            if message:
                return str(message)[:200]
    return "Erreur Meta sans detail."


class PasserelleWhatsAppCloud(PasserelleWhatsApp):
    """Passerelle WhatsApp par l'API Cloud de Meta.

    Les parametres viennent des reglages Django, eux-memes lus
    dans les variables d'environnement (voir settings_base.py).
    Ils peuvent aussi etre passes au constructeur, ce que les
    tests utilisent. Un parametre None lit le reglage, un
    parametre vide reste vide (refus propre a l'envoi)."""

    def __init__(self, token=None, numero_id=None, template=None):
        if token is None:
            token = getattr(
                settings, "MIZANE_WHATSAPP_TOKEN", ""
            )
        if numero_id is None:
            numero_id = getattr(
                settings, "MIZANE_WHATSAPP_NUMERO_ID", ""
            )
        if template is None:
            template = getattr(
                settings, "MIZANE_WHATSAPP_TEMPLATE", ""
            )
        self.token = token or ""
        self.numero_id = numero_id or ""
        self.template = template or TEMPLATE_DEFAUT

    def envoyer(self, destinataire, message):
        """Envoie le rappel par template Meta. Retourne le tuple
        (succes, erreur), sans jamais lever."""
        if not self.token:
            return (
                False,
                "Jeton WhatsApp non configure "
                "(MIZANE_WHATSAPP_TOKEN).",
            )
        if not self.numero_id:
            return (
                False,
                "Identifiant du numero WhatsApp non configure "
                "(MIZANE_WHATSAPP_NUMERO_ID).",
            )
        if not self.template:
            return (
                False,
                "Template WhatsApp non configure "
                "(MIZANE_WHATSAPP_TEMPLATE).",
            )
        if not destinataire or not str(destinataire).strip():
            return (
                False,
                "Numero destinataire manquant.",
            )
        numero = "".join(
            c for c in str(destinataire) if c.isdigit()
        )
        if not numero:
            return (
                False,
                "Numero destinataire invalide.",
            )
        if not message or not str(message).strip():
            return (
                False,
                "Message vide : rien a envoyer.",
            )
        url = "%s/%s/%s/messages" % (
            URL_BASE_GRAPH,
            VERSION_GRAPH_API,
            self.numero_id,
        )
        corps = {
            "messaging_product": "whatsapp",
            "to": numero,
            "type": "template",
            "template": {
                "name": self.template,
                "language": {"code": LANGUE_TEMPLATE},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {
                                "type": "text",
                                "text": str(message),
                            }
                        ],
                    }
                ],
            },
        }
        requete = urllib.request.Request(
            url,
            data=json.dumps(corps, ensure_ascii=False).encode(
                "utf-8"
            ),
            headers={
                "Authorization": "Bearer %s" % self.token,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                requete, timeout=DELAI_HTTP_SECONDES
            ) as reponse:
                statut = getattr(
                    reponse, "status", None
                ) or reponse.getcode()
                brut = reponse.read()
        except urllib.error.HTTPError as exc:
            try:
                brut_erreur = exc.read()
            except Exception:
                brut_erreur = b""
            detail = _extraire_message_erreur_meta(brut_erreur)
            return (
                False,
                "Meta HTTP %s : %s" % (exc.code, detail),
            )
        except urllib.error.URLError as exc:
            raison = getattr(exc, "reason", None) or exc
            return (
                False,
                "Erreur reseau WhatsApp : %s" % raison,
            )
        except Exception as exc:
            return (
                False,
                "Echec envoi WhatsApp : %s"
                % (str(exc) or "erreur inconnue"),
            )
        if statut not in (200, 201):
            return (
                False,
                "Meta HTTP %s : statut inattendu." % statut,
            )
        try:
            donnees = json.loads(
                brut.decode("utf-8") if brut else "{}"
            )
        except ValueError:
            return (
                False,
                "Reponse Meta illisible : envoi non confirme.",
            )
        messages = donnees.get("messages") or []
        if messages and messages[0].get("id"):
            return (True, "")
        return (
            False,
            "Reponse Meta sans identifiant de message : "
            "envoi non confirme.",
        )


def passerelle_whatsapp_configuree():
    """Fabrique : instance Cloud si le token est configure,
    sinon l'instance abstraite (qui leve NotImplementedError,
    trace FAILED par executer_rappel_j3, puis SMS en secours).

    Seul le token decide ici, comme demande : un token present
    sans numero donne une instance Cloud dont envoyer() refuse
    proprement en nommant le reglage manquant."""
    token = getattr(settings, "MIZANE_WHATSAPP_TOKEN", "")
    if token:
        return PasserelleWhatsAppCloud()
    return PasserelleWhatsApp()
