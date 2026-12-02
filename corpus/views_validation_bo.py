"""Vues Lot J3 : espace validateur BO en plateforme."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from corpus.models import VeilleBO
from corpus.services_validation_bo import (
    lister_brouillons_a_valider,
    obtenir_profil_validateur_bo,
    refuser_brouillon_bo,
    valider_brouillon_bo,
)


def _exiger_validateur_bo(utilisateur):
    if obtenir_profil_validateur_bo(utilisateur) is None:
        raise PermissionDenied(
            "Acces reserve aux avocats validateurs BO habilites."
        )


@login_required
@require_http_methods(["GET"])
def page_validation_bo(request):
    """Liste des brouillons BO en attente de validation."""
    _exiger_validateur_bo(request.user)
    donnees = lister_brouillons_a_valider(request.user)
    return render(
        request,
        "corpus/validation_bo_liste.html",
        {
            "brouillons": donnees.get("brouillons", []),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def page_validation_bo_detail(request, veille_id):
    """Detail d'un brouillon BO avec diff et actions valider / refuser."""
    _exiger_validateur_bo(request.user)
    veille = get_object_or_404(
        VeilleBO.objects.select_related("domaine", "article"),
        pk=veille_id,
    )

    resultat_action = None
    message_erreur = None

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        if action == "valider":
            res = valider_brouillon_bo(veille, request.user)
            veille.refresh_from_db()
            if res.get("statut") == "PUBLIE":
                diff = veille.diff_details or {}
                nature = diff.get("nature") or veille.nature_changement or ""
                if nature == "AJOUTE":
                    libelle_effet = "article cree"
                elif nature == "ABROGE":
                    libelle_effet = "article abroge"
                else:
                    libelle_effet = "article remplace"
                resultat_action = {
                    "type": "validee",
                    "statut": res.get("statut"),
                    "effet": libelle_effet,
                    "article_id": res.get("article_id"),
                }
            else:
                message_erreur = res.get("message") or "Validation impossible."
        elif action == "refuser":
            motif = request.POST.get("motif", "")
            res = refuser_brouillon_bo(veille, request.user, motif)
            veille.refresh_from_db()
            if res.get("statut") == "REFUSEE":
                resultat_action = {
                    "type": "refusee",
                    "statut": res.get("statut"),
                    "motif": res.get("motif"),
                }
            else:
                message_erreur = res.get("message") or "Refus impossible."
        else:
            message_erreur = "Action non reconnue."

    diff = veille.diff_details or {}
    loi_numero = veille.loi_numero or (
        veille.article.loi_numero if veille.article else ""
    )
    article_numero = veille.article_numero or (
        veille.article.article_numero if veille.article else ""
    )
    ancien_texte = diff.get("ancien_texte_arabe", "")
    nouveau_texte = diff.get(
        "nouveau_texte_arabe", veille.texte_arabe_nouveau or ""
    )
    lignes_diff = diff.get("lignes_diff") or []

    return render(
        request,
        "corpus/validation_bo_detail.html",
        {
            "veille": veille,
            "loi_numero": loi_numero,
            "article_numero": article_numero,
            "bo_numero_detecte": veille.bo_numero_detecte,
            "nature": diff.get("nature") or veille.nature_changement or "",
            "ancien_texte": ancien_texte,
            "nouveau_texte": nouveau_texte,
            "lignes_diff": lignes_diff,
            "resultat_action": resultat_action,
            "message_erreur": message_erreur,
        },
    )
