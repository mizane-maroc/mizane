"""Page autonome du Passeport de preuves, en parcours guide en 4 etapes.

Etape 1 : creer un passeport. Etape 2 : ajouter des faits.
Etape 3 : rattacher des pieces. Etape 4 : preparer le dossier.

Regle d'or de cette page : chaque action reussie redirige (PRG) vers
la page avec le passeport concerne selectionne, et son effet est
visible immediatement (liste des passeports, domaine affiche,
compteurs, message precis). Un clic sans effet visible est interdit.
"""
from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from comptes.models import Citoyen, nettoyer_texte_simple
from comptes.services_annuaire import avocats_listables
from corpus.models import Domaine
from dossiers.models import Piece
from dossiers.models_passeport_preuves import FaitChronologique, PasseportPreuves
from dossiers.services_passeport_preuves import (
    CATEGORIES_RATTACHEMENT,
    cartographier_pieces_passeport,
    creer_passeport_preuves,
    enregistrer_fait_chronologique,
    obtenir_chronologie_ordonnee,
    rattacher_piece_au_fait,
    transmettre_passeport_preuves_f8,
    verser_vers_dossier_f8,
)


def _citoyen(request):
    if not request.user.is_authenticated:
        return None
    return Citoyen.objects.filter(utilisateur=request.user).first()


def _lire_date_fait(valeur):
    """Accepte jj/mm/aaaa (affiche sur la page) ou aaaa-mm-jj."""
    texte = (valeur or "").strip()
    if not texte:
        raise ValueError(
            "Date manquante : ecris-la comme jj/mm/aaaa, par exemple 01/12/2026."
        )
    for format_date in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texte, format_date).date()
        except ValueError:
            continue
    raise ValueError(
        "Date invalide : ecris-la comme jj/mm/aaaa, par exemple 01/12/2026."
    )


def _rediriger(passeport, code_ok="", ancre=""):
    url = reverse("dossiers:page_passeport_preuves")
    destination = "%s?passeport=%s" % (url, passeport.pk)
    if code_ok:
        destination += "&ok=" + code_ok
    if ancre:
        destination += "#" + ancre
    return redirect(destination)


def _message_ok(code, passeport, nombre_passeports, nombre_faits):
    domaine = passeport.domaine.nom if passeport.domaine else "Sans domaine"
    if code == "cree":
        pluriel = "s" if nombre_passeports > 1 else ""
        return (
            'Passeport "%s" créé (domaine : %s). '
            "Tu as maintenant %s passeport%s. "
            "Prochaine étape : ajoute ton premier fait."
            % (passeport.titre, domaine, nombre_passeports, pluriel)
        )
    if code == "fait":
        pluriel = "s" if nombre_faits > 1 else ""
        return (
            "Fait ajouté à la chronologie. "
            "Ton passeport compte maintenant %s fait%s. "
            "Prochaine étape : rattacher une pièce à ce fait."
            % (nombre_faits, pluriel)
        )
    if code == "rattacher":
        return "Pièce rattachée au fait. Prochaine étape : préparer le dossier."
    if code == "dossier":
        return "Dossier préparé depuis le passeport. Tu peux le retrouver dans tes dossiers."
    if code == "transmis":
        destinataire = ""
        if passeport.dossier_f8_id and passeport.dossier_f8.avocat_id:
            destinataire = " à %s" % nettoyer_texte_simple(
                passeport.dossier_f8.avocat.nom_complet
            )
        return (
            "Dossier transmis%s. L'avocat a 72 heures pour "
            "accepter ou refuser, tu seras notifié ici."
            % destinataire
        )
    return ""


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
                    return _rediriger(passeport, "cree", "etape-2")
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
                    return _rediriger(passeport, "rattacher", "etape-4")
                elif action == "dossier":
                    passeport = get_object_or_404(
                        PasseportPreuves,
                        pk=request.POST.get("passeport_id"),
                        citoyen=citoyen,
                    )
                    verser_vers_dossier_f8(passeport)
                    return _rediriger(passeport, "dossier", "resultat")
                elif action == "transmettre":
                    passeport = get_object_or_404(
                        PasseportPreuves,
                        pk=request.POST.get("passeport_id"),
                        citoyen=citoyen,
                    )
                    if passeport.statut == PasseportPreuves.STATUT_TRANSMIS:
                        message = "Ce dossier a déjà été transmis à un avocat."
                    elif not passeport.dossier_f8_id:
                        message = "Prépare d'abord le dossier avant de le transmettre."
                    elif request.POST.get("consentement") != "oui":
                        message = "Le consentement explicite est obligatoire avant transmission."
                    else:
                        avocat = avocats_listables().filter(
                            pk=request.POST.get("avocat_id")
                        ).first()
                        if avocat is None:
                            message = "Avocat introuvable dans l'annuaire."
                        else:
                            resultat = transmettre_passeport_preuves_f8(
                                passeport,
                                avocat,
                                consentement_explicite=True,
                            )
                            if resultat.get("statut") == "TRANSMIS":
                                return _rediriger(
                                    passeport, "transmis", "resultat"
                                )
                            message = resultat.get(
                                "message", "Transmission impossible."
                            )
                elif action == "fait":
                    passeport = get_object_or_404(
                        PasseportPreuves,
                        pk=request.POST.get("passeport_id"),
                        citoyen=citoyen,
                    )
                    enregistrer_fait_chronologique(
                        passeport,
                        request.user,
                        _lire_date_fait(request.POST.get("date_fait")),
                        request.POST.get("intitule") or "Fait",
                        description=request.POST.get("description") or "",
                    )
                    return _rediriger(passeport, "fait", "etape-3")
            except (ValidationError, ValueError) as exc:
                message = str(exc)
        passeports = list(
            PasseportPreuves.objects.filter(citoyen=citoyen).order_by("cree_le", "pk")
        )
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
        code_ok = request.GET.get("ok") or ""
        if code_ok and passeport:
            message = _message_ok(
                code_ok, passeport, len(passeports), len(chronologie)
            )
    nombre_pieces = sum(len(fait.get("pieces") or []) for fait in chronologie)
    avocats_transmission = []
    avocat_preselectionne = None
    if (
        citoyen
        and passeport
        and passeport.dossier_f8_id
        and passeport.statut != PasseportPreuves.STATUT_TRANSMIS
    ):
        avocats_transmission = list(
            avocats_listables().prefetch_related("specialites")
        )
        demande = request.GET.get("avocat")
        if demande:
            for candidat in avocats_transmission:
                if str(candidat.pk) == str(demande):
                    avocat_preselectionne = candidat
                    break
    if not passeport:
        etape = 1
    elif passeport.dossier_f8_id:
        etape = 4
    elif nombre_pieces > 0:
        etape = 4
    elif len(chronologie) > 0:
        etape = 3
    else:
        etape = 2
    return render(
        request,
        "dossiers/passeport_preuves.html",
        {
            "citoyen": citoyen,
            "passeports": passeports,
            "nombre_passeports": len(passeports),
            "passeport": passeport,
            "chronologie": chronologie,
            "nombre_faits": len(chronologie),
            "nombre_pieces": nombre_pieces,
            "cartographie": cartographie,
            "categories_rattachement": CATEGORIES_RATTACHEMENT,
            "etape": etape,
            "domaines": Domaine.objects.order_by("nom")[:100],
            "avocats_transmission": avocats_transmission,
            "avocat_preselectionne": avocat_preselectionne,
            "pieces_coffre": Piece.objects.filter(coffre__citoyen=citoyen).order_by("date_depot", "pk") if citoyen else [],
            "message": message,
        },
    )
