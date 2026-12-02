"""Administration Django de dossiers."""
from django.contrib import admin

from .models import (
    Acte,
    AlerteDelai,
    Calcul,
    Coffre,
    DossierF8,
    Passeport,
    Piece,
)


@admin.register(DossierF8)
class DossierF8Admin(admin.ModelAdmin):
    list_display = (
        "titre",
        "citoyen",
        "avocat",
        "statut",
        "date_envoi",
        "date_limite_acceptation",
    )
    list_filter = ("statut", "specialite")
    search_fields = ("titre", "citoyen__nom_complet", "avocat__nom_complet")


@admin.register(Piece)
class PieceAdmin(admin.ModelAdmin):
    list_display = (
        "nom_fichier",
        "dossier",
        "coffre",
        "source",
        "numero_bordereau",
        "date_depot",
    )
    list_filter = ("source",)
    search_fields = ("nom_fichier",)


@admin.register(Coffre)
class CoffreAdmin(admin.ModelAdmin):
    list_display = ("nom", "citoyen", "cree_le")
    search_fields = ("nom", "citoyen__nom_complet")


@admin.register(Passeport)
class PasseportAdmin(admin.ModelAdmin):
    list_display = ("citoyen", "avocat", "statut", "cree_le")
    list_filter = ("statut",)
    search_fields = ("citoyen__nom_complet",)


@admin.register(Acte)
class ActeAdmin(admin.ModelAdmin):
    list_display = (
        "avocat",
        "modele",
        "dossier",
        "format_fichier",
        "date_generation",
    )
    list_filter = ("format_fichier",)
    search_fields = ("avocat__nom_complet",)


@admin.register(Calcul)
class CalculAdmin(admin.ModelAdmin):
    list_display = ("type_calcul", "utilisateur", "cree_le")
    list_filter = ("type_calcul",)
    search_fields = ("utilisateur__email",)


@admin.register(AlerteDelai)
class AlerteDelaiAdmin(admin.ModelAdmin):
    list_display = (
        "libelle",
        "avocat",
        "dossier",
        "date_limite",
        "niveau",
        "statut",
    )
    list_filter = ("niveau", "statut")
    search_fields = ("libelle", "avocat__nom_complet")
