"""Modeles du Passeport de preuves (paquet dev3 n 6).

Objets distincts de dossiers.Passeport (passeport familial et successoral MRE).
Tous les modeles heritent de communs.models.ModeleBase et declarent
DONNEES_PERSONNELLES pour la conformite a la loi 09-08.
"""

from django.core.exceptions import ValidationError
from django.db import models

from communs.models import ModeleBase
from dossiers.donnees_categories_preuves import STATUTS_FIXES


class PasseportPreuves(ModeleBase):
    """Passeport de preuves factuel et documentaire d'un citoyen ou MRE.

    Indique l'etat documentaire des pieces classees et de la chronologie,
    jamais la valeur probante finale ni un horodatage certifie.
    """

    STATUT_BROUILLON = "brouillon"
    STATUT_PRET = "pret"
    STATUT_TRANSMIS = "transmis"
    STATUTS_PASSEPORT = [
        (STATUT_BROUILLON, "Brouillon"),
        (STATUT_PRET, "Prêt"),
        (STATUT_TRANSMIS, "Transmis"),
    ]

    citoyen = models.ForeignKey(
        "comptes.Citoyen",
        on_delete=models.CASCADE,
        related_name="passeports_preuves",
        verbose_name="Citoyen proprietaire",
    )
    titre = models.CharField("Titre", max_length=200)
    type_situation = models.CharField(
        "Type de situation", max_length=120
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passeports_preuves",
        verbose_name="Domaine",
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS_PASSEPORT,
        default=STATUT_BROUILLON,
    )
    dossier_f8 = models.OneToOneField(
        "dossiers.DossierF8",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passeport_preuves",
        verbose_name="Dossier F8 lie",
    )
    consentement_partage = models.BooleanField(
        "Consentement explicite de partage", default=False
    )
    consentement_partage_date = models.DateTimeField(
        "Date et heure du consentement", null=True, blank=True
    )

    DONNEES_PERSONNELLES = [
        "citoyen",
        "titre",
        "type_situation",
        "domaine",
        "dossier_f8",
        "consentement_partage",
        "consentement_partage_date",
    ]

    class Meta:
        verbose_name = "Passeport de preuves"
        verbose_name_plural = "Passeports de preuves"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Passeport de preuves : {self.titre} ({self.statut})"


class FaitChronologique(ModeleBase):
    """Fait enregistre dans l'ordre chronologique au sein d'un PasseportPreuves."""

    passeport = models.ForeignKey(
        "dossiers.PasseportPreuves",
        on_delete=models.CASCADE,
        related_name="faits",
        verbose_name="Passeport de preuves",
    )
    date_fait = models.DateField("Date du fait")
    ordre_affichage = models.PositiveIntegerField(
        "Ordre dans la journee", default=0
    )
    intitule = models.CharField("Intitule", max_length=255)
    description = models.TextField("Description factuelle", blank=True)
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faits_chronologiques",
        verbose_name="Domaine",
    )

    DONNEES_PERSONNELLES = [
        "passeport",
        "date_fait",
        "intitule",
        "description",
        "domaine",
    ]

    class Meta:
        verbose_name = "Fait chronologique"
        verbose_name_plural = "Faits chronologiques"
        ordering = ["date_fait", "ordre_affichage", "cree_le", "pk"]

    def __str__(self):
        return f"{self.date_fait} - {self.intitule}"


class PiecePasseport(ModeleBase):
    """Rattachement d'un fait chronologique a une piece du coffre ou du dossier,
    avec son statut documentaire fixe et sa categorie attendue optionnelle.
    """

    STATUT_CHOICES = [(s, s) for s in STATUTS_FIXES]

    fait = models.ForeignKey(
        "dossiers.FaitChronologique",
        on_delete=models.CASCADE,
        related_name="pieces_liees",
        verbose_name="Fait chronologique",
    )
    piece = models.ForeignKey(
        "dossiers.Piece",
        on_delete=models.CASCADE,
        related_name="rattachements_passeport",
        verbose_name="Piece",
    )
    code_categorie = models.CharField(
        "Code categorie attendue", max_length=120, blank=True
    )
    statut_documentaire = models.CharField(
        "Statut documentaire",
        max_length=40,
        choices=STATUT_CHOICES,
        default="Presente",
    )
    note_documentaire = models.CharField(
        "Note documentaire", max_length=255, blank=True
    )

    DONNEES_PERSONNELLES = [
        "fait",
        "piece",
        "code_categorie",
        "statut_documentaire",
        "note_documentaire",
    ]

    class Meta:
        verbose_name = "Piece rattachee au passeport"
        verbose_name_plural = "Pieces rattachees au passeport"
        ordering = ["cree_le", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["fait", "piece"],
                name="unique_fait_piece_passeport",
            )
        ]

    def clean(self):
        super().clean()
        if self.statut_documentaire not in STATUTS_FIXES:
            raise ValidationError(
                "Statut documentaire invalide : seuls Presente, "
                "A verifier ou A completer et Manquante sont autorises."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.fait} -> {self.piece.nom_fichier} ({self.statut_documentaire})"
