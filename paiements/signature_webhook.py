"""Signature HMAC-SHA256 des webhooks de paiement. Aucun import
Django, pour pouvoir signer et verifier hors de Django aussi.

Schema PROVISOIRE (HMAC maison, bac a sable) : jamais en
production. Le vrai schema CMI sera branche avec les cles reelles
apres la creation de la societe et l'affiliation CMI.

POINT DE REMPLACEMENT UNIQUE : la fonction creer_verificateur
ci-dessous est le seul endroit a modifier au moment du
branchement CMI. Elle renvoie aujourd'hui
VerificateurHMACProvisoire ; elle renverra VerificateurCMI
quand l'affiliation aura fourni la documentation (voir la
docstring de VerificateurCMI). Aucun autre fichier n'a besoin
de changer pour la verification de signature : le service
(paiements.services_webhook) passe par cette interface, et les
fonctions signer et verifier restent des facades minces vers
l'implementation provisoire, pour ne rien casser.

Ce que l'affiliation CMI devra fournir avant le branchement :
- societe creee (immatriculation) et compte bancaire ouvert ;
- contrat marchand CMI signe ;
- cles et secret de signature remis par CMI ;
- documentation d'affiliation CMI : format de la signature,
  nom de l'en-tete qui la porte, algorithme, endpoint de
  notification (URL de retour) et champs du corps a signer.
"""
import hashlib
import hmac


def _en_octets(valeur):
    """Valeur en octets : octets tels quels, texte en UTF-8."""
    if isinstance(valeur, bytes):
        return valeur
    return str(valeur).encode("utf-8")


class VerificateurSignature:
    """Interface de verification de signature de webhook.

    Une seule methode : verifier(corps, signature) -> bool.
    Le secret est fourni au constructeur. Le service
    paiements.services_webhook ne connait que cette interface :
    il ne sait pas quel algorithme est utilise.
    """

    def verifier(self, corps, signature):
        """Vrai si la signature correspond au corps."""
        raise NotImplementedError(
            "VerificateurSignature est une interface : utiliser "
            "une implementation concrete."
        )


class VerificateurHMACProvisoire(VerificateurSignature):
    """Implementation PROVISOIRE (HMAC maison, bac a sable).

    Jamais en production. Le prefixe "sha256=" est accepte.
    Faux si le secret ou la signature est vide.
    """

    def __init__(self, secret):
        self.secret = secret

    def verifier(self, corps, signature):
        """Vrai si la signature HMAC-SHA256 correspond au corps."""
        if not self.secret or not signature:
            return False
        candidate = str(signature).strip()
        if candidate.lower().startswith("sha256="):
            candidate = candidate[7:]
        return hmac.compare_digest(
            signer(self.secret, corps), candidate.lower()
        )


class VerificateurCMI(VerificateurSignature):
    """Verificateur du vrai schema CMI : NON IMPLEMENTE.

    En attente de l'affiliation CMI (societe + compte bancaire
    + contrat marchand). CMI devra fournir, dans sa
    documentation d'affiliation :
    1. le format de la signature (hexadecimal, base64, autre) ;
    2. le nom de l'en-tete HTTP qui porte la signature ;
    3. l'algorithme (HMAC-SHA256, RSA, autre) ;
    4. les champs du corps a signer (corps brut, champs
       concatenes, ordre et separateur) ;
    5. l'endpoint de notification (URL de retour) ;
    6. les cles et le secret de signature.
    Tant que ces elements manquent, verifier leve
    NotImplementedError. Au branchement, implementer verifier
    ici, puis faire pointer creer_verificateur vers cette
    classe : aucune autre modification de code n'est requise
    pour la verification.
    """

    def __init__(self, secret):
        self.secret = secret

    def verifier(self, corps, signature):
        """Non implemente : affiliation CMI en attente."""
        raise NotImplementedError(
            "VerificateurCMI non implemente : l'affiliation CMI "
            "doit fournir la documentation d'affiliation, le "
            "format de la signature, le nom de l'en-tete, "
            "l'algorithme, l'endpoint de notification et les "
            "cles de signature."
        )


def creer_verificateur(secret):
    """POINT DE REMPLACEMENT UNIQUE pour le branchement CMI.

    Renvoie aujourd'hui le verificateur provisoire. Au moment
    du branchement, remplacer cette seule ligne par :
    return VerificateurCMI(secret)
    Aucun autre fichier ne change pour la verification.
    """
    return VerificateurHMACProvisoire(secret)


def signer(secret, corps):
    """HMAC-SHA256 hexadecimal du corps brut.

    Facade mince vers l'implementation provisoire, conservee
    pour ne rien casser (tests et service existants).
    """
    return hmac.new(
        _en_octets(secret), _en_octets(corps), hashlib.sha256
    ).hexdigest()


def verifier(secret, corps, signature):
    """Vrai si la signature correspond au corps avec ce secret.
    Le prefixe "sha256=" est accepte. Faux si le secret ou la
    signature est vide.

    Facade mince vers VerificateurHMACProvisoire, conservee
    pour ne rien casser. Le service utilise creer_verificateur
    et l'interface VerificateurSignature.
    """
    return VerificateurHMACProvisoire(secret).verifier(
        corps, signature
    )
