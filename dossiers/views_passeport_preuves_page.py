"""Page autonome du Passeport de preuves."""
from datetime import date

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, render

from comptes.models import Citoyen
from corpus.models import Domaine
from dossiers.models import Piece
from dossiers.models_passeport_preuves import FaitChronologique, PasseportPreuves
from dossiers.services_passeport_preuves import (
    cartographier_pieces_passeport,
    creer_passeport_preuves,
    enregistrer_fait_chronologique,
    obtenir_chronologie_ordonnee,
    rattacher_piece_au_fait,
    verser_vers_dossier_f8,
)


def _citoyen(request):
    if not request.user.is_authenticated:
        return None
    return Citoyen.objects.filter(utilisateur=request.user).first()


def page_passeport_preuves(request):
    citoyen = _citoyen(request)
    message = ""
    passeports = []
    passeport = None
    chronologie = []
    cartographie = None
    if citoyen:
        if request.method == "POST":
            action = request.POST.get("action")
            try:
                if action == "creer":
                    domaine = None
                    domaine_id = request.POST.get("domaine_id")
                    if domaine_id:
                        domaine = get_object_or_404(Domaine, pk=domaine_id)
                    passeport = creer_passeport_preuves(
                        citoyen,
                        request.POST.get("titre") or "Mon passeport de preuves",
                        request.POST.get("type_situation") or "situation",
                        domaine=domaine,
                    )
                    message = "Passeport de preuves créé."
                elif action == "rattacher":
                    passeport = get_object_or_404(
                        PasseportPreuves,
                        pk=request.POST.get("passeport_id"),
                        citoyen=citoyen,
                    )
                    fait = get_object_or_404(
                        FaitChronologique,
                        pk=request.POST.get("fait_id"),
                        passeport=passeport,
                    )
                    piece = get_object_or_404(
                        Piece,
                        pk=request.POST.get("piece_id"),
                        coffre__citoyen=citoyen,
                    )
                    rattacher_piece_au_fait(
                        fait,
                        piece,
                        code_categorie=request.POST.get("code_categorie") or "",
                    )
                    message = "Piece rattachee au fait."
                elif action == "dossier":
                    passeport = get_object_or_404(
                        PasseportPreuves,
                        pk=request.POST.get("passeport_id"),
                        citoyen=citoyen,
                    )
                    verser_vers_dossier_f8(passeport)
                    message = "Dossier prepare depuis le passeport."
                elif action == "fait":
                    passeport = get_object_or_404(
                        PasseportPreuves,
                        pk=request.POST.get("passeport_id"),
                        citoyen=citoyen,
                    )
                    enregistrer_fait_chronologique(
                        passeport,
                        request.user,
                        date.fromisoformat(request.POST.get("date_fait")),
                        request.POST.get("intitule") or "Fait",
                        description=request.POST.get("description") or "",
                    )
                    message = "Fait ajouté à la chronologie."
            except (ValidationError, ValueError) as exc:
                message = str(exc)
        passeports = list(PasseportPreuves.objects.filter(citoyen=citoyen)[:10])
        passeport_id = request.GET.get("passeport") or (passeport.pk if passeport else None)
        if passeport_id:
            passeport = PasseportPreuves.objects.filter(
                pk=passeport_id, citoyen=citoyen
            ).first()
        elif passeports:
            passeport = passeports[0]
        if passeport:
            chronologie = obtenir_chronologie_ordonnee(passeport)
            cartographie = cartographier_pieces_passeport(passeport)
    return render(
        request,
        "dossiers/passeport_preuves.html",
        {
            "citoyen": citoyen,
            "passeports": passeports,
            "passeport": passeport,
            "chronologie": chronologie,
            "cartographie": cartographie,
            "domaines": Domaine.objects.order_by("nom")[:100],
            "pieces_coffre": Piece.objects.filter(coffre__citoyen=citoyen).order_by("date_depot", "pk") if citoyen else [],
            "message": message,
        },
    )
