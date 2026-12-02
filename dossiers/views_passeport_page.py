"""Page HTML du Passeport juridique familial et MRE."""
from django.shortcuts import render

from comptes.models import Citoyen
from dossiers.models import Passeport
from dossiers.services_passeport import enregistrer_brouillon_passeport, marquer_passeport_pret


def _lignes(texte):
    return [ligne.strip() for ligne in (texte or "").splitlines() if ligne.strip()]


def page_passeport(request):
    message = ""
    citoyen = None
    passeport = None
    if request.user.is_authenticated:
        citoyen = Citoyen.objects.filter(utilisateur=request.user).first()
    if request.method == "POST":
        if not request.user.is_authenticated:
            message = "Connecte-toi pour créer ton passeport."
        elif citoyen is None:
            message = "Réservé aux comptes citoyens."
        else:
            resultat = enregistrer_brouillon_passeport(
                citoyen,
                personne_confiance_nom=request.POST.get("personne_confiance_nom", ""),
                personne_confiance_contact=request.POST.get("personne_confiance_contact", ""),
                inventaire_patrimoine=_lignes(request.POST.get("inventaire_patrimoine", "")),
                situation_familiale={"note": request.POST.get("situation_familiale", "").strip()},
                membres_famille=_lignes(request.POST.get("membres_famille", "")),
            )
            message = resultat.get("message") or resultat.get("statut", "")
            if request.POST.get("action") == "pret":
                resultat_pret = marquer_passeport_pret(citoyen)
                message = resultat_pret.get("message") or resultat_pret.get("statut", "")
    if citoyen is not None:
        passeport = Passeport.objects.filter(citoyen=citoyen).first()
    return render(
        request,
        "dossiers/passeport.html",
        {"citoyen": citoyen, "passeport": passeport, "message": message},
    )
