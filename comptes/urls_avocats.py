"""URLs publiques de la liste des avocats (critere 4.7.8).

Route unique, sans authentification : la liste est neutre, triee
par ordre alphabetique fixe, et ne liste que les avocats dont le
justificatif d'inscription au barreau est verifie.
"""
from django.urls import path

from . import views

app_name = "avocats"

urlpatterns = [
    path("", views.liste_avocats, name="liste_avocats"),
    path("page/", views.page_avocats, name="page_avocats"),
    path("<int:avocat_id>/", views.detail_avocat, name="detail_avocat"),
]
