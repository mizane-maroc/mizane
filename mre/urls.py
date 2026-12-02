"""URLs de l'application mre (Lot 2)."""
from django.urls import path

from mre import views, views_filtrage_c2

app_name = "mre"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("filtrer/", views_filtrage_c2.vue_mre_filtrage, name="filtrage"),
]
