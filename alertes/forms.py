"""Formulaire de saisie d'un delai (F4, lot 2).

L'utilisateur saisit son propre delai : libelle, type de delai
(texte libre), puis soit une date limite directe, soit une date
de depart et une duree en jours. Aucune liste fermee de delais
types : les delais legaux ne sont pas inventes par la plateforme.
La date limite retenue est calculee par alertes.services (report
au premier jour ouvrable suivant si besoin) et exposee sur le
formulaire apres validation.
"""
from django import forms
from django.core.exceptions import ValidationError

from dossiers.models import DossierF8

from . import services


class DelaiForm(forms.Form):
    """Saisie d'un delai par l'utilisateur, avec calcul de
    l'echeance."""

    libelle = forms.CharField(
        label="Libelle du delai",
        max_length=200,
        help_text="Par exemple : reponse a la mise en demeure.",
    )
    type_delai = forms.CharField(
        label="Type de delai",
        max_length=100,
        help_text="Texte libre, par exemple recours, reponse, "
        "depot. Aucun delai type n'est propose par la plateforme.",
    )
    date_depart = forms.DateField(
        label="Date de depart (si la date limite est a calculer)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    duree_jours = forms.IntegerField(
        label="Duree (jours)",
        required=False,
        min_value=1,
        help_text="Nombre de jours a partir de la date de depart.",
    )
    date_limite = forms.DateField(
        label="Date limite (si elle est connue directement)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Saisissez soit une date limite, soit une date "
        "de depart et une duree, pas les deux.",
    )
    dossier = forms.ModelChoiceField(
        label="Dossier lie (facultatif)",
        queryset=DossierF8.objects.none(),
        required=False,
        empty_label="Aucun dossier lie",
    )

    def __init__(self, *args, avocat=None, **kwargs):
        super().__init__(*args, **kwargs)
        if avocat is not None:
            self.fields["dossier"].queryset = DossierF8.objects.filter(
                avocat=avocat
            ).order_by("-date_envoi")

    def clean(self):
        donnees = super().clean()
        depart = donnees.get("date_depart")
        duree = donnees.get("duree_jours")
        limite = donnees.get("date_limite")
        par_calcul = depart is not None or duree is not None
        if limite is not None and par_calcul:
            raise ValidationError(
                "Saisissez soit une date limite, soit une date de "
                "depart et une duree, pas les deux."
            )
        if limite is None and not (depart is not None and duree is not None):
            raise ValidationError(
                "Saisissez une date limite, ou une date de depart "
                "avec une duree en jours."
            )
        if limite is not None:
            saisie, retenue, reporte, mention = (
                services.resoudre_date_limite(limite)
            )
        else:
            saisie, retenue, reporte, mention = (
                services.calculer_date_limite(depart, duree)
            )
        donnees["date_limite_saisie"] = saisie
        donnees["date_limite_retenue"] = retenue
        donnees["reporte"] = reporte
        donnees["mention_report"] = mention or ""
        return donnees
