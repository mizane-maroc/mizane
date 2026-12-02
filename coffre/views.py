"""Vues du coffre-fort (Lot 2).

Zone de depot personnelle du citoyen : organisation et date de
depot seulement. Le depot n'envoie rien a personne : aucun envoi
reseau vers un tiers, aucun courriel, aucune transmission. Les
pieces ne quittent le coffre que par l'action explicite de
l'utilisateur (transmission F8, Lot 4).

Les fichiers sont servis uniquement par la vue authentifiee de
telechargement, apres controle du proprietaire. Le repertoire media
n'est jamais expose par une URL publique directe.
"""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import get_valid_filename
from django.views.decorators.http import require_POST

from coffre.constantes import (
    NOMBRE_MAX_PIECES,
    TAILLE_MAX_LIBELLE,
    chemin_prive,
    formats_acceptes,
)
from coffre.forms import DepotPieceForm
from coffre.models import DepotCoffre
from dossiers.models import Coffre, Piece


def _coffre_de(request):
    """Coffre de l'utilisateur connecte, ou None sans profil citoyen."""
    try:
        citoyen = request.user.profil_citoyen
    except Exception:
        return None, None
    coffre, _cree = Coffre.objects.get_or_create(citoyen=citoyen)
    return citoyen, coffre


@login_required
def accueil(request):
    """Liste des pieces du coffre, avec le formulaire de depot.

    Les limites (taille, formats) sont affichees avant le depot.
    Chaque piece affiche sa date de depot et son domaine.
    """
    _citoyen, coffre = _coffre_de(request)
    pieces = []
    if coffre is not None:
        pieces = (
            coffre.pieces.select_related("depot_coffre__domaine")
            .order_by("date_depot")
            .all()
        )
    contexte = {
        "avertissement": settings.MIZANE_AVERTISSEMENT["fr"],
        "coffre": coffre,
        "pieces": pieces,
        "nombre_pieces": len(pieces),
        "nombre_max_pieces": NOMBRE_MAX_PIECES,
        "taille_max_libelle": TAILLE_MAX_LIBELLE,
        "formats_acceptes": sorted(formats_acceptes()),
        "formulaire": DepotPieceForm(),
    }
    return render(request, "coffre/accueil.html", contexte)


@login_required
def deposer(request):
    """Depot d'une piece : controle, stockage prive, enregistrement.

    Aucun envoi vers un tiers : le depot reste dans le coffre de
    l'utilisateur, sur le serveur au Maroc.
    """
    _citoyen, coffre = _coffre_de(request)
    if coffre is None:
        return redirect("coffre:accueil")
    if request.method != "POST":
        return redirect("coffre:accueil")
    formulaire = DepotPieceForm(request.POST, request.FILES)
    if not formulaire.is_valid():
        pieces = (
            coffre.pieces.select_related("depot_coffre__domaine")
            .order_by("date_depot")
            .all()
        )
        contexte = {
            "avertissement": settings.MIZANE_AVERTISSEMENT["fr"],
            "coffre": coffre,
            "pieces": pieces,
            "nombre_pieces": len(pieces),
            "nombre_max_pieces": NOMBRE_MAX_PIECES,
            "taille_max_libelle": TAILLE_MAX_LIBELLE,
            "formats_acceptes": sorted(formats_acceptes()),
            "formulaire": formulaire,
        }
        return render(request, "coffre/accueil.html", contexte)
    if coffre.pieces.count() >= NOMBRE_MAX_PIECES:
        formulaire.add_error(
            None,
            "Coffre plein : nombre maximal de pieces atteint ("
            f"{NOMBRE_MAX_PIECES}).",
        )
        pieces = (
            coffre.pieces.select_related("depot_coffre__domaine")
            .order_by("date_depot")
            .all()
        )
        contexte = {
            "avertissement": settings.MIZANE_AVERTISSEMENT["fr"],
            "coffre": coffre,
            "pieces": pieces,
            "nombre_pieces": len(pieces),
            "nombre_max_pieces": NOMBRE_MAX_PIECES,
            "taille_max_libelle": TAILLE_MAX_LIBELLE,
            "formats_acceptes": sorted(formats_acceptes()),
            "formulaire": formulaire,
        }
        return render(request, "coffre/accueil.html", contexte)
    fichier = formulaire.cleaned_data["fichier"]
    domaine = formulaire.cleaned_data["domaine"]
    nature = formulaire.cleaned_data["nature"]
    nom_sain = get_valid_filename(fichier.name)
    piece = Piece(
        coffre=coffre,
        nom_fichier=fichier.name,
        nature=nature,
        source=Piece.SOURCE_COFFRE,
    )
    piece.fichier.save(
        chemin_prive(request.user.id, nom_sain), fichier, save=False
    )
    piece.full_clean()
    piece.save()
    DepotCoffre.objects.create(piece=piece, domaine=domaine)
    return redirect("coffre:accueil")


@login_required
def telecharger(request, piece_id):
    """Telechargement d'une piece, reserve a son proprietaire.

    Aucune URL publique directe : le fichier n'est servi que par
    cette vue, apres controle du proprietaire. Toute autre demande
    recoit une page non trouvee, sans indiquer si la piece existe.
    """
    piece = get_object_or_404(Piece, pk=piece_id)
    try:
        proprietaire = piece.coffre.citoyen.utilisateur
    except Exception:
        raise Http404("Piece introuvable.")
    if piece.coffre is None or proprietaire != request.user:
        raise Http404("Piece introuvable.")
    if not piece.fichier:
        raise Http404("Piece introuvable.")
    return FileResponse(
        piece.fichier.open("rb"),
        as_attachment=True,
        filename=piece.nom_fichier,
    )


@login_required
@require_POST
def supprimer(request, piece_id):
    """Retrait d'une piece du coffre, reserve a son proprietaire."""
    piece = get_object_or_404(Piece, pk=piece_id)
    try:
        proprietaire = piece.coffre.citoyen.utilisateur
    except Exception:
        raise Http404("Piece introuvable.")
    if piece.coffre is None or proprietaire != request.user:
        raise Http404("Piece introuvable.")
    if piece.fichier:
        piece.fichier.delete(save=False)
    piece.delete()
    return redirect("coffre:accueil")
