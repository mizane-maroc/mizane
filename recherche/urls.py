"""URLs de l'application recherche (Lot 2, F1)."""
from django.urls import path

from recherche import views

app_name = "recherche"

urlpatterns = [
    path("", views.page_recherche, name="page_recherche"),
    path("api/", views.api_recherche, name="api_recherche"),
    path(
        "questions/<int:question_id>/",
        views.detail_question,
        name="detail_question",
    ),
    path(
        "mes-reponses/",
        views.mes_reponses,
        name="mes_reponses",
    ),
    path("sw.js", views.service_worker, name="service_worker"),
]
