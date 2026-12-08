"""Double authentification TOTP (RFC 6238), bibliotheque standard
seulement : hmac, hashlib, base64, secrets, time.

Regles (decision Lot 1 n. 7 tranchee par Moulay le 18 novembre
2026) : 2FA obligatoire pour les admins et les avocats des
paliers 2 et 3, optionnelle pour les citoyens. Le code a 6
chiffres change toutes les 30 secondes, comme Google
Authenticator et les autres applications TOTP.

Stockage du secret : le secret n'est jamais stocke en clair en
base. Il est chiffre avec un flux de cle derive de
settings.SECRET_KEY (SHA-256, sel aleatoire par secret) et
dechiffre seulement au moment de verifier un code. Sans la cle
secrete Django, le champ en base ne permet pas de generer un
code. Le secret n'est jamais renvoye dans une reponse JSON, sauf
le code manuel affiche une seule fois sur la page de
configuration, au moment de l'activation.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from django.conf import settings

PERIODE_SECONDES = 30
CHIFFRES = 6
FENETRE_PAS = 1
EMETTEUR = "Mizane"


def generer_secret():
    """Nouveau secret TOTP aleatoire, en base32 (20 octets)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii")


def url_otpauth(secret, courriel):
    """URL otpauth a afficher en QR code (ou a saisir a la main
    avec le code manuel, qui est le secret lui-meme)."""
    libelle = quote(f"{EMETTEUR}:{courriel}")
    emetteur = quote(EMETTEUR)
    return (
        f"otpauth://totp/{libelle}?secret={secret}"
        f"&issuer={emetteur}&algorithm=SHA1"
        f"&digits={CHIFFRES}&period={PERIODE_SECONDES}"
    )


def formater_secret(secret):
    """Secret TOTP lisible, groupe par 4 caracteres.

    Lot 1 (2026-12-07) : l'URI otpauth brute ne s'affiche plus
    dans l'interface. L'utilisateur scanne le QR code, ou saisit
    ce secret formate a la main dans son application.
    """
    propre = (secret or "").replace(" ", "").replace("-", "")
    return " ".join(
        propre[index : index + 4] for index in range(0, len(propre), 4)
    )


def qr_code_base64(url_otpauth):
    """QR code PNG de l'URL otpauth, en base64 pour l'img.

    L'URL elle-meme n'est jamais affichee : elle est portee par
    le QR code que l'application d'authentification scanne.
    """
    import base64
    import io

    import qrcode

    code = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    code.add_data(url_otpauth)
    code.make(fit=True)
    image = code.make_image(fill_color="black", back_color="white")
    tampon = io.BytesIO()
    image.save(tampon, format="PNG")
    return base64.b64encode(tampon.getvalue()).decode("ascii")


def _code_pour_compteur(secret, compteur):
    """Code a 6 chiffres pour un compteur de pas de 30 secondes
    (RFC 4226, troncature dynamique, HMAC-SHA1)."""
    cle = base64.b32decode(secret, casefold=True)
    message = struct.pack(">Q", compteur)
    resume = hmac.new(cle, message, hashlib.sha1).digest()
    decalage = resume[-1] & 0x0F
    valeur = struct.unpack(
        ">I", resume[decalage : decalage + 4]
    )[0] & 0x7FFFFFFF
    return str(valeur % (10**CHIFFRES)).zfill(CHIFFRES)


def generer_code(secret, moment=None):
    """Code valable a l'instant donne (par defaut maintenant)."""
    if moment is None:
        moment = time.time()
    compteur = int(moment // PERIODE_SECONDES)
    return _code_pour_compteur(secret, compteur)


def verifier_code(secret, code, moment=None):
    """Vrai si le code correspond au pas courant ou a un pas
    voisin (fenetre de plus ou moins 1 pas, pour l'horloge du
    telephone). Comparaison en temps constant."""
    if secret is None or code is None:
        return False
    code = str(code).strip()
    if len(code) != CHIFFRES or not code.isdigit():
        return False
    if moment is None:
        moment = time.time()
    compteur = int(moment // PERIODE_SECONDES)
    for decalage in range(-FENETRE_PAS, FENETRE_PAS + 1):
        attendu = _code_pour_compteur(secret, compteur + decalage)
        if hmac.compare_digest(attendu, code):
            return True
    return False


def _flux_cle(cle, sel, longueur):
    """Flux d'octets pseudo-aleatoires derives de la cle et du
    sel, par blocs SHA-256 numerotes (deterministe)."""
    sortie = b""
    compteur = 0
    while len(sortie) < longueur:
        sortie += hashlib.sha256(
            cle + sel + compteur.to_bytes(4, "big")
        ).digest()
        compteur += 1
    return sortie[:longueur]


def chiffrer_secret(secret):
    """Chiffre le secret avec un flux derive de SECRET_KEY.
    Renvoie sel_hex:chiffre_hex. Sans SECRET_KEY, le contenu
    est illisible."""
    cle = hashlib.sha256(
        str(settings.SECRET_KEY).encode("utf-8")
    ).digest()
    sel = secrets.token_bytes(16)
    donnees = secret.encode("utf-8")
    flux = _flux_cle(cle, sel, len(donnees))
    chiffre = bytes(a ^ b for a, b in zip(donnees, flux))
    return sel.hex() + ":" + chiffre.hex()


def dechiffrer_secret(valeur_chiffree):
    """Inverse de chiffrer_secret. Renvoie None si le format
    est invalide."""
    if not valeur_chiffree or ":" not in valeur_chiffree:
        return None
    try:
        sel_hex, chiffre_hex = valeur_chiffree.split(":", 1)
        sel = bytes.fromhex(sel_hex)
        chiffre = bytes.fromhex(chiffre_hex)
    except ValueError:
        return None
    cle = hashlib.sha256(
        str(settings.SECRET_KEY).encode("utf-8")
    ).digest()
    flux = _flux_cle(cle, sel, len(chiffre))
    clair = bytes(a ^ b for a, b in zip(chiffre, flux))
    try:
        return clair.decode("utf-8")
    except UnicodeDecodeError:
        return None
