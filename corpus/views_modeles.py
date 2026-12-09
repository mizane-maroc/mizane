"""Page publique des modèles d'actes vérifiés (F5)."""
from django.shortcuts import render

from corpus.models import ModeleActe


def page_modeles(request):
    """Liste les types de modèles et les modèles actifs vérifiés."""
    modeles = ModeleActe.objects.filter(statut="actif").order_by(
        "type_acte", "id"
    )
    types = [
        {"code": code, "libelle": libelle}
        for code, libelle in ModeleActe.TYPES_ACTE
    ]
    langue = request.GET.get("langue") or request.session.get("langue") or "fr"
    return render(
        request,
        "corpus/modeles.html",
        {"modeles": modeles, "types": types, "langue": langue},
    )
