"""Tribunaux : annuaire des juridictions marocaines.

Regle absolue : aucune adresse ni donnee inventee. La base demarre
vide. Une adresse absente s'affiche comme un champ vide, avec la
mention "adresse non verifiee, donnee manquante signalee". Les
tribunaux sont ajoutes uniquement par la commande d'import admin
``importer_tribunaux``, a partir d'un fichier fourni et verifie.
"""
from django.db import models

from communs.models import ModeleBase


class Tribunal(ModeleBase):
    """Un tribunal, avec son type, sa ville et ses coordonnees.

    Donnees publiques. L'adresse et le telephone peuvent etre vides :
    un champ vide signifie que la donnee est absente, jamais qu'elle
    est inconnue au sens d'une valeur par defaut. ``verifie`` est vrai
    seulement quand une source de verification est renseignee.
    """

    TYPE_TPI = "tpi"
    TYPE_COMMERCE = "commerce"
    TYPE_ADMINISTRATIF = "administratif"
    TYPE_PROXIMITE = "proximite"
    TYPE_COUR_APPEL = "cour_appel"
    TYPE_COUR_APPEL_COMMERCIALE = "cour_appel_commerciale"
    TYPE_COUR_APPEL_ADMINISTRATIVE = "cour_appel_administrative"
    TYPE_CASSATION = "cassation"
    TYPES = [
        (TYPE_TPI, "Tribunal de premiere instance"),
        (TYPE_COMMERCE, "Tribunal de commerce"),
        (TYPE_ADMINISTRATIF, "Tribunal administratif"),
        (TYPE_PROXIMITE, "Section de justice de proximite"),
        (TYPE_COUR_APPEL, "Cour d'appel"),
        (TYPE_COUR_APPEL_COMMERCIALE, "Cour d'appel commerciale"),
        (
            TYPE_COUR_APPEL_ADMINISTRATIVE,
            "Cour d'appel administrative",
        ),
        (TYPE_CASSATION, "Cour de cassation"),
    ]

    type_tribunal = models.CharField(
        "Type de tribunal", max_length=40, choices=TYPES
    )
    ville = models.CharField("Ville", max_length=100)
    adresse = models.CharField(
        "Adresse",
        max_length=300,
        blank=True,
        help_text="Vide tant que l'adresse n'a pas ete fournie et "
        "verifiee. Ne jamais remplir par defaut.",
    )
    telephone = models.CharField(
        "Telephone", max_length=30, blank=True
    )
    source_verification = models.CharField(
        "Source de verification",
        max_length=1000,
        blank=True,
        help_text="Par exemple : site du ministere de la Justice, "
        "verifie le 2026-11-18. Vide = donnee non verifiee.",
    )
    verifie = models.BooleanField(
        "Verifie",
        default=False,
        help_text="Vrai seulement quand une source de verification "
        "est renseignee.",
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Tribunal"
        verbose_name_plural = "Tribunaux"
        ordering = ["ville", "type_tribunal"]
        unique_together = ("type_tribunal", "ville")

    def __str__(self):
        return f"{self.get_type_tribunal_display()} de {self.ville}"

    def save(self, *args, **kwargs):
        if self.source_verification and self.adresse:
            self.verifie = True
        elif not self.source_verification:
            self.verifie = False
        super().save(*args, **kwargs)

    @property
    def adresse_affichee(self):
        """Adresse a afficher, ou la mention de donnee manquante."""
        if self.adresse:
            return self.adresse
        return "adresse non verifiee, donnee manquante signalee"
