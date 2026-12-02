"""Vue de signalement d'un nouveau BO par les avocats (lot A, A3)."""

import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from corpus.services_signalement_bo import signaler_nouveau_bo


@login_required
@require_POST
def vue_signaler_bo(request):
    """Recoit numero, annee et langue d'un BO signale et lance le traitement detecte."""
    if request.content_type and "application/json" in request.content_type:
        try:
            donnees = json.loads(request.body.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({"erreur": "JSON invalide."}, status=400)
    else:
        donnees = request.POST

    numero = donnees.get("numero", "")
    annee = donnees.get("annee", "")
    langue = donnees.get("langue", "ar")
    domaine_slug = donnees.get("domaine", "")
    date_bo = donnees.get("date_bo") or None

    if not numero or not annee:
        return JsonResponse(
            {"erreur": "Les champs numero et annee sont obligatoires."},
            status=400,
        )

    try:
        annee_int = int(annee)
        resultat = signaler_nouveau_bo(
            utilisateur=request.user,
            numero=numero,
            annee=annee_int,
            langue=langue,
            domaine_slug=domaine_slug,
            date_bo=date_bo,
        )
    except PermissionDenied as exc:
        return JsonResponse({"erreur": str(exc)}, status=403)
    except ValueError as exc:
        return JsonResponse({"erreur": str(exc)}, status=400)

    return JsonResponse(resultat, status=200)
