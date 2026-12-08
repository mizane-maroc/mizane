"""Vue de la page cockpit avocat F3 (lot I, I4)."""

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from communs.constantes import LANGUES, LANGUE_FR, ROLE_AVOCAT
from dossiers.services_cockpit_avocat_f3 import construire_cockpit_avocat_f3
from dossiers.services_palier3 import (
    exporter_calendrier_ics_palier3,
    exporter_dossiers_csv_palier3,
)


def _texte_ui_i4():
    """Libelles simples en francais pour la page cockpit avocat."""
    return {
        "titre": "Cockpit avocat (F3)",
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


@require_GET
def page_cockpit_avocat_f3(request):
    """Page protege avocats affichant alertes F4 et dossiers F8 tries par urgence."""
    langue = (request.GET.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )

    if not getattr(request.user, "is_authenticated", False):
        # Lot 1 (2026-12-07) : un visiteur anonyme est redirige
        # vers la connexion, avec retour vers le cockpit, au lieu
        # d'un 401 brut. Le 403 reste pour le compte connecte qui
        # n'est pas avocat.
        url_connexion = reverse("comptes:page_connexion")
        return redirect(f"{url_connexion}?next={request.path}")

    if getattr(request.user, "role", None) != ROLE_AVOCAT:
        return render(
            request,
            "dossiers/cockpit_avocat.html",
            {
                "t": _texte_ui_i4(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": "Acces reserve aux avocats.",
                "cockpit": None,
            },
            status=403,
        )

    try:
        cockpit = construire_cockpit_avocat_f3(request.user)
    except PermissionDenied as exc:
        return render(
            request,
            "dossiers/cockpit_avocat.html",
            {
                "t": _texte_ui_i4(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": str(exc) or "Acces refuse au cockpit avocat.",
                "cockpit": None,
            },
            status=403,
        )

    return render(
        request,
        "dossiers/cockpit_avocat.html",
        {
            "t": _texte_ui_i4(),
            "langue": langue,
            "langues": LANGUES,
            "avertissement": avertissement,
            "erreur_acces": None,
            "cockpit": cockpit,
            "acces_ouvert": settings.MIZANE_ACCES_OUVERT,
        },
    )


def _avocat_palier3(request):
    avocat = getattr(request.user, "profil_avocat", None)
    if avocat is None:
        raise PermissionDenied("Acces reserve aux avocats palier 3 verifies.")
    return avocat


@require_GET
def export_dossiers_palier3(request):
    try:
        contenu = exporter_dossiers_csv_palier3(_avocat_palier3(request))
    except PermissionDenied as exc:
        return HttpResponse(str(exc), status=403)
    reponse = HttpResponse(contenu, content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="dossiers-mizane.csv"'
    return reponse


@require_GET
def export_calendrier_palier3(request):
    try:
        contenu = exporter_calendrier_ics_palier3(_avocat_palier3(request))
    except PermissionDenied as exc:
        return HttpResponse(str(exc), status=403)
    reponse = HttpResponse(contenu, content_type="text/calendar; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="calendrier-mizane.ics"'
    return reponse
