"""URLs de l'application tribunal (Lot 2)."""
from django.urls import path

from tribunal import views

app_name = "tribunal"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("resultat/", views.resultat, name="resultat"),
    path("tribunaux/", views.liste_tribunaux, name="liste_tribunaux"),
    path("api/competence/", views.api_competence, name="api_competence"),
]
