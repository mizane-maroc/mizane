"""API veille BO (lot 5, section 4.12) : preparer un brouillon de
mise a jour avec diff, publier une mise a jour.

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. Reserve aux administrateurs.
La publication exige la confirmation humaine explicite et l'avis
ecrit de l'avocat enregistre sur la veille.
"""
import json
from datetime import date

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from communs.constantes import ROLE_ADMIN
from comptes.jeton_api import jeton_api_requis
from corpus.models import ArticleBO, Domaine, VeilleBO
from corpus.services_veille import (
    NATURES,
    preparer_brouillon_veille,
    publier_mise_a_jour_bo,
)


def _corps_json(request):
    """Corps JSON de la requete, ou (None, reponse 400)."""
    try:
        return json.loads(request.body or b"{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse(
            {"erreur": "Corps JSON invalide."}, status=400
        )


def _est_admin(request):
    """Vrai si l'utilisateur du jeton est administrateur."""
    return getattr(request.user, "role", None) == ROLE_ADMIN


def _date_iso(valeur):
    """Date ISO (AAAA-MM-JJ) ou None si absente ou invalide."""
    if not valeur:
        return None
    try:
        return date.fromisoformat(str(valeur))
    except ValueError:
        return None


@csrf_exempt
@jeton_api_requis
@require_POST
def api_preparer_veille(request):
    """POST JSON : {"domaine_id": 1, "article_id": 2,
    "loi_numero": "Loi 58-25", "article_numero": "30",
    "bo_numero": "BO 7510", "bo_date": "2026-11-20",
    "texte_arabe_nouveau": "...", "traduction_fr_nouvelle": "...",
    "nature": "MODIFIE", "avis_avocat_recu": false}.

    Reserve aux administrateurs. article_id est absent pour un
    article nouveau (AJOUTE). nature vaut AJOUTE, MODIFIE ou
    ABROGE ; sans nature, AJOUTE si pas d'article, MODIFIE sinon."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    if not _est_admin(request):
        return JsonResponse(
            {"erreur": "Reserve aux administrateurs."}, status=403
        )
    domaine = Domaine.objects.filter(pk=donnees.get("domaine_id")).first()
    if domaine is None:
        return JsonResponse(
            {"erreur": "Domaine introuvable."}, status=404
        )
    article = None
    if donnees.get("article_id") is not None:
        article = ArticleBO.objects.filter(
            pk=donnees.get("article_id")
        ).first()
        if article is None:
            return JsonResponse(
                {"erreur": "Article introuvable."}, status=404
            )
    bo_date = _date_iso(donnees.get("bo_date"))
    if bo_date is None:
        return JsonResponse(
            {"erreur": "Date du BO invalide (AAAA-MM-JJ)."}, status=400
        )
    nature = donnees.get("nature")
    if nature is not None and nature not in NATURES:
        return JsonResponse(
            {"erreur": "Nature de changement inconnue."}, status=400
        )
    texte = donnees.get("texte_arabe_nouveau", "")
    if nature != "ABROGE" and not texte:
        return JsonResponse(
            {"erreur": "Le nouveau texte arabe est obligatoire."},
            status=400,
        )
    try:
        veille = preparer_brouillon_veille(
            domaine=domaine,
            article_existant=article,
            loi_numero=donnees.get("loi_numero", ""),
            article_numero=donnees.get("article_numero", ""),
            bo_numero=donnees.get("bo_numero", ""),
            bo_date=bo_date,
            texte_arabe_nouveau=texte,
            traduction_fr_nouvelle=donnees.get(
                "traduction_fr_nouvelle", ""
            ),
            nature=nature,
            avis_avocat_recu=bool(
                donnees.get("avis_avocat_recu", False)
            ),
        )
    except ValueError as exc:
        return JsonResponse({"erreur": str(exc)}, status=400)
    return JsonResponse(
        {
            "statut": "EN_ATTENTE",
            "veille_id": veille.id,
            "nature": veille.diff_details.get("nature"),
        },
        status=201,
    )


@csrf_exempt
@jeton_api_requis
@require_POST
def api_publier_veille(request):
    """POST JSON : {"veille_id": 1, "confirmation_humaine": true}.

    Reserve aux administrateurs. Publie la mise a jour seulement
    avec la confirmation humaine explicite et l'avis ecrit de
    l'avocat enregistre sur la veille."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    if not _est_admin(request):
        return JsonResponse(
            {"erreur": "Reserve aux administrateurs."}, status=403
        )
    veille = VeilleBO.objects.filter(pk=donnees.get("veille_id")).first()
    if veille is None:
        return JsonResponse(
            {"erreur": "Veille introuvable."}, status=404
        )
    resultat = publier_mise_a_jour_bo(
        veille,
        request.user,
        confirmation_humaine=donnees.get("confirmation_humaine")
        is True,
    )
    if resultat["statut"] in ("REFUSE", "BLOQUE", "ERREUR"):
        return JsonResponse(
            {"erreur": resultat["message"]}, status=400
        )
    if resultat["statut"] == "DEJA_PUBLIEE":
        return JsonResponse(resultat, status=200)
    return JsonResponse(resultat)
