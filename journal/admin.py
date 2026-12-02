"""Administration Django de journal.

Le journal horodate est en lecture seule : l'admin le consulte, il
ne l'edite pas. Aucune modification ni suppression depuis l'admin.
"""
from django.contrib import admin

from .models import JournalHorodate, Notification


@admin.register(JournalHorodate)
class JournalHorodateAdmin(admin.ModelAdmin):
    list_display = ("evenement", "acteur", "dossier", "cree_le")
    list_filter = ("evenement",)
    search_fields = ("acteur__email",)
    readonly_fields = (
        "evenement",
        "acteur",
        "details",
        "dossier",
        "paiement",
        "idee",
        "article",
        "cree_le",
        "modifie_le",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "utilisateur",
        "type_notification",
        "canal",
        "statut",
        "cree_le",
    )
    list_filter = ("type_notification", "canal", "statut")
    search_fields = ("utilisateur__email", "contenu")
