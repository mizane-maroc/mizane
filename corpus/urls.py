"""URLs de l'application corpus : veille BO, nouveautes BO et signalement et pages G1/G2."""

from django.urls import path

from corpus import views_nouveautes_bo, views_signalement_bo, views_veille
from corpus import views_g1_g2_i6
from corpus import views_validation_bo
from corpus import views_bibliotheque, views_modeles, views_redacteur
from corpus import views_modeles_personnels

app_name = "corpus"

urlpatterns = [
    path(
        "redacteur/",
        views_redacteur.page_redacteur,
        name="page_redacteur",
    ),
    path(
        "bibliotheque/",
        views_bibliotheque.page_bibliotheque,
        name="page_bibliotheque",
    ),
    path(
        "modeles/",
        views_modeles.page_modeles,
        name="page_modeles",
    ),
    path(
        "mes-modeles/",
        views_modeles_personnels.page_mes_modeles,
        name="page_mes_modeles",
    ),
    path(
        "mes-modeles/migration/",
        views_modeles_personnels.page_migration_modeles,
        name="page_migration_modeles",
    ),
    path(
        "mes-modeles/<int:modele_id>/modifier/",
        views_modeles_personnels.page_modifier_modele_personnel,
        name="page_modifier_modele_personnel",
    ),
    path(
        "mes-modeles/<int:modele_id>/supprimer/",
        views_modeles_personnels.page_supprimer_modele_personnel,
        name="page_supprimer_modele_personnel",
    ),
    path(
        "articles/<int:article_id>/version-diff/",
        views_g1_g2_i6.page_article_version_diff_g1,
        name="page_article_version_diff_g1",
    ),
    path(
        "questions/<int:question_id>/graphe/",
        views_g1_g2_i6.page_graphe_question_g2,
        name="page_graphe_question_g2",
    ),
    path(
        "api/veille/preparer/",
        views_veille.api_preparer_veille,
        name="api_preparer_veille",
    ),
    path(
        "api/veille/publier/",
        views_veille.api_publier_veille,
        name="api_publier_veille",
    ),
    path(
        "veille/nouveautes/",
        views_nouveautes_bo.vue_nouveautes_bo,
        name="nouveautes_bo",
    ),
    path(
        "veille/signaler/",
        views_signalement_bo.vue_signaler_bo,
        name="signaler_bo",
    ),
    path(
        "validation-bo/",
        views_validation_bo.page_validation_bo,
        name="page_validation_bo",
    ),
    path(
        "validation-bo/<int:veille_id>/",
        views_validation_bo.page_validation_bo_detail,
        name="page_validation_bo_detail",
    ),
]
