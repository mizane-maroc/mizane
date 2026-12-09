"""Pages contrôleur de document avant signature.

Citoyen : colle le texte d'un document ou joint un fichier, une photo
ou un scan. Le texte lu est affiché pour vérification avant analyse.
Avocat : même analyse, réservée aux comptes avocats.
Aucun texte juridique n'est inventé ici : seul le service
d'analyse existant est appelé.
"""
from pathlib import Path
import tempfile

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from communaute.services_traducteur import analyser_clauses_avant_signature
from comptes.models import Avocat
from dossiers.services_lecture_document_f0 import extraire_texte_document_f0


def _analyser(request, destinataire="citoyen"):
    texte = (request.POST.get("texte") or "").strip()
    resultat = None
    message = ""
    confirmation_requise = request.POST.get("extraction_en_cours") == "1"
    if request.method == "POST":
        action = (request.POST.get("action") or "analyser").strip()
        if action == "extraire":
            fichier = request.FILES.get("fichier")
            if fichier is None:
                message = "Choisis un fichier, une photo ou un scan."
            else:
                suffixe = Path(fichier.name or "document").suffix
                with tempfile.NamedTemporaryFile(suffix=suffixe) as tmp:
                    for morceau in fichier.chunks():
                        tmp.write(morceau)
                    tmp.flush()
                    extraction = extraire_texte_document_f0(
                        chemin_fichier=tmp.name,
                        nom_fichier=fichier.name,
                        taille_octets=fichier.size,
                    )
                if extraction["succes"]:
                    texte = extraction["texte_extrait"]
                    confirmation_requise = True
                    message = (
                        "Texte lu. Vérifie ou corrige le texte, confirme, "
                        "puis lance le contrôle."
                    )
                else:
                    message = (
                        "Lecture impossible. Colle le texte manuellement "
                        "ou joins une photo plus nette."
                    )
        elif not texte:
            message = "Colle le texte du document ou joins un fichier à contrôler."
        elif confirmation_requise and request.POST.get("confirmer_texte") != "1":
            message = "Confirme le texte lu avant le contrôle."
        else:
            resultat = analyser_clauses_avant_signature(
                texte, destinataire=destinataire
            )
            if destinataire == "avocat":
                message = (
                    "Contrôle terminé. Vérifier les alertes et conseiller "
                    "le client avant signature."
                )
            else:
                message = "Contrôle terminé. Lis les alertes avant de signer."
            confirmation_requise = False
    return texte, resultat, message, confirmation_requise


@login_required
def page_controleur_citoyen(request):
    texte, resultat, message, confirmation_requise = _analyser(request)
    return render(
        request,
        "dossiers/controleur.html",
        {
            "texte": texte,
            "resultat": resultat,
            "message": message,
            "confirmation_requise": confirmation_requise,
            "titre_page": "Contrôleur de document avant signature",
            "destinataire": "citoyen",
        },
    )


@login_required
def page_controleur_avocat(request):
    if not Avocat.objects.filter(utilisateur=request.user).exists():
        return redirect(
            f"{reverse('comptes:page_connexion')}?next="
            f"{reverse('dossiers:page_controleur_avocat')}"
        )
    texte, resultat, message, confirmation_requise = _analyser(
        request, destinataire="avocat"
    )
    return render(
        request,
        "dossiers/controleur.html",
        {
            "texte": texte,
            "resultat": resultat,
            "message": message,
            "confirmation_requise": confirmation_requise,
            "titre_page": "Contrôleur de clauses, espace avocat",
            "destinataire": "avocat",
        },
    )
