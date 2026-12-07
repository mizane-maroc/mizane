"""Administration Django des comptes."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    AlerteConnexion,
    Avocat,
    Citoyen,
    CodeRecuperation,
    ConventionPilote,
    JetonAPI,
    SessionUtilisateur,
    Specialite,
    Utilisateur,
)


@admin.register(Utilisateur)
class UtilisateurAdmin(BaseUserAdmin):
    """Admin du compte, sans champ username (identifiant = courriel)."""

    list_display = ("email", "role", "langue_preferee", "is_staff", "is_active")
    list_filter = ("role", "langue_preferee", "is_staff", "is_active")
    search_fields = ("email", "telephone")
    ordering = ("email",)
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Profil",
            {
                "fields": (
                    "role",
                    "langue_preferee",
                    "telephone",
                    "double_auth_activee",
                    "echecs_connexion",
                    "bloque_jusqu_a",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "role",
                    "langue_preferee",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(Specialite)
class SpecialiteAdmin(admin.ModelAdmin):
    list_display = ("nom",)
    search_fields = ("nom",)


@admin.register(Citoyen)
class CitoyenAdmin(admin.ModelAdmin):
    list_display = ("nom_complet", "ville", "pays_residence", "est_mre")
    list_filter = ("est_mre", "pays_residence")
    search_fields = ("nom_complet", "utilisateur__email", "telephone")


@admin.register(Avocat)
class AvocatAdmin(admin.ModelAdmin):
    list_display = (
        "nom_complet",
        "ville",
        "barreau",
        "palier",
        "est_pilote",
        "convention_pilote_signee",
        "justificatif_barreau_verifie",
        "est_validateur_bo",
    )
    list_filter = (
        "palier",
        "est_pilote",
        "barreau",
        "justificatif_barreau_verifie",
        "est_validateur_bo",
    )
    search_fields = ("nom_complet", "utilisateur__email", "ville")
    filter_horizontal = ("specialites",)


@admin.register(JetonAPI)
class JetonAPIAdmin(admin.ModelAdmin):
    """Admin des jetons API : la cle brute n'est jamais affichee,
    seule son empreinte est stockee."""

    list_display = (
        "utilisateur",
        "nom",
        "prefixe",
        "revoque",
        "cree_le",
        "derniere_utilisation",
    )
    list_filter = ("revoque",)
    search_fields = ("utilisateur__email", "nom", "prefixe")
    readonly_fields = ("prefixe", "cle_hachee", "derniere_utilisation")


@admin.register(SessionUtilisateur)
class SessionUtilisateurAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "cle_session", "active", "date_expiration")
    list_filter = ("active",)
    search_fields = ("utilisateur__email", "cle_session")


@admin.register(CodeRecuperation)
class CodeRecuperationAdmin(admin.ModelAdmin):
    """Admin des codes de recuperation : seule l'empreinte est
    stockee, le code en clair n'est jamais affiche."""

    list_display = ("utilisateur", "utilise", "utilise_le", "cree_le")
    list_filter = ("utilise",)
    search_fields = ("utilisateur__email",)
    readonly_fields = ("code_hache",)


@admin.register(AlerteConnexion)
class AlerteConnexionAdmin(admin.ModelAdmin):
    list_display = (
        "utilisateur",
        "adresse_ip",
        "appareil",
        "nouvel_appareil",
        "nouvelle_adresse_ip",
        "courriel_envoye",
        "cree_le",
    )
    list_filter = ("nouvel_appareil", "nouvelle_adresse_ip", "courriel_envoye")
    search_fields = ("utilisateur__email", "adresse_ip", "appareil")


@admin.register(ConventionPilote)
class ConventionPiloteAdmin(admin.ModelAdmin):
    list_display = (
        "avocat",
        "date_signature",
        "palier_offert",
        "session_retour_realisee",
    )
    list_filter = ("palier_offert", "session_retour_realisee")
