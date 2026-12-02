from django.contrib import admin

from voix.models import TraductionDarija


@admin.register(TraductionDarija)
class TraductionDarijaAdmin(admin.ModelAdmin):
    """Administration des traductions darija (points 1 a 8)."""

    list_display = (
        "numero_lot",
        "question",
        "disponible",
        "cree_le",
    )
    list_filter = ("disponible",)
    search_fields = (
        "texte_darija",
        "question__domaine__slug",
        "question__intitule",
    )
    readonly_fields = ("cree_le", "modifie_le")
