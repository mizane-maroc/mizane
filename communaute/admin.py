"""Administration Django de communaute."""
from django.contrib import admin

from .models import Idee, NoteBourse, Vote


@admin.register(Idee)
class IdeeAdmin(admin.ModelAdmin):
    list_display = (
        "titre_court",
        "auteur",
        "mur",
        "statut",
        "nombre_votes",
        "date_validation",
    )
    list_filter = ("mur", "statut")
    search_fields = ("titre_court", "texte_original", "auteur__email")


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("idee", "votant", "cree_le")
    search_fields = ("votant__email",)


@admin.register(NoteBourse)
class NoteBourseAdmin(admin.ModelAdmin):
    list_display = (
        "titre",
        "avocat",
        "domaine",
        "statut",
        "date_publication",
    )
    list_filter = ("statut", "domaine")
    search_fields = ("titre", "contenu", "avocat__nom_complet")
