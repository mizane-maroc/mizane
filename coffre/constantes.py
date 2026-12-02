"""Regles du coffre-fort (Lot 2).

Limite de taille et formats acceptes : definis ici, affiches avant
le depot, et controles a chaque depot. Ces valeurs sont des decisions
de produit a valider par Moulay : le cahier des charges ne les
fixait pas (architecture, section 6 : limite non definie, a definir
dans la specification du coffre-fort).

Stockage : les fichiers sont ranges dans un repertoire prive par
utilisateur (media/pieces/coffre-prive/<id utilisateur>/). Ils ne
sont servis que par la vue authentifiee de telechargement, jamais
par une URL publique directe. En production, le repertoire media ne
doit pas etre expose par le serveur web. Le chiffrement au repos
repose sur le volume chiffre de l'hebergeur au Maroc.
"""
from django.conf import settings

# Taille maximale d'une piece : 10 Mo.
TAILLE_MAX_OCTETS = 10 * 1024 * 1024
TAILLE_MAX_LIBELLE = "10 Mo"

# Formats acceptes, en minuscules, sans le point.
FORMATS_ACCEPTES = {"pdf", "jpg", "jpeg", "png", "doc", "docx", "txt"}

# Nombre maximal de pieces par coffre : 100.
NOMBRE_MAX_PIECES = 100

# Repertoire prive par utilisateur, sous le repertoire pieces/ du
# champ fichier de dossiers.Piece (upload_to="pieces/").
SOUS_REPERTOIRE_PRIVE = "coffre-prive"


def chemin_prive(utilisateur_id, nom_fichier):
    """Chemin relatif de stockage, prive par utilisateur."""
    return f"{SOUS_REPERTOIRE_PRIVE}/{utilisateur_id}/{nom_fichier}"


def taille_max_octets():
    """Limite de taille, surchargeable par settings si besoin."""
    return getattr(
        settings, "MIZANE_COFFRE_TAILLE_MAX_OCTETS", TAILLE_MAX_OCTETS
    )


def formats_acceptes():
    """Formats acceptes, surchargeables par settings si besoin."""
    return getattr(
        settings, "MIZANE_COFFRE_FORMATS_ACCEPTES", FORMATS_ACCEPTES
    )
