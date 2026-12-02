"""Passerelle SMS reelle AdaSMS (chantier 2).

Branche la passerelle abstraite PasserelleSMS sur l'API AdaSMS
(documentation officielle : https://www.adasms.ma/docs/) :
POST {base}/v1/messages, en-tete X-API-Key, corps JSON avec les
champs to, text, from (facultatif) et type. Reponse 202 avec
success vrai et status sent ou queued en cas d'envoi accepte.
Numeros marocains uniquement, facturation par segment, tarif
connu 0,49 DH HT par SMS (1 segment).

Sans identifiants configures, envoyer() refuse proprement et
retourne (False, message explicite) : jamais d'envoi silencieux,
jamais de faux succes. Toute erreur HTTP, reseau ou fournisseur
retourne (False, message d'erreur) sans lever. Aucun envoi reel
n'a lieu tant que le compte AdaSMS n'existe pas (apres la
creation de la societe) : URL et cle API se definissent par
variable d'environnement, jamais en dur ici.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings

from paiements.services_rappels import PasserelleSMS

DELAI_REQUETE_SECONDES = 15
CHEMIN_ENVOI = "/messages"
TYPE_MESSAGE = "transactional"
STATUTS_ACCEPTES = ("sent", "queued")

MESSAGE_NON_CONFIGURE = (
    "AdaSMS non configure : definissez MIZANE_ADASMS_URL et "
    "MIZANE_ADASMS_CLE_API."
)


def _detail_erreur(donnees):
    """Detail d'erreur lisible a partir d'un corps JSON AdaSMS :
    code stable entre parentheses si present, puis le message du
    fournisseur. Retourne une chaine vide si rien n'est lisible."""
    if not isinstance(donnees, dict):
        return ""
    code = donnees.get("code") or ""
    message = donnees.get("message") or ""
    if code and message:
        return "%s : %s" % (code, message)
    return code or message


def _lire_corps_json(corps):
    """Decode un corps de reponse en JSON. Retourne un
    dictionnaire vide si le corps est vide ou illisible."""
    if not corps:
        return {}
    try:
        donnees = json.loads(corps.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return {}
    return donnees if isinstance(donnees, dict) else {}


class PasserelleSMSAdaSMS(PasserelleSMS):
    """Envoi de SMS par l'API AdaSMS. Les parametres viennent des
    reglages Django (MIZANE_ADASMS_URL, MIZANE_ADASMS_CLE_API,
    MIZANE_ADASMS_EXPEDITEUR) sauf s'ils sont passes en argument,
    ce qui sert aux tests. L'expediteur (Sender ID) n'est envoye
    que s'il est renseigne."""

    def __init__(self, url=None, cle_api=None, expediteur=None):
        self.url_base = (
            url
            if url is not None
            else getattr(settings, "MIZANE_ADASMS_URL", "")
        )
        self.cle_api = (
            cle_api
            if cle_api is not None
            else getattr(settings, "MIZANE_ADASMS_CLE_API", "")
        )
        self.expediteur = (
            expediteur
            if expediteur is not None
            else getattr(settings, "MIZANE_ADASMS_EXPEDITEUR", "")
        )
        self.url_base = (self.url_base or "").strip()
        self.cle_api = (self.cle_api or "").strip()
        self.expediteur = (self.expediteur or "").strip()

    @property
    def est_configuree(self):
        """Vrai si l'URL de base et la cle API sont renseignees."""
        return bool(self.url_base and self.cle_api)

    def envoyer(self, destinataire, message):
        """Envoie le SMS par POST /v1/messages. Retourne le tuple
        (succes, erreur) : (True, "") si l'envoi est accepte
        (status sent ou queued), sinon (False, message d'erreur).
        Ne leve jamais."""
        if not self.est_configuree:
            return (False, MESSAGE_NON_CONFIGURE)
        if not destinataire or not str(destinataire).strip():
            return (False, "AdaSMS : aucun numero destinataire.")
        if not message or not str(message).strip():
            return (False, "AdaSMS : message vide, rien a envoyer.")
        donnees = {
            "to": str(destinataire).strip(),
            "text": str(message),
            "type": TYPE_MESSAGE,
        }
        if self.expediteur:
            donnees["from"] = self.expediteur
        url = self.url_base.rstrip("/") + CHEMIN_ENVOI
        requete = urllib.request.Request(
            url,
            data=json.dumps(donnees).encode("utf-8"),
            headers={
                "X-API-Key": self.cle_api,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                requete, timeout=DELAI_REQUETE_SECONDES
            ) as reponse:
                corps = reponse.read()
                statut_http = getattr(reponse, "status", 0)
        except urllib.error.HTTPError as exc:
            try:
                corps = exc.read()
            except Exception:
                corps = b""
            detail = _detail_erreur(_lire_corps_json(corps))
            if not detail:
                detail = (
                    "Echec de l'envoi (HTTP %s)." % exc.code
                )
            return (
                False,
                "AdaSMS (HTTP %s) : %s" % (exc.code, detail),
            )
        except Exception as exc:
            detail = str(exc) or "Echec sans message d'erreur."
            return (False, "AdaSMS : %s" % detail)
        donnees_reponse = _lire_corps_json(corps)
        if statut_http not in (200, 201, 202):
            detail = _detail_erreur(donnees_reponse)
            if not detail:
                detail = (
                    "Echec de l'envoi (HTTP %s)." % statut_http
                )
            return (
                False,
                "AdaSMS (HTTP %s) : %s" % (statut_http, detail),
            )
        if donnees_reponse.get("success") is True and (
            donnees_reponse.get("status") in STATUTS_ACCEPTES
        ):
            return (True, "")
        detail = _detail_erreur(donnees_reponse)
        if not detail:
            detail = "Echec de l'envoi, reponse fournisseur illisible."
        return (False, "AdaSMS : %s" % detail)


def passerelle_sms_configuree():
    """Fabrique : retourne l'instance AdaSMS si ses identifiants
    sont configures, sinon l'instance abstraite PasserelleSMS()
    (dont l'envoi leve NotImplementedError, trace FAILED par
    l'executeur de rappels, jamais de faux succes)."""
    passerelle = PasserelleSMSAdaSMS()
    if passerelle.est_configuree:
        return passerelle
    return PasserelleSMS()
