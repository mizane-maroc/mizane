"""Formulaire de depot d'une piece au coffre-fort."""
from django import forms

from coffre.constantes import (
    TAILLE_MAX_LIBELLE,
    formats_acceptes,
    taille_max_octets,
)
from corpus.models import Domaine


class ChampFichierTraduit(forms.FileInput):
    """Champ fichier au libelle traduit (lot 1, 2026-12-07) :
    le bouton natif "Choose File" du navigateur est remplace
    par un libelle traduit par le middleware."""

    template_name = "coffre/widgets/champ_fichier.html"


class DepotPieceForm(forms.Form):
    """Depot : fichier, domaine choisi, nature facultative.

    Les limites sont affichees dans l'aide du champ fichier, avant
    le depot, et controlees ici : format refuse ou fichier trop
    lourd, le depot est refuse avec un message clair.
    """

    fichier = forms.FileField(
        label="Fichier a deposer",
        widget=ChampFichierTraduit(),
        help_text=(
            "Taille maximale : " + TAILLE_MAX_LIBELLE + ". Formats "
            "acceptes : PDF, JPG, JPEG, PNG, DOC, DOCX, TXT."
        ),
    )
    domaine = forms.ModelChoiceField(
        label="Domaine juridique de la piece",
        queryset=Domaine.objects.all().order_by("nom"),
        empty_label="Choisir un domaine",
    )
    nature = forms.CharField(
        label="Nature de la piece (facultatif)",
        max_length=200,
        required=False,
        help_text="Par exemple : contrat, facture, courrier.",
    )

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        nom = fichier.name or ""
        extension = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
        if extension not in formats_acceptes():
            raise forms.ValidationError(
                "Format non accepte. Formats acceptes : PDF, JPG, "
                "JPEG, PNG, DOC, DOCX, TXT."
            )
        if fichier.size > taille_max_octets():
            raise forms.ValidationError(
                "Fichier trop lourd. Taille maximale : "
                + TAILLE_MAX_LIBELLE
                + "."
            )
        return fichier
