"""Socle partage des textes d interface.

Les libelles de recherche vivent dans recherche.textes et les
libelles d accueil dans parcours.views. Ce module donne aux
templates un point d acces unique, sans dupliquer les traductions
ni changer les cles existantes.
"""


def textes_interface(langue):
    """Textes d en-tete et d accueil pour la langue demandee."""
    from parcours.views import TEXTES_ACCUEIL

    return TEXTES_ACCUEIL.get(langue, TEXTES_ACCUEIL["fr"])


def textes_recherche(langue):
    """Textes de recherche pour la langue demandee."""
    from recherche.textes import textes_langue

    return textes_langue(langue)
