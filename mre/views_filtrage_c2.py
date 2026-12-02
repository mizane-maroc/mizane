"""Vue de filtrage et acces rapide sur /mre/ (lot C, C2)."""

from django.http import JsonResponse

from mre.services_filtrage_c2 import LIBELLE_NON_DEPOT_MRE, filtrer_questions_mre


def vue_mre_filtrage(request):
    """Retourne les questions MRE filtrees par bloc et theme depuis le corpus."""
    bloc = (request.GET.get("bloc") or "").strip()
    theme = (request.GET.get("theme") or "").strip()
    langue = (request.GET.get("langue") or "fr").strip()

    donnees = filtrer_questions_mre(
        bloc=bloc or None,
        theme=theme or None,
        langue=langue,
    )
    donnees["mention_obligatoire"] = LIBELLE_NON_DEPOT_MRE
    return JsonResponse(donnees)
