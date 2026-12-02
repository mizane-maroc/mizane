"""Modeles communs : base abstraite de toutes les entites Mizane.

Chaque entite porte un identifiant unique (cle primaire Django), une
date de creation et une date de derniere modification (architecture,
section 3.1). Chaque modele declare l'attribut de classe
``DONNEES_PERSONNELLES`` qui liste ses champs de donnees personnelles
au sens de la loi 09-08, ou une liste vide pour les donnees publiques.
"""
from django.db import models


class ModeleBase(models.Model):
    """Base abstraite : horodatage et marquage loi 09-08."""

    cree_le = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Cree le",
    )
    modifie_le = models.DateTimeField(
        auto_now=True,
        verbose_name="Modifie le",
    )

    # Champs de donnees personnelles (loi 09-08) de ce modele.
    # Liste vide = aucune donnee personnelle, donnees publiques.
    DONNEES_PERSONNELLES = []

    class Meta:
        abstract = True
