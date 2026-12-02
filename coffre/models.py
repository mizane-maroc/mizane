"""Modele propre a l'application coffre (Lot 2).

Les modeles Coffre et Piece vivent dans dossiers/models.py (Lot 1)
et ne sont pas modifies ici. Ce module ajoute seulement le lien
entre une piece du coffre et le domaine choisi par l'utilisateur au
moment du depot : le modele Piece du Lot 1 ne porte pas de domaine.
"""
from django.db import models

from communs.models import ModeleBase


class DepotCoffre(ModeleBase):
    """Domaine choisi par l'utilisateur pour une piece du coffre.

    Une piece du coffre porte sa date de depot (Piece.date_depot,
    Lot 1) et son domaine (ce modele). Les deux sont affiches dans
    la liste du coffre.
    """

    piece = models.OneToOneField(
        "dossiers.Piece",
        on_delete=models.CASCADE,
        related_name="depot_coffre",
        verbose_name="Piece",
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.PROTECT,
        related_name="depots_coffre",
        verbose_name="Domaine choisi",
    )

    DONNEES_PERSONNELLES = ["piece", "domaine"]

    class Meta:
        verbose_name = "Depot au coffre-fort"
        verbose_name_plural = "Depots au coffre-fort"

    def __str__(self):
        return f"{self.piece.nom_fichier} ({self.domaine.nom})"
