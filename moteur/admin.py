"""Administration Django de moteur : historique des recherches tracees."""

from django.contrib import admin

from .models import HistoriqueRecherche


@admin.register(HistoriqueRecherche)
class HistoriqueRechercheAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "question_texte_courte",
        "langue",
        "statut_reponse",
        "question_selectionnee",
        "utilisateur",
        "cree_le",
    )
    list_filter = ("langue", "statut_reponse", "cree_le")
    search_fields = ("question_texte",)
    readonly_fields = ("cree_le", "modifie_le")

    @admin.display(description="Question")
    def question_texte_courte(self, obj):
        texte = obj.question_texte or ""
        return texte[:60] + ("..." if len(texte) > 60 else "")
