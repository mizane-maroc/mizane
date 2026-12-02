"""Vues de la section Nouveautes BO (lot A, A2)."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse

from communs.constantes import ROLE_ADMIN, ROLE_AVOCAT
from corpus.services_nouveautes_bo import STATUTS_CIBLES_A2, lister_nouveautes_bo


def _est_avocat_pilote(utilisateur):
    """Verifie si l'utilisateur avocat a un profil Avocat pilote actif."""
    profil = getattr(utilisateur, "profil_avocat", None) or getattr(
        utilisateur, "avocat", None
    )
    if profil is None:
        return False
    return bool(getattr(profil, "est_pilote", False))


def _verifier_acces_a2(utilisateur):
    """Autorise uniquement l'administrateur et les avocats pilotes."""
    if not getattr(utilisateur, "is_authenticated", False):
        raise PermissionDenied("Authentification requise.")
    role = getattr(utilisateur, "role", None)
    if role == ROLE_ADMIN:
        return
    if role == ROLE_AVOCAT and _est_avocat_pilote(utilisateur):
        return
    raise PermissionDenied(
        "Acces reserve a l'administrateur et aux avocats pilotes."
    )


@login_required
def vue_nouveautes_bo(request):
    """Liste les BO nouveaux, modifications et abrogations avec leur statut A2."""
    _verifier_acces_a2(request.user)
    statut_filtre = (request.GET.get("statut") or "").strip()
    if statut_filtre and statut_filtre not in STATUTS_CIBLES_A2:
        statut_filtre = ""

    domaine_slug = (request.GET.get("domaine") or "").strip()
    lignes = lister_nouveautes_bo(
        statut_cible=statut_filtre or None,
        domaine_slug=domaine_slug or None,
    )

    items = []
    for ligne in lignes:
        items.append(
            {
                "id": ligne["id"],
                "bo_numero": ligne["bo_numero"],
                "bo_date": ligne["bo_date"].isoformat() if ligne["bo_date"] else None,
                "loi_numero": ligne["loi_numero"],
                "article_numero": ligne["article_numero"],
                "domaine": ligne["domaine_nom"],
                "nature": ligne["nature"],
                "statut": ligne["statut_a2"],
                "avis_avocat_recu": ligne["avis_avocat_recu"],
                "date_publication": (
                    ligne["date_publication"].isoformat()
                    if ligne["date_publication"]
                    else None
                ),
                "notifications_apres_publication": ligne[
                    "notifications_apres_publication"
                ],
            }
        )

    return JsonResponse(
        {
            "statuts_disponibles": list(STATUTS_CIBLES_A2),
            "publication_automatique": False,
            "notifications_avant_publication": False,
            "resultats": items,
        }
    )
