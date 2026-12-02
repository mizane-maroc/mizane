"""Etiquettes de gabarit du parcours : avertissement permanent.

L'avertissement est lu dans la configuration (Lot 1), jamais
code en dur dans les gabarits.
"""
from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def avertissement_mizane(langue="fr"):
    """Avertissement permanent, dans la langue demandee. Le texte
    vient de la configuration (Lot 1), pas d'une saisie : il est
    rendu tel quel, sans echappement, pour rester lisible."""
    avertissements = settings.MIZANE_AVERTISSEMENT
    texte = avertissements.get(langue, avertissements.get("fr", ""))
    return mark_safe(texte)
