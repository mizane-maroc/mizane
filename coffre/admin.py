"""Administration du coffre-fort (depots, domaines choisis)."""
from django.contrib import admin

from coffre.models import DepotCoffre


@admin.register(DepotCoffre)
class DepotCoffreAdmin(admin.ModelAdmin):
    list_display = ("piece", "domaine")
    list_filter = ("domaine",)
    search_fields = ("piece__nom_fichier",)
