"""Administration Django du corpus."""
from django.contrib import admin

from .models import (
    ArticleBO,
    Domaine,
    JourFerie,
    ModeleActe,
    QuestionVerifiee,
    VeilleBO,
)


@admin.register(Domaine)
class DomaineAdmin(admin.ModelAdmin):
    list_display = ("nom", "slug", "nombre_questions", "statut")
    list_filter = ("statut",)
    search_fields = ("nom", "slug")
    prepopulated_fields = {"slug": ("nom",)}


@admin.register(ArticleBO)
class ArticleBOAdmin(admin.ModelAdmin):
    list_display = (
        "loi_numero",
        "article_numero",
        "bo_numero",
        "statut",
        "date_verification",
    )
    list_filter = ("statut", "domaine")
    search_fields = ("loi_numero", "article_numero", "loi_nom")


@admin.register(QuestionVerifiee)
class QuestionVerifieeAdmin(admin.ModelAdmin):
    list_display = (
        "domaine",
        "numero",
        "statut_verification",
        "date_derniere_verification",
        "version",
    )
    list_filter = ("statut_verification", "domaine")
    search_fields = ("intitule",)
    filter_horizontal = ("articles",)


@admin.register(VeilleBO)
class VeilleBOAdmin(admin.ModelAdmin):
    list_display = ("bo_numero_detecte", "domaine", "statut", "date_detection")
    list_filter = ("statut",)


@admin.register(ModeleActe)
class ModeleActeAdmin(admin.ModelAdmin):
    list_display = ("type_acte", "statut", "date_verification")
    list_filter = ("type_acte", "statut")


@admin.register(JourFerie)
class JourFerieAdmin(admin.ModelAdmin):
    list_display = ("date", "libelle", "type_jour", "annee")
    list_filter = ("type_jour", "annee")
