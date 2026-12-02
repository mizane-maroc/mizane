"""Modeles de l'application alertes (lot 2, F4).

L'alerte elle-meme est dossiers.AlerteDelai, creee au lot 1 et
reutilisee telle quelle (aucune recreation, aucune modification de
dossiers/models.py). Ce module ajoute seulement le detail de la
saisie utilisateur, que le modele du lot 1 ne peut pas stocker :
type de delai saisi, date de depart, duree, date limite saisie
avant report, et mention du report. Aucun delai legal n'est code
en dur : le type de delai est un texte libre saisi par
l'utilisateur.
"""
from django.db import models

from communs.models import ModeleBase


class DetailDelai(ModeleBase):
    """Detail de la saisie d'un delai par l'utilisateur, rattache a
    une AlerteDelai du lot 1. Conserve ce que l'utilisateur a
    saisi (type, date de depart ou date limite) et le resultat du
    calcul (date retenue apres report, mention du report)."""

    alerte = models.OneToOneField(
        "dossiers.AlerteDelai",
        on_delete=models.CASCADE,
        related_name="detail",
        verbose_name="Alerte delai",
    )
    type_delai = models.CharField(
        "Type de delai (saisi par l'utilisateur)",
        max_length=100,
        help_text="Texte libre saisi par l'utilisateur, par "
        "exemple recours, reponse, depot. Aucune liste fermee : "
        "les delais types ne sont pas inventes par la plateforme.",
    )
    date_depart = models.DateField(
        "Date de depart saisie",
        null=True,
        blank=True,
        help_text="Renseignee quand la date limite est calculee "
        "a partir d'une date de depart et d'une duree.",
    )
    duree_jours = models.PositiveIntegerField(
        "Duree saisie (jours)",
        null=True,
        blank=True,
    )
    date_limite_saisie = models.DateField(
        "Date limite avant report",
        null=True,
        blank=True,
        help_text="Date limite telle que saisie, ou calculee "
        "avant le report au premier jour ouvrable suivant.",
    )
    reporte = models.BooleanField(
        "Report au premier jour ouvrable applique",
        default=False,
    )
    mention_report = models.TextField(
        "Mention du report affichee",
        blank=True,
        help_text="Mention affichee quand la date limite tombe "
        "un samedi, un dimanche ou un jour ferie fixe.",
    )

    DONNEES_PERSONNELLES = [
        "type_delai",
        "date_depart",
        "date_limite_saisie",
    ]

    class Meta:
        verbose_name = "Detail de delai"
        verbose_name_plural = "Details de delais"

    def __str__(self):
        return f"Detail de {self.alerte.libelle} ({self.type_delai})"
