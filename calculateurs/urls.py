"""URLs de l'application calculateurs (Lot 2)."""
from django.urls import path

from calculateurs import views

app_name = "calculateurs"

urlpatterns = [
    path("", views.index, name="index"),
    path("delais/", views.delais, name="delais"),
    path("indemnite/", views.indemnite, name="indemnite"),
    path("api/delais/", views.api_delais, name="api_delais"),
    path("api/delais/liste/", views.api_delais_liste, name="api_delais_liste"),
    path("api/indemnite/", views.api_indemnite, name="api_indemnite"),
]
