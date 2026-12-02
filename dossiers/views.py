"""API bordereau et bundle PDF d'un dossier F8 (lot 3,
section 4.8 du cahier des charges).

Bordereau JSON : citoyen proprietaire ou avocat destinataire.
Telechargement du bundle PDF : avocat destinataire, palier 2 ou 3,
dossier accepte, compteur de 72 heures non expire. Chaque
generation est journalisee dans le journal horodate.
"""
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET

from communs.constantes import DOSSIER_ACCEPTE
from comptes.jeton_api import jeton_api_requis
from dossiers.models import DossierF8
from dossiers.pdf_bundle import (
    generer_bundle_pdf,
    obtenir_liste_pieces_ordonnee,
)
from journal.models import JournalHorodate


def _dossier_ou_rien(dossier_id):
    """Dossier F8 avec ses profils, ou None si introuvable."""
    return (
        DossierF8.objects.select_related(
            "citoyen__utilisateur",
            "avocat__utilisateur",
            "specialite",
        )
        .filter(pk=dossier_id)
        .first()
    )


def _est_citoyen_proprietaire(request, dossier):
    return dossier.citoyen.utilisateur_id == request.user.id


def _est_avocat_destinataire(request, dossier):
    return dossier.avocat is not None and dossier.avocat.utilisateur_id == request.user.id


@jeton_api_requis
@require_GET
def api_bordereau_dossier(request, dossier_id):
    """GET : bordereau JSON du dossier (numero, nom, source,
    date de depot par piece), avec le total et la mention du
    dossier vide."""
    dossier = _dossier_ou_rien(dossier_id)
    if dossier is None:
        return JsonResponse(
            {"erreur": "Dossier introuvable."}, status=404
        )
    if not (
        _est_citoyen_proprietaire(request, dossier)
        or _est_avocat_destinataire(request, dossier)
    ):
        return JsonResponse(
            {"erreur": "Accès refusé à ce dossier."}, status=403
        )

    liste = obtenir_liste_pieces_ordonnee(dossier)
    data = [
        {
            "numero": item["numero"],
            "nom": item["nom"],
            "source": item["source"],
            "date_depot": item["date_depot"],
        }
        for item in liste
    ]
    return JsonResponse(
        {
            "dossier_id": dossier.id,
            "titre": dossier.titre,
            "total_pieces": len(data),
            "mention": "Aucune piece dans ce dossier"
            if not data
            else "",
            "pieces": data,
        }
    )


@jeton_api_requis
@require_GET
def api_telecharger_bundle_pdf(request, dossier_id):
    """GET : telecharge le bundle PDF du dossier (page de garde +
    pieces avec filigrane). Reserve a l'avocat destinataire,
    palier 2 ou 3, dossier accepte, compteur de 72 heures non
    expire. La generation est journalisee."""
    dossier = _dossier_ou_rien(dossier_id)
    if dossier is None:
        return JsonResponse(
            {"erreur": "Dossier introuvable."}, status=404
        )

    profil_avocat = getattr(request.user, "profil_avocat", None)
    if (
        request.user.role != "avocat"
        or profil_avocat is None
        or profil_avocat.palier not in (2, 3)
    ):
        return JsonResponse(
            {
                "erreur": "Fonctionnalité réservée aux avocats "
                "des paliers 2 et 3."
            },
            status=403,
        )
    if dossier.avocat_id != profil_avocat.id:
        return JsonResponse(
            {
                "erreur": "Vous devez accepter le dossier avant "
                "de générer le bundle PDF."
            },
            status=403,
        )
    if dossier.statut != DOSSIER_ACCEPTE:
        return JsonResponse(
            {
                "erreur": "Vous devez accepter le dossier avant "
                "de générer le bundle PDF."
            },
            status=403,
        )
    if dossier.compteur_expire:
        return JsonResponse(
            {"erreur": "Le compteur de 72 heures est expiré."},
            status=403,
        )

    pdf_bytes, bordereau = generer_bundle_pdf(dossier)

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_GENERATION_BUNDLE,
        acteur=request.user,
        dossier=dossier,
        details={
            "dossier_id": dossier.id,
            "total_pieces": len(bordereau),
        },
    )

    reponse = HttpResponse(pdf_bytes, content_type="application/pdf")
    reponse["Content-Disposition"] = (
        f'attachment; filename="bundle_pieces_{dossier.id}.pdf"'
    )
    return reponse
