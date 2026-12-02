"""URLs de l'application voix (Lot 2, F2)."""
from django.urls import path

from voix import views

app_name = "voix"

urlpatterns = [
    path("", views.saisie_vocale, name="saisie_vocale"),
    path("repondre/", views.repondre_voix, name="repondre_voix"),
    path("repondre-web/", views.repondre_voix_web, name="repondre_voix_web"),
    path(
        "lecture-web/<int:question_id>/",
        views.lecture_reponse_web,
        name="lecture_reponse_web",
    ),
    path(
        "lecture/<int:question_id>/",
        views.lecture_reponse,
        name="lecture_reponse",
    ),
]
