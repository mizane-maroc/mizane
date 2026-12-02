"""URLs de l'application alertes (Lot 2, F4)."""
from django.urls import path

from . import views

app_name = "alertes"

urlpatterns = [
    path("", views.liste_alertes, name="liste"),
    path("nouveau/", views.nouvelle_alerte, name="nouveau"),
    path(
        "<int:alerte_id>/traitee/",
        views.marquer_traitee,
        name="marquer_traitee",
    ),
    path("calculer/", views.calculer_delai, name="calculer"),
]
