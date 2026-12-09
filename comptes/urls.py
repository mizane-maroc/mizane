"""URLs des comptes (inscription, connexion, profils).

Les vues JSON sont implementees dans views.py. La reinitialisation
du mot de passe utilise les vues integrees de Django, avec des
gabarits minimaux dans comptes/templates/comptes/.
"""
from django.contrib.auth import views as vues_auth
from django.urls import path, reverse_lazy

from . import views
from . import views_evaluations, views_pages
from . import views_pilote
from . import views_securite
from . import views_suppression

app_name = "comptes"

urlpatterns = [
    path("evaluer-avocat/", views_evaluations.page_evaluer_avocat, name="page_evaluer_avocat"),
    path("inviter-avocat/", views_evaluations.page_inviter_avocat, name="page_inviter_avocat"),
    path("suivi-pilotes/", views_evaluations.page_suivi_pilotes, name="page_suivi_pilotes"),
    path("creer-compte/", views_pages.page_inscription, name="page_inscription"),
    path("se-connecter/", views_pages.page_connexion, name="page_connexion"),
    path("mon-compte/", views_pages.page_profil, name="page_profil"),
    path("notifications/", views_pages.page_notifications, name="page_notifications"),
    path("se-deconnecter/", views_pages.page_deconnexion, name="page_deconnexion"),
    path("inscription/", views.inscription, name="inscription"),
    path("connexion/", views.connexion, name="connexion"),
    path(
        "double-authentification/configurer/",
        views.configurer_double_auth,
        name="double_authentification_configurer",
    ),
    path(
        "double-authentification/verifier/",
        views.verifier_double_auth,
        name="double_authentification_verifier",
    ),
    path(
        "double-authentification/code/",
        views_pages.page_verifier_double_auth,
        name="double_authentification_code",
    ),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path(
        "deconnexion-totale/",
        views.deconnexion_totale,
        name="deconnexion_totale",
    ),
    path("profil/", views.profil, name="profil"),
    path("securite/", views_securite.page_securite, name="page_securite"),
    path(
        "securite/codes-recuperation/",
        views_securite.generer_codes_recuperation,
        name="generer_codes_recuperation",
    ),
    path(
        "securite/revoquer-session/",
        views_securite.revoquer_session,
        name="revoquer_session",
    ),
    path(
        "securite/telecharger-donnees/",
        views_securite.telecharger_donnees,
        name="telecharger_donnees",
    ),
    path(
        "securite/supprimer-compte/",
        views_securite.supprimer_mon_compte,
        name="supprimer_mon_compte",
    ),
    path(
        "securite/photo/",
        views_securite.televerser_photo,
        name="televerser_photo",
    ),
    path(
        "mot-de-passe-changer/",
        vues_auth.PasswordChangeView.as_view(
            template_name="comptes/mot_de_passe_changer.html",
            success_url=reverse_lazy("comptes:page_securite"),
        ),
        name="mot_de_passe_changer",
    ),
    path(
        "mot-de-passe-oublie/",
        vues_auth.PasswordResetView.as_view(
            template_name="comptes/mot_de_passe_oublie.html",
            email_template_name="comptes/courriel_reinitialisation.txt",
            subject_template_name="comptes/sujet_reinitialisation.txt",
            success_url=reverse_lazy(
                "comptes:mot_de_passe_oublie_envoye"
            ),
        ),
        name="mot_de_passe_oublie",
    ),
    path(
        "mot-de-passe-oublie/envoye/",
        vues_auth.PasswordResetDoneView.as_view(
            template_name="comptes/mot_de_passe_oublie_envoye.html"
        ),
        name="mot_de_passe_oublie_envoye",
    ),
    path(
        "reinitialiser/<uidb64>/<token>/",
        vues_auth.PasswordResetConfirmView.as_view(
            template_name="comptes/reinitialisation.html",
            success_url=reverse_lazy(
                "comptes:reinitialisation_terminee"
            ),
        ),
        name="reinitialisation_confirmer",
    ),
    path(
        "reinitialiser/terminee/",
        vues_auth.PasswordResetCompleteView.as_view(
            template_name="comptes/reinitialisation_terminee.html"
        ),
        name="reinitialisation_terminee",
    ),
]

urlpatterns += [
    path(
        "pilote/activer/",
        views_pilote.api_activer_pilote,
        name="api_activer_pilote",
    ),
    path(
        "pilote/<int:avocat_id>/statut/",
        views_pilote.api_statut_pilote,
        name="api_statut_pilote",
    ),
    path(
        "supprimer-compte/",
        views_suppression.api_supprimer_compte,
        name="api_supprimer_compte",
    ),
]
