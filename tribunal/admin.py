"""Administration des tribunaux."""
from django.contrib import admin

from tribunal.models import Tribunal


@admin.register(Tribunal)
class TribunalAdmin(admin.ModelAdmin):
    list_display = (
        "type_tribunal",
        "ville",
        "adresse",
        "telephone",
        "verifie",
    )
    list_filter = ("type_tribunal", "verifie")
    search_fields = ("ville", "adresse")
