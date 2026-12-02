"""URLs de l'application communaute (Lot 6, section 4.14).

SOS, Boite a Idees, Traducteur et Bourse. A inclure dans
config/urls.py : path("communaute/", include("communaute.urls")).
"""
from django.urls import path

from communaute import views_lot6
from communaute import views_pages
from communaute import views_traducteur_i2

app_name = "communaute"

urlpatterns = [
    path("sos/", views_pages.page_sos, name="page_sos"),
    path("crise/", views_pages.page_crise, name="page_crise"),
    path("idees/", views_pages.page_idees, name="page_idees"),
    path("bourse/", views_pages.page_bourse, name="page_bourse"),
    path(
        "traducteur/",
        views_traducteur_i2.page_traducteur_f1,
        name="page_traducteur_f1",
    ),
    path(
        "api/sos/",
        views_lot6.api_sos_urgence,
        name="api_sos_urgence",
    ),
    path(
        "api/idees/",
        views_lot6.api_mur_idees,
        name="api_mur_idees",
    ),
    path(
        "api/idees/soumettre/",
        views_lot6.api_soumettre_idee,
        name="api_soumettre_idee",
    ),
    path(
        "api/idees/<int:idee_id>/voter/",
        views_lot6.api_voter_idee,
        name="api_voter_idee",
    ),
    path(
        "api/admin/idees/<int:idee_id>/publier/",
        views_lot6.api_admin_publier_idee,
        name="api_admin_publier_idee",
    ),
    path(
        "api/admin/idees/<int:idee_id>/refuser/",
        views_lot6.api_admin_refuser_idee,
        name="api_admin_refuser_idee",
    ),
    path(
        "api/admin/idees/fusionner/",
        views_lot6.api_admin_fusionner_idees,
        name="api_admin_fusionner_idees",
    ),
    path(
        "api/traducteur/clauses/",
        views_lot6.api_traducteur_clauses,
        name="api_traducteur_clauses",
    ),
    path(
        "api/bourse/",
        views_lot6.api_bourse_avocats,
        name="api_bourse_avocats",
    ),
    path(
        "api/admin/bourse/<int:note_id>/moderer/",
        views_lot6.api_admin_moderer_bourse,
        name="api_admin_moderer_bourse",
    ),
]
