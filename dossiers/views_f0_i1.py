"""Vue de la page de depot F0 avec confirmation du texte avant analyse (lot I, I1)."""

from pathlib import Path
import tempfile

from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from communs.constantes import LANGUES, LANGUE_FR
from dossiers.services_lecture_document_f0 import (
    LANGUES_OCR_TESSERACT,
    extraire_texte_document_f0,
    valider_texte_pour_chainage_f1,
)


def _texte_ui_i1():
    """Libelles simples en francais pour la page de depot F0."""
    return {
        "titre": "Depot de document (F0)",
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


@require_http_methods(["GET", "POST"])
def page_depot_f0(request):
    """Page de televersement, extraction F0 et confirmation du texte avant chainage F1."""
    langue = (request.GET.get("langue") or request.POST.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )

    resultat_extraction = None
    texte_edite = ""
    validation_f1 = None
    erreur_formulaire = None

    if request.method == "POST":
        action = (request.POST.get("action") or "extraire").strip()
        if action == "confirmer":
            texte_edite = request.POST.get("texte_extrait", "")
            confirme = request.POST.get("confirmer_texte") == "1"
            extraction_precedente = {
                "succes": bool(request.POST.get("extraction_succes") == "1"),
                "methode": request.POST.get("extraction_methode") or None,
                "extension": request.POST.get("extraction_extension") or "",
                "texte_extrait": request.POST.get("texte_extrait", ""),
                "confirmation_requise": True,
                "autorise_chainage_f1": False,
                "saisie_manuelle_proposee": True,
            }
            validation_f1 = valider_texte_pour_chainage_f1(
                resultat_extraction=extraction_precedente,
                texte_utilisateur_confirme=texte_edite,
                utilisateur_a_confirme=confirme,
            )
            if validation_f1["autorise_chainage_f1"]:
                request.session["f0_texte_confirme"] = validation_f1["texte_a_traduire"]
                request.session["f0_texte_confirme_valide"] = True
                return redirect(f"{reverse('dossiers:page_depot_f0')}?confirme=1&langue={langue}")
        else:
            fichier = request.FILES.get("fichier")
            if fichier is None:
                erreur_formulaire = "Veuillez choisir un fichier avant de lancer l'extraction."
            else:
                suffixe = Path(fichier.name or "document").suffix
                with tempfile.NamedTemporaryFile(suffix=suffixe) as tmp:
                    for morceau in fichier.chunks():
                        tmp.write(morceau)
                    tmp.flush()
                    resultat_extraction = extraire_texte_document_f0(
                        chemin_fichier=tmp.name,
                        nom_fichier=fichier.name,
                        taille_octets=fichier.size,
                        langues_ocr=LANGUES_OCR_TESSERACT,
                    )
                    texte_edite = resultat_extraction.get("texte_extrait", "")

    texte_confirme_session = request.session.get("f0_texte_confirme", "")
    texte_confirme_valide = bool(request.session.get("f0_texte_confirme_valide", False))

    contexte = {
        "t": _texte_ui_i1(),
        "langue": langue,
        "langues": LANGUES,
        "avertissement": avertissement,
        "erreur_formulaire": erreur_formulaire,
        "resultat_extraction": resultat_extraction,
        "texte_edite": texte_edite,
        "validation_f1": validation_f1,
        "texte_confirme_session": texte_confirme_session,
        "texte_confirme_valide": texte_confirme_valide,
    }
    return render(request, "dossiers/depot_f0.html", contexte)
