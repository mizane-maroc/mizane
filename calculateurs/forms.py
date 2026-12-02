"""Formulaires des calculateurs (Lot 2)."""
from django import forms

from calculateurs.services import DELAIS

CHOIX_OUI_NON = [("oui", "Oui"), ("non", "Non")]

CHOIX_CONTRAT = [
    ("cdi", "CDI"),
    ("autre", "Autre contrat"),
]

CHOIX_CATEGORIE = [
    ("", "Non renseignee"),
    ("cadre", "Cadre et assimile"),
    ("employe", "Employe et ouvrier"),
]


class DelaiForm(forms.Form):
    """Calculateur de delais : date de depart et delai de la liste
    fermee. La date de depart est facultative dans le formulaire :
    vide, elle donne aucun resultat, aucun plantage (critere 4.4-9).
    """

    date_depart = forms.DateField(
        label="Date de depart",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    delai = forms.ChoiceField(
        label="Delai",
        choices=[(d["id"], f"{d['libelle']} ({d['duree']})") for d in DELAIS],
    )
    enregistrer = forms.BooleanField(
        label="Enregistrer ce calcul dans mon historique",
        required=False,
        help_text=(
            "Seulement si tu es connecte. Sans compte, rien n'est "
            "envoye ni enregistre."
        ),
    )


class IndemniteForm(forms.Form):
    """Simulateur d'indemnite de licenciement (criteres 4.5)."""

    salaire_mensuel = forms.DecimalField(
        label="Salaire mensuel moyen des 52 dernieres semaines (DH)",
        min_value=1,
        max_digits=12,
        decimal_places=2,
    )
    anciennete_annees = forms.IntegerField(
        label="Anciennete : annees",
        min_value=0,
        max_value=60,
        initial=0,
    )
    anciennete_mois = forms.IntegerField(
        label="Anciennete : mois (0 a 11)",
        min_value=0,
        max_value=11,
        initial=0,
    )
    contrat = forms.ChoiceField(
        label="Contrat",
        choices=CHOIX_CONTRAT,
        widget=forms.RadioSelect,
    )
    faute_grave = forms.ChoiceField(
        label="Faute grave retenue",
        choices=CHOIX_OUI_NON,
        widget=forms.RadioSelect,
    )
    delegue = forms.ChoiceField(
        label="Delegue des salaries ou representant syndical licencie "
        "pendant son mandat",
        choices=CHOIX_OUI_NON,
        widget=forms.RadioSelect,
        initial="non",
    )
    abusif = forms.ChoiceField(
        label="Licenciement abusif",
        choices=CHOIX_OUI_NON,
        widget=forms.RadioSelect,
        initial="non",
    )
    categorie = forms.ChoiceField(
        label="Categorie (pour le preavis)",
        choices=CHOIX_CATEGORIE,
        required=False,
    )
    enregistrer = forms.BooleanField(
        label="Enregistrer ce calcul dans mon historique",
        required=False,
        help_text=(
            "Seulement si tu es connecte. Sans compte, rien n'est "
            "envoye ni enregistre."
        ),
    )

    def clean(self):
        donnees = super().clean()
        # Au moins un mois d'anciennete ou une annee : 0 an et 0 mois
        # est accepte (anciennete nulle, indemnite 0, art. 52).
        return donnees
