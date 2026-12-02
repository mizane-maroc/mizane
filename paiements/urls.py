"""URLs de l'application paiements (lot 5, section 4.13)."""
from django.urls import path

from paiements import views

app_name = "paiements"

urlpatterns = [
    path("checkout/", views.page_checkout, name="page_checkout"),
    path("confirmation/<int:paiement_id>/", views.page_confirmation, name="page_confirmation"),
    path("echec/", views.page_echec, name="page_echec"),
    path(
        "api/initier/",
        views.api_initier_paiement,
        name="api_initier_paiement",
    ),
    path(
        "api/confirmer/",
        views.api_confirmer_paiement,
        name="api_confirmer_paiement",
    ),
    path(
        "api/bon/utiliser/",
        views.api_utiliser_bon,
        name="api_utiliser_bon",
    ),
    path(
        "webhook/cmi/",
        views.api_webhook_cmi,
        name="webhook_cmi",
    ),
    path(
        "webhook/mobile-money/",
        views.api_webhook_mobile_money,
        name="webhook_mobile_money",
    ),
    path(
        "recu/<int:paiement_id>/pdf/",
        views.telecharger_recu_pdf,
        name="recu_paiement_pdf",
    ),
    path(
        "api/mobile-money/<int:paiement_id>/lien/",
        views.api_mobile_money_lien,
        name="mobile_money_lien",
    ),
    path(
        "api/mobile-money/<int:paiement_id>/qr.svg",
        views.api_mobile_money_qr,
        name="mobile_money_qr",
    ),
]
