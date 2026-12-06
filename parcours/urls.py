"""URLs de l'application parcours (Lot 2) : F3, F10 et comptes
citoyens. Montees sous le prefixe parcours/ dans config/urls.py."""
from django.urls import path

from parcours import views
from parcours import views_outils, views_pages_legales

app_name = "parcours"

urlpatterns = [
    path("", views.accueil_parcours, name="accueil"),
    path("domaines/", views.page_domaines, name="page_domaines"),
    path("mentions-legales/", views_pages_legales.page_mentions_legales, name="page_mentions_legales"),
    path("premier-pas/", views_pages_legales.page_premier_pas, name="page_premier_pas"),
    path("radar-delais/", views_pages_legales.page_radar_delais, name="page_radar_delais"),
    path("checklist-mre/", views_pages_legales.page_checklist_mre, name="page_checklist_mre"),
    path(
        "domaine/<slug:slug>/",
        views.questions_domaine,
        name="questions_domaine",
    ),
    path(
        "question/<int:question_id>/",
        views.detail_parcours,
        name="detail_parcours",
    ),
    path(
        "<int:parcours_id>/cocher/",
        views.cocher_parcours,
        name="cocher_parcours",
    ),
    path(
        "verificateur/",
        views.accueil_verificateur,
        name="accueil_verificateur",
    ),
    path(
        "verificateur/question/<int:question_id>/",
        views.detail_verificateur,
        name="detail_verificateur",
    ),
    path(
        "verificateur/<int:verification_id>/resultat/",
        views.resultat_verificateur,
        name="resultat_verificateur",
    ),
    path(
        "mon-historique/",
        views.mon_historique,
        name="mon_historique",
    ),
    path("favoris/", views.mes_favoris, name="mes_favoris"),
    path(
        "favoris/<int:question_id>/basculer/",
        views.basculer_favori,
        name="basculer_favori",
    ),
    path("abonnement/", views.abonnement, name="abonnement"),
    path("diagnostic/", views_outils.page_diagnostic, name="page_diagnostic"),
    path("whatsapp/", views_outils.page_whatsapp, name="page_whatsapp"),
    path("alerte-impact/", views_outils.page_alerte_impact, name="page_alerte_impact"),
]
