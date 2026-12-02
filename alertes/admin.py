"""Administration Django de l'application alertes (lot 2)."""
from django.contrib import admin

from .models import DetailDelai


@admin.register(DetailDelai)
class DetailDelaiAdmin(admin.ModelAdmin):
    list_display = (
        "alerte",
        "type_delai",
        "date_depart",
        "duree_jours",
        "date_limite_saisie",
        "reporte",
    )
    list_filter = ("reporte",)
    search_fields = ("alerte__libelle", "type_delai")
