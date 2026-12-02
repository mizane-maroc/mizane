"""URLs API du moteur."""
from django.urls import path

from moteur import views
from moteur import views_tableau_bord_i7

app_name = "moteur"

urlpatterns = [
    path("domaines/", views.liste_domaines, name="liste_domaines"),
    path(
        "domaines/<slug:slug>/",
        views.detail_domaine,
        name="detail_domaine",
    ),
    path(
        "questions/<int:question_id>/",
        views.detail_question,
        name="detail_question",
    ),
    path("recherche/", views.recherche, name="recherche"),
    path(
        "admin/tableau-bord-g3/",
        views_tableau_bord_i7.page_admin_tableau_bord_g3,
        name="page_admin_tableau_bord_g3",
    ),
]
