"""URLs de l'application coffre (Lot 2)."""
from django.urls import path

from coffre import views

app_name = "coffre"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("deposer/", views.deposer, name="deposer"),
    path(
        "pieces/<int:piece_id>/telecharger/",
        views.telecharger,
        name="telecharger",
    ),
    path(
        "pieces/<int:piece_id>/supprimer/",
        views.supprimer,
        name="supprimer",
    ),
]
