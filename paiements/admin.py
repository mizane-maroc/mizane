"""Administration Django de paiements."""
from django.contrib import admin

from .models import Abonnement, BonPrepaye, Paiement


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = (
        "utilisateur",
        "type_abonnement",
        "statut",
        "montant",
        "date_debut",
        "date_fin",
    )
    list_filter = ("type_abonnement", "statut")
    search_fields = ("utilisateur__email",)


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = (
        "utilisateur",
        "abonnement",
        "montant",
        "devise",
        "moyen",
        "reference_transaction",
        "statut",
        "cree_le",
    )
    list_filter = ("statut", "moyen", "devise")
    search_fields = ("utilisateur__email", "reference_transaction")


@admin.register(BonPrepaye)
class BonPrepayeAdmin(admin.ModelAdmin):
    list_display = (
        "code_secret",
        "formule_cible",
        "est_utilise",
        "utilise_par",
        "date_utilisation",
    )
    list_filter = ("formule_cible", "est_utilise")
    search_fields = ("code_secret", "utilise_par__email")
