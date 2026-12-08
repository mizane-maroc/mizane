"""Pages HTML fonctionnelles des services communauté.

Ces pages utilisent les services réels de la plateforme : Mode crise,
Boîte à idées et Bourse avocats. Elles ne créent aucune donnée fictive.
"""
from django.shortcuts import get_object_or_404, render

from communaute.donnees_sos import (
    FICHES_SOS,
    avertissement_sos,
    fiche_sos_localisee,
    lister_situations_crise,
    obtenir_situation_crise,
)
from communaute.models import Idee, NoteBourse, SignalementNoteBourse
from communaute.services_bourse import (
    DISCLAIMER_BOURSE_OBLIGATOIRE,
    REGLES_GOUVERNANCE_BOURSE,
    _profil_avocat_verifie,
    corriger_note_bourse,
    publier_note_bourse,
    signaler_note_bourse,
    solde_credits_bourse,
)
from communaute.services_crise import ErreurSituationCrise, executer_etape_crise
from communaute.services_idees import soumettre_idee, voter_pour_idee
from corpus.models import Domaine

LANGUES = ("fr", "ar", "dar", "en")


def _langue(request):
    langue = request.GET.get("langue") or request.POST.get("langue") or "fr"
    return langue if langue in LANGUES else "fr"


def page_sos(request):
    langue = _langue(request)
    return render(
        request,
        "communaute/sos.html",
        {
            "fiches": [
                fiche_sos_localisee(fiche, langue=langue)
                for fiche in FICHES_SOS
            ],
            "avertissement": avertissement_sos(langue),
            "langue": langue,
        },
    )


def page_crise(request):
    langue = _langue(request)
    code = request.POST.get("code") or request.GET.get("code") or ""
    try:
        etape = int(request.POST.get("etape") or request.GET.get("etape") or 1)
    except (TypeError, ValueError):
        etape = 1
    etape = etape if etape in (1, 2, 3) else 1
    situation = obtenir_situation_crise(code, langue=langue) if code else None
    resultat = None
    message = ""
    if request.user.is_authenticated and code:
        try:
            resultat = executer_etape_crise(
                utilisateur=request.user,
                etape=etape,
                code_situation=code,
                langue=langue,
                pieces_cochees=request.POST.getlist("pieces") if request.method == "POST" else None,
            )
            situation = resultat.get("situation") or situation
            if request.method == "POST":
                message = "Session crise enregistrée."
        except ErreurSituationCrise as exc:
            message = str(exc)
    return render(
        request,
        "communaute/crise.html",
        {
            "situations": lister_situations_crise(langue=langue),
            "situation": situation,
            "etape": etape,
            "langue": langue,
            "resultat": resultat,
            "message": message,
            "avertissement": avertissement_sos(langue),
        },
    )


def page_idees(request):
    message = ""
    if request.method == "POST":
        if not request.user.is_authenticated:
            message = "Connecte-toi pour soumettre ou voter."
        elif request.POST.get("action") == "voter":
            idee = get_object_or_404(Idee, pk=request.POST.get("idee_id"))
            resultat = voter_pour_idee(idee, request.user)
            message = resultat.get("message") or resultat.get("statut", "")
        else:
            domaine = None
            domaine_id = request.POST.get("domaine_id")
            if domaine_id:
                domaine = Domaine.objects.filter(pk=domaine_id).first()
            resultat = soumettre_idee(
                request.user,
                request.POST.get("categorie", ""),
                domaine,
                description_texte=request.POST.get("description", ""),
            )
            message = resultat.get("message") or "Idée reçue. Elle reste privée avant validation."
    idees = Idee.objects.filter(statut=Idee.STATUT_PUBLIEE).order_by("-nombre_votes", "-cree_le")
    return render(
        request,
        "communaute/idees.html",
        {
            "idees": idees,
            "categories": Idee.CATEGORIES,
            "domaines": Domaine.objects.all().order_by("nom"),
            "message": message,
        },
    )


def page_bourse(request):
    avocat_connecte = (
        _profil_avocat_verifie(request.user)
        if request.user.is_authenticated
        else None
    )
    peut_publier = avocat_connecte is not None
    message = ""
    if request.method == "POST":
        if not peut_publier:
            message = (
                "Acces reserve aux avocats partenaires verifies."
                if request.user.is_authenticated
                else "Connecte-toi avec un compte avocat vérifié pour publier."
            )
        elif request.POST.get("action") == "signaler":
            note = get_object_or_404(NoteBourse, pk=request.POST.get("note_id"))
            resultat = signaler_note_bourse(
                request.user,
                note,
                request.POST.get("motif", ""),
                request.POST.get("detail", ""),
            )
            message = resultat.get("message") or resultat.get("statut", "")
        elif request.POST.get("action") == "corriger":
            note = get_object_or_404(NoteBourse, pk=request.POST.get("note_id"))
            resultat = corriger_note_bourse(
                request.user,
                note,
                request.POST.get("titre", ""),
                request.POST.get("contenu", ""),
            )
            message = resultat.get("message") or resultat.get("statut", "")
        else:
            domaine = None
            domaine_id = request.POST.get("domaine_id")
            if domaine_id:
                domaine = Domaine.objects.filter(pk=domaine_id).first()
            resultat = publier_note_bourse(
                request.user,
                domaine,
                None,
                request.POST.get("juridiction", ""),
                request.POST.get("titre", ""),
                request.POST.get("contenu", ""),
            )
            message = resultat.get("message") or resultat.get("statut", "")
    if peut_publier:
        notes = (
            NoteBourse.objects.select_related("avocat", "domaine", "article_bo")
            .prefetch_related("signalements")
            .filter(statut=NoteBourse.STATUT_PUBLIE, est_masquee_moderation=False)
            .order_by("-date_publication", "-cree_le")
        )
    else:
        notes = NoteBourse.objects.none()
    solde_bourse = None
    if request.user.is_authenticated:
        solde = solde_credits_bourse(request.user)
        if solde.get("statut") == "OK":
            solde_bourse = solde
    return render(
        request,
        "communaute/bourse.html",
        {
            "notes": notes,
            "domaines": Domaine.objects.all().order_by("nom"),
            "message": message,
            "peut_publier": peut_publier,
            "regles_gouvernance": REGLES_GOUVERNANCE_BOURSE,
            "disclaimer_bourse": DISCLAIMER_BOURSE_OBLIGATOIRE,
            "motifs_signalement": SignalementNoteBourse.MOTIFS,
            "avocat_connecte": avocat_connecte,
            "solde_bourse": solde_bourse,
        },
    )
