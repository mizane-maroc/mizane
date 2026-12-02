"""Administration Django : parcours F3, favoris et verifications F10."""
from django.contrib import admin

from parcours.models import ArgumentMiroir, Favori, Parcours, VerificationF10


@admin.register(ArgumentMiroir)
class ArgumentMiroirAdmin(admin.ModelAdmin):
    list_display = ("question", "ordre", "article")
    list_filter = ("question__domaine",)
    search_fields = ("question__intitule", "argument")
    readonly_fields = ("cree_le", "modifie_le")


@admin.register(Parcours)
class ParcoursAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "question", "termine", "cree_le")
    list_filter = ("cree_le",)
    search_fields = ("utilisateur__email", "question__intitule")
    readonly_fields = ("cree_le", "modifie_le")


@admin.register(Favori)
class FavoriAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "question", "cree_le")
    search_fields = ("utilisateur__email", "question__intitule")
    readonly_fields = ("cree_le", "modifie_le")


@admin.register(VerificationF10)
class VerificationF10Admin(admin.ModelAdmin):
    list_display = ("question", "utilisateur", "cree_le")
    list_filter = ("cree_le",)
    search_fields = ("question__intitule", "utilisateur__email")
    readonly_fields = ("cree_le", "modifie_le")
