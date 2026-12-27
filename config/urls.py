"""URLs principales de la plateforme Mizane."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.views.generic import RedirectView

from recherche.views import service_worker

from .vue_export_sauvegarde import export_sauvegarde


def sante(request):
    """Point de controle simple, sans donnee personnelle."""
    return JsonResponse({"statut": "ok", "produit": "mizane"})


urlpatterns = [
    path("", RedirectView.as_view(pattern_name="parcours:accueil", permanent=False), name="accueil"),
    path("admin/", admin.site.urls),
    path("sante/", sante, name="sante"),
    # Temporaire, sauvegarde du 27 decembre 2026, a retirer apres export.
    path(
        "export-sauvegarde-2026-12-27/",
        export_sauvegarde,
        name="export_sauvegarde",
    ),
    path("sw.js", service_worker, name="service_worker_global"),
    path("comptes/", include("comptes.urls")),
    path("avocats/", include("comptes.urls_avocats")),
    path("api/", include("moteur.urls")),
    path("recherche/", include("recherche.urls")),
    path("voix/", include("voix.urls")),
    path("parcours/", include("parcours.urls")),
    path("alertes/", include("alertes.urls")),
    path("calculateurs/", include("calculateurs.urls")),
    path("dossiers/", include("dossiers.urls")),
    path("tribunal/", include("tribunal.urls")),
    path("coffre/", include("coffre.urls")),
    path("communaute/", include("communaute.urls")),
    path("mre/", include("mre.urls")),
    path("paiements/", include("paiements.urls")),
    path("corpus/", include("corpus.urls")),
]

if settings.DEBUG:
    # Fichiers televerses servis en developpement seulement
    # (photos des avocats, pieces). En production, le serveur
    # web sert MEDIA_ROOT.
    urlpatterns += static(
        settings.MEDIA_URL, document_root=settings.MEDIA_ROOT
    )
