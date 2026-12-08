"""Page redacteur d'actes : modeles Mizane actifs et, pour l'avocat
connecte, ses modeles personnels."""
import re
import tempfile
from pathlib import Path

from django.shortcuts import render

from corpus.models import ModeleActe, ModelePersonnelAvocat
from corpus.views_modeles_personnels import avocat_connecte
from dossiers.services_lecture_document_f0 import extraire_texte_document_f0

# Correspondance entre les variables des modeles (anciens modeles
# 1-4 : nom_expediteur, objet_du_litige... ; modeles bilingues 5-8 :
# nom, objet...) et les champs du formulaire du redacteur. Sans
# cette table, le texte genere gardait les placeholders bruts.
ALIAS_VARIABLES = {
    "nom_expediteur": "nom",
    "nom_requerant": "nom",
    "nom_partie": "nom",
    "nom_avocat": "nom",
    "signature": "nom",
    "adresse_expediteur": "adresse",
    "adresse_requerant": "adresse",
    "nom_destinataire": "destinataire_nom",
    "nom_partie_adverse": "destinataire_nom",
    "adresse_destinataire": "destinataire_adresse",
    "adresse_partie_adverse": "destinataire_adresse",
    "objet_du_litige": "objet",
    "objet_de_la_requete": "objet",
    "demande_precise": "demande",
    "demandes": "demande",
    "liste_des_pieces": "pieces",
}

CHAMPS_FORMULAIRE = (
    "modele",
    "langue_modele",
    "nom",
    "adresse",
    "ville",
    "date",
    "objet",
    "destinataire_nom",
    "destinataire_adresse",
    "demande",
    "delai",
    "tribunal",
    "numero_dossier",
    "qualite_partie",
    "arguments",
    "moyens",
    "acte_adverse",
    "faits",
    "pieces",
)


def _remplir_variables(texte, valeurs):
    """Remplit les variables {nom} du modele avec les champs du
    formulaire. Une valeur vide laisse le placeholder en place
    (signale ensuite comme variable non remplie). Une valeur qui
    se termine par le meme signe de ponctuation que celui qui
    suit le placeholder dans le modele perd ce signe en trop :
    "facture impayee." suivi de "." ne donne plus "impayee..".
    """

    def remplacement(morceau):
        variable = morceau.group(1)
        cle = ALIAS_VARIABLES.get(variable, variable)
        valeur = (valeurs.get(cle) or "").strip()
        if not valeur:
            return morceau.group(0)
        suivant = texte[morceau.end() : morceau.end() + 1]
        if suivant in (".", ",") and valeur.endswith(suivant):
            valeur = valeur[: -len(suivant)].rstrip()
        return valeur

    rempli = re.sub(r"\{(\w+)\}", remplacement, texte)
    # Filet de securite : aucun point double ne survit dans
    # l'acte genere, meme si la valeur contenait deja "..".
    rempli = re.sub(r"\.{2,}", ".", rempli)
    return rempli


def _variables_non_remplies(texte):
    return sorted(set(re.findall(r"\{(\w+)\}", texte or "")))


def _contient_latin(texte):
    return re.search(r"[A-Za-z]{3,}", texte or "") is not None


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
    valeurs = {cle: request.POST.get(cle, "") for cle in CHAMPS_FORMULAIRE}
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
                manquantes = _variables_non_remplies(apercu)
                if manquantes:
                    message = (
                        "Texte préparé, mais des variables restent vides : "
                        + ", ".join(manquantes)
                        + ". Complète les champs correspondants avant "
                        "d'utiliser l'acte."
                    )
                if request.POST.get("langue_modele") == "ar" and any(
                    _contient_latin(valeurs.get(cle, ""))
                    for cle in ("faits", "objet", "demande", "pieces")
                ):
                    notice = (
                        "Texte libre saisi en français : il n'est pas "
                        "traduit automatiquement dans le modèle arabe. "
                        "Vérifie-le avant d'utiliser l'acte."
                    )
                    message = f"{message} {notice}".strip() if message else notice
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
