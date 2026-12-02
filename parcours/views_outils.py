"""Pages autonomes pour les outils Mizane deja presents en services."""
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, render

from comptes.models import Citoyen
from corpus.models import AbonnementDomaineVeille, Domaine
from dossiers.services_alerte_impact import basculer_suivi_domaine_veille
from moteur.services_diagnostic_unifie import executer_diagnostic_unifie
from parcours.services_whatsapp_guide import (
    PasserelleWhatsAppSimulation,
    obtenir_ou_reprendre_fil,
    traiter_etape_whatsapp,
)


def _citoyen(request):
    if not request.user.is_authenticated:
        return None
    return Citoyen.objects.filter(utilisateur=request.user).first()


STATUTS_DIAGNOSTIC_LISIBLES = {
    "en_cours": "Diagnostic en cours : précise ton problème pour obtenir une orientation.",
    "oriente": "Orientation trouvée dans le corpus vérifié.",
}


def page_diagnostic(request):
    q = (request.GET.get("q") or "").strip()
    resultat = None
    erreur = ""
    proches = []
    if q:
        try:
            resultat = executer_diagnostic_unifie(
                utilisateur=request.user if request.user.is_authenticated else None,
                citoyen=_citoyen(request),
                texte_repli=q,
                persister_session=False,
            )
            if resultat is not None and resultat.question_active is None:
                from moteur.services import MoteurReponses

                reponse_moteur = MoteurReponses().repondre(q)
                proches = reponse_moteur.get("questions_proches") or []
                if reponse_moteur.get("question"):
                    proches = [reponse_moteur["question"]] + proches
        except Exception:
            erreur = (
                "Le diagnostic n'a pas pu aboutir. Reformule ton "
                "problème ou utilise la recherche."
            )
    statut_lisible = ""
    if resultat is not None:
        statut_lisible = STATUTS_DIAGNOSTIC_LISIBLES.get(
            resultat.statut_qualification,
            "Diagnostic terminé.",
        )
    return render(
        request,
        "parcours/diagnostic.html",
        {
            "q": q,
            "resultat": resultat,
            "erreur": erreur,
            "proches": proches,
            "statut_lisible": statut_lisible,
        },
    )


def page_whatsapp(request):
    fil = None
    resultat = None
    message = ""
    if request.user.is_authenticated:
        try:
            fil = obtenir_ou_reprendre_fil(request.user)
            if request.method == "POST":
                entree = (request.POST.get("entree") or "").strip()
                resultat = traiter_etape_whatsapp(
                    fil, entree, PasserelleWhatsAppSimulation()
                )
                fil.refresh_from_db()
                message = "Étape WhatsApp traitée en simulation, sans envoi réel."
        except Exception as exc:
            message = str(exc)
    return render(
        request,
        "parcours/whatsapp.html",
        {"fil": fil, "resultat": resultat, "message": message},
    )


def page_alerte_impact(request):
    domaines = Domaine.objects.order_by("nom")[:100]
    suivis = {}
    message = ""
    if request.user.is_authenticated:
        if request.method == "POST":
            domaine = get_object_or_404(Domaine, pk=request.POST.get("domaine_id"))
            actif = request.POST.get("actif") == "1"
            try:
                basculer_suivi_domaine_veille(
                    utilisateur=request.user, domaine=domaine, actif=actif
                )
                message = "Suivi du domaine mis à jour."
            except ValidationError as exc:
                message = "; ".join(exc.messages)
        suivis = {
            abonnement.domaine_id: abonnement.actif
            for abonnement in AbonnementDomaineVeille.objects.filter(
                utilisateur=request.user
            )
        }
    lignes = [
        {"domaine": domaine, "actif": suivis.get(domaine.pk, False)}
        for domaine in domaines
    ]
    return render(
        request,
        "parcours/alerte_impact.html",
        {"lignes": lignes, "message": message},
    )
