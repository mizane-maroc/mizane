"""Validateurs centraux Mizane : 0 tiret et URL BO officielle.

Point P1.5 du cahier des charges d'integration.

Regles :
- Le tiret cadratin (U+2014) et le demi-cadratin (U+2013) sont
  interdits partout dans les contenus de la plateforme. Les deux
  caracteres sont ecrits ici en echappement Unicode pour que ce
  fichier lui-meme ne les contienne pas.
- Une URL du Bulletin officiel n'est acceptee que si son hote est
  EXACTEMENT sgg.gov.ma ou www.sgg.gov.ma : les deux hotes sont
  officiels (le generateur Pacte de la plateforme construit ses
  URL avec www.sgg.gov.ma). Un simple test de prefixe laisserait
  passer des pieges (sgg.gov.ma2004, fake-sgg.gov.ma,
  sgg.gov.ma.evil.com, www.sgg.gov.ma.evil.com) : on compare donc
  le hostname renvoye par urlparse, apres normalisation en
  minuscules, a l'ensemble des hotes autorises.
- Aucun tiret cadratin ni demi-cadratin n'est accepte dans une URL.
"""
from urllib.parse import urlparse

from django.core.exceptions import ValidationError

TIRET_CADRATIN = "\u2014"
TIRET_DEMI_CADRATIN = "\u2013"
TIRETS_INTERDITS = (TIRET_CADRATIN, TIRET_DEMI_CADRATIN)

HOTE_BO_OFFICIEL = "sgg.gov.ma"
HOTES_BO_OFFICIELS = frozenset({"sgg.gov.ma", "www.sgg.gov.ma"})
SCHEMAS_BO_AUTORISES = ("http", "https")


def _contient_tiret_interdit(texte):
    """Vrai si le texte contient un tiret cadratin ou demi-cadratin."""
    return TIRET_CADRATIN in texte or TIRET_DEMI_CADRATIN in texte


def verifier_zero_tiret_texte(valeur):
    """Refuse un texte qui contient un tiret cadratin ou demi-cadratin.

    Renvoie la valeur telle quelle quand elle est propre.
    None passe tel quel (champ vide). Une valeur qui n'est pas une
    chaine leve TypeError : ce validateur ne s'applique qu'au texte.
    """
    if valeur is None:
        return None
    if not isinstance(valeur, str):
        raise TypeError(
            "verifier_zero_tiret_texte attend une chaine de caracteres."
        )
    if _contient_tiret_interdit(valeur):
        raise ValidationError(
            "Tiret cadratin ou demi-cadratin interdit dans le contenu."
        )
    return valeur


def verifier_zero_tiret_json(valeur):
    """Refuse un tiret interdit dans une structure JSON, recursivement.

    Parcourt les chaines, les dictionnaires (cles ET valeurs), les
    listes et les tuples. Les autres types (nombres, booleens, None)
    passent tels quels. Renvoie la valeur telle quelle quand elle
    est propre.
    """
    if isinstance(valeur, str):
        return verifier_zero_tiret_texte(valeur)
    if isinstance(valeur, dict):
        for cle, sous_valeur in valeur.items():
            verifier_zero_tiret_json(cle)
            verifier_zero_tiret_json(sous_valeur)
        return valeur
    if isinstance(valeur, (list, tuple)):
        for element in valeur:
            verifier_zero_tiret_json(element)
        return valeur
    return valeur


def verifier_url_bo_officielle(url):
    """Valide une URL du Bulletin officiel (sgg.gov.ma).

    L'URL est obligatoire. Le schema doit etre http ou https.
    L'hote doit etre EXACTEMENT sgg.gov.ma ou www.sgg.gov.ma
    (comparaison du hostname renvoye par urlparse, jamais un test
    de prefixe). Tout tiret cadratin ou demi-cadratin dans l'URL
    est refuse. Renvoie l'URL nettoyee (espaces retires) quand
    elle est valide.
    """
    if url is None or not isinstance(url, str) or not url.strip():
        raise ValidationError("URL du Bulletin officiel obligatoire.")
    url = url.strip()
    if _contient_tiret_interdit(url):
        raise ValidationError(
            "Tiret cadratin ou demi-cadratin interdit dans l'URL."
        )
    try:
        decoupee = urlparse(url)
    except ValueError:
        raise ValidationError("URL du Bulletin officiel invalide.")
    if decoupee.scheme.lower() not in SCHEMAS_BO_AUTORISES:
        raise ValidationError(
            "URL du Bulletin officiel : schema http ou https attendu."
        )
    hote = (decoupee.hostname or "").lower()
    if hote not in HOTES_BO_OFFICIELS:
        raise ValidationError(
            "URL du Bulletin officiel : hote sgg.gov.ma ou "
            "www.sgg.gov.ma attendu."
        )
    return url
