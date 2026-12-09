"""Filtres de presentation partages par tous les gabarits Mizane.

- gras_markdown : rend le gras Markdown (**texte**) sans jamais
  laisser passer de HTML saisi (echappement d'abord).
- date_langue : formate une date selon la langue choisie
  (jj/mm/aaaa en fr, ar et dar ; mm/jj/aaaa en en).
- nettoyer : affiche un champ texte court sans representation
  de liste (une ligne corrompue en base "['hamza ']" s'affiche
  "hamza", sans toucher a la base).
- barreau_affiche : n'affiche un barreau que s'il ressemble a
  un vrai barreau marocain (liste fermee des 17 barreaux),
  sinon renvoie "" pour afficher « Barreau non renseigné ».
"""
import re
from datetime import date, datetime

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from comptes.models import nettoyer_texte_simple

register = template.Library()

_GRAS = re.compile(r"\*\*(.+?)\*\*")


@register.filter(name="gras_markdown")
def gras_markdown(valeur):
    """Echappe le texte puis rend **gras** en <strong>."""
    texte = escape(str(valeur or ""))
    return mark_safe(_GRAS.sub(r"<strong>\1</strong>", texte))


@register.filter(name="nettoyer")
def nettoyer(valeur):
    """Affiche un champ texte court sans representation de liste.

    Une ligne deja corrompue en base ("['hamza ']") s'affiche
    proprement ("hamza"), sans toucher a la base. Les valeurs
    propres passent telles quelles.
    """
    return nettoyer_texte_simple(valeur)


@register.filter(name="barreau_affiche")
def barreau_affiche(valeur):
    """Affiche un barreau seulement s'il ressemble a un vrai
    barreau marocain (liste fermee des 17 barreaux). Sinon ""
    : le gabarit affiche alors « Barreau non renseigné », sans
    jamais inventer un barreau ni toucher a la base.
    """
    from comptes.services_annuaire import barreau_affiche as _barreau_affiche

    return _barreau_affiche(valeur)


_FORMATS_DATE = {
    "fr": "%d/%m/%Y",
    "ar": "%d/%m/%Y",
    "dar": "%d/%m/%Y",
    "en": "%m/%d/%Y",
}


@register.filter(name="date_langue")
def date_langue(valeur, langue="fr"):
    """Formate une date (ou une chaine aaaa-mm-jj) selon la langue."""
    if valeur is None or valeur == "":
        return ""
    if isinstance(valeur, str):
        for format_entree in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                valeur = datetime.strptime(valeur, format_entree).date()
                break
            except ValueError:
                continue
        else:
            return str(valeur)
    if isinstance(valeur, datetime):
        valeur = valeur.date()
    if not isinstance(valeur, date):
        return str(valeur)
    return valeur.strftime(_FORMATS_DATE.get(langue or "fr", "%d/%m/%Y"))
