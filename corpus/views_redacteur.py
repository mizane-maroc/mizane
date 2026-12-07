"""Page redacteur d'actes : modeles Mizane actifs et, pour l'avocat
connecte, ses modeles personnels."""
import re
import tempfile
from pathlib import Path

from django.shortcuts import render

from corpus.models import ModeleActe, ModelePersonnelAvocat
from corpus.views_modeles_personnels import avocat_connecte
from dossiers.services_lecture_document_f0 import extraire_texte_document_f0


def _remplir_variables(texte, valeurs):
    def remplacement(morceau):
        return valeurs.get(morceau.group(1), morceau.group(0))

    return re.sub(r"\{(\w+)\}", remplacement, texte)


def _extraire_fichier(fichier):
    suffixe = Path(fichier.name).suffix
    with tempfile.NamedTemporaryFile(suffix=suffixe, delete=False) as tmp:
        for bloc in fichier.chunks():
            tmp.write(bloc)
        chemin = tmp.name
    try:
        return extraire_texte_document_f0(chemin)
    finally:
        Path(chemin).unlink(missing_ok=True)


def page_redacteur(request):
    modeles = ModeleActe.objects.filter(statut="actif")
    avocat = avocat_connecte(request)
    modeles_personnels = (
        ModelePersonnelAvocat.objects.filter(
            avocat=avocat,
            statut_activation=ModelePersonnelAvocat.ACTIVATION_ACTIF,
        )
        if avocat is not None
        else ModelePersonnelAvocat.objects.none()
    )
    apercu = ""
    message = ""
    valeurs = {cle: request.POST.get(cle, "") for cle in ("modele", "langue_modele", "nom", "ville", "date", "objet", "faits", "pieces")}
    if request.method == "GET":
        choix_get = request.GET.get("modele", "")
        if choix_get.isdigit() and modeles.filter(id=choix_get).exists():
            valeurs["modele"] = choix_get
        else:
            type_get = request.GET.get("type", "")
            if type_get:
                premier = modeles.filter(type_acte=type_get).order_by("id").first()
                if premier is not None:
                    valeurs["modele"] = str(premier.id)
    confirmation_requise = False
    if request.method == "POST" and request.POST.get("action") == "extraire":
        fichier = request.FILES.get("fichier_pieces")
        if fichier is None:
            message = "Choisis un fichier, une photo ou un scan."
        else:
            resultat = _extraire_fichier(fichier)
            if resultat.get("succes") and resultat.get("texte_extrait", "").strip():
                ajout = f"Document joint : {fichier.name}\n{resultat['texte_extrait'].strip()}"
                valeurs["pieces"] = (valeurs["pieces"].strip() + "\n\n" + ajout).strip()
                confirmation_requise = True
                message = "Texte lu et ajouté aux pièces. Vérifie ou corrige, confirme, puis prépare l'acte."
            else:
                message = "Lecture impossible. Écris les pièces manuellement ou joins une photo plus nette."
    elif request.method == "POST":
        if request.POST.get("extraction_en_cours") == "1" and request.POST.get("confirmation_texte") != "1":
            confirmation_requise = True
            message = "Confirme le texte lu avant de préparer l'acte."
        else:
            choix = request.POST.get("modele", "")
            texte = None
            if choix.startswith("perso-") and avocat is not None:
                modele_perso = modeles_personnels.filter(
                    id=choix.removeprefix("perso-")
                ).first()
                if modele_perso is not None:
                    texte = modele_perso.texte
            else:
                modele = modeles.filter(id=choix).first()
                if modele is not None:
                    if (
                        request.POST.get("langue_modele") == "ar"
                        and modele.texte_modele_ar.strip()
                    ):
                        texte = modele.texte_modele_ar
                    else:
                        texte = modele.texte_modele
            if texte is not None:
                apercu = _remplir_variables(texte, valeurs)
    return render(
        request,
        "corpus/redacteur.html",
        {
            "modeles": modeles,
            "modeles_personnels": modeles_personnels,
            "apercu": apercu,
            "message": message,
            "valeurs": valeurs,
            "confirmation_requise": confirmation_requise,
        },
    )
