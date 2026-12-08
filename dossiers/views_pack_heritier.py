"""Pack heritiers et export du Passeport en 4 langues."""
from pathlib import Path
import tempfile

from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from communs.constantes import DOSSIER_ACCEPTE
from comptes.models import Avocat, Citoyen
from dossiers.models import DossierF8, Passeport
from dossiers.services_f8 import (
    accepter_dossier_f8,
    presenter_dossier_pour_avocat,
    refuser_dossier_f8,
)
from dossiers.services_lecture_document_f0 import extraire_texte_document_f0

LIBELLES = {
    "fr": {"titre": "Passeport juridique", "confiance": "Personne de confiance", "membres": "Membres de la famille", "inventaire": "Inventaire du patrimoine", "dossier": "Dossier préparé"},
    "ar": {"titre": "جواز قانوني", "confiance": "شخص موثوق", "membres": "أفراد العائلة", "inventaire": "جرد الممتلكات", "dossier": "ملف معد"},
    "dar": {"titre": "Passeport juridique", "confiance": "Chakhs ti9a", "membres": "Afrad l3a2ila", "inventaire": "Jard lmoumtalakat", "dossier": "Dossier mwajed"},
    "en": {"titre": "Legal passport", "confiance": "Trusted person", "membres": "Family members", "inventaire": "Asset inventory", "dossier": "Prepared file"},
}


def _citoyen(request):
    if not request.user.is_authenticated:
        return None
    return Citoyen.objects.filter(utilisateur=request.user).first()


def page_pack_heritier(request):
    citoyen = _citoyen(request)
    passeport = None
    message = ""
    confirmation_requise = False
    valeurs = {
        "personne_confiance_nom": "",
        "personne_confiance_contact": "",
        "dossier_prepare": "",
    }
    if citoyen is not None:
        passeport = Passeport.objects.filter(citoyen=citoyen).first()
        if passeport is not None:
            valeurs = {
                "personne_confiance_nom": passeport.personne_confiance_nom,
                "personne_confiance_contact": passeport.personne_confiance_contact,
                "dossier_prepare": passeport.dossier_prepare,
            }
    if request.method == "POST":
        valeurs = {
            "personne_confiance_nom": request.POST.get("personne_confiance_nom", "").strip(),
            "personne_confiance_contact": request.POST.get("personne_confiance_contact", "").strip(),
            "dossier_prepare": request.POST.get("dossier_prepare", "").strip(),
        }
        confirmation_requise = request.POST.get("extraction_en_cours") == "1"
        if citoyen is None:
            message = "Connecte-toi avec un compte citoyen."
        elif (request.POST.get("action") or "enregistrer") == "extraire":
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
                    ajout = f"Document joint : {fichier.name}\n{extraction['texte_extrait']}"
                    valeurs["dossier_prepare"] = (
                        f"{valeurs['dossier_prepare']}\n\n{ajout}".strip()
                    )
                    confirmation_requise = True
                    message = (
                        "Texte lu et ajouté au dossier. Vérifie ou corrige, "
                        "confirme, puis enregistre."
                    )
                else:
                    message = (
                        "Lecture impossible. Écris le dossier manuellement "
                        "ou joins une photo plus nette."
                    )
        elif confirmation_requise and request.POST.get("confirmer_texte") != "1":
            message = "Confirme le texte lu avant d'enregistrer."
        else:
            passeport, _ = Passeport.objects.get_or_create(citoyen=citoyen)
            passeport.personne_confiance_nom = valeurs["personne_confiance_nom"]
            passeport.personne_confiance_contact = valeurs["personne_confiance_contact"]
            passeport.dossier_prepare = valeurs["dossier_prepare"]
            passeport.save()
            confirmation_requise = False
            message = "Pack héritiers enregistré."
    return render(
        request,
        "dossiers/pack_heritier.html",
        {
            "passeport": passeport,
            "valeurs": valeurs,
            "message": message,
            "citoyen": citoyen,
            "confirmation_requise": confirmation_requise,
        },
    )


def export_passeport(request):
    citoyen = _citoyen(request)
    if citoyen is None:
        return HttpResponse("Connexion requise.", status=401)
    passeport = Passeport.objects.filter(citoyen=citoyen).first()
    if passeport is None:
        return HttpResponse("Aucun passeport.", status=404)
    langue = request.GET.get("langue", "fr")
    if langue not in LIBELLES:
        langue = "fr"
    lib = LIBELLES[langue]
    lignes = [
        lib["titre"],
        f"{lib['confiance']}: {passeport.personne_confiance_nom} {passeport.personne_confiance_contact}",
        f"{lib['membres']}: {', '.join(str(m) for m in passeport.membres_famille or [])}",
        f"{lib['inventaire']}: {', '.join(str(m) for m in passeport.inventaire_patrimoine or [])}",
        f"{lib['dossier']}: {passeport.dossier_prepare}",
    ]
    reponse = HttpResponse("\n".join(lignes), content_type="text/plain; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="passeport-{langue}.txt"'
    return reponse


def _message_action_f8(resultat):
    """Message lisible apres Prendre en charge ou Refuser."""
    statut = (resultat or {}).get("statut", "")
    if statut == "ACCEPTE":
        return (
            "Dossier pris en charge. Les coordonnees du citoyen "
            "sont debloquees."
        )
    if statut == "LIBERE":
        return "Dossier refuse et libere sans penalite."
    if statut == "EXPIRE":
        return (
            "Le delai de 72 heures est expire. Le dossier a ete "
            "libere sans penalite."
        )
    return (resultat or {}).get("message") or statut or "Action impossible."


def page_reception_mre(request):
    """Reception des dossiers MRE : boite de reception de l'avocat
    connecte uniquement. Chaque carte s'ouvre sur le lecteur de
    dossier (faits, textes applicables, delais, citoyen masque
    avant acceptation) avec les actions Prendre en charge et
    Refuser. L'adresse courriel du citoyen n'est jamais affichee
    dans la liste : identite masquee avant acceptation (cahier,
    section 4.7)."""
    avocat = None
    if request.user.is_authenticated:
        avocat = Avocat.objects.filter(utilisateur=request.user).first()
    dossiers = []
    message = ""
    if request.method == "POST" and avocat is not None:
        action = (request.POST.get("action") or "").strip()
        dossier = DossierF8.objects.filter(
            pk=request.POST.get("dossier_id"), avocat=avocat
        ).first()
        if dossier is None:
            message = "Dossier introuvable ou non destine a ton compte."
        elif action == "accepter":
            message = _message_action_f8(accepter_dossier_f8(dossier, avocat))
        elif action == "refuser":
            message = _message_action_f8(refuser_dossier_f8(dossier, avocat))
    if avocat is not None:
        dossiers = (
            DossierF8.objects.filter(avocat=avocat, citoyen__est_mre=True)
            .select_related("citoyen")
            .order_by("-cree_le")[:50]
        )
    return render(
        request,
        "dossiers/reception_mre.html",
        {"avocat": avocat, "dossiers": dossiers, "message": message},
    )


def page_reception_mre_detail(request, dossier_id):
    """Lecteur d'un dossier MRE recu : faits resumes, textes
    applicables, delais (compteur 72h), citoyen masque avant
    acceptation puis coordonnees debloquees apres acceptation.
    Actions : Prendre en charge, Refuser, Contacter le citoyen
    (courriel) une fois le dossier accepte."""
    avocat = None
    if request.user.is_authenticated:
        avocat = Avocat.objects.filter(utilisateur=request.user).first()
    if avocat is None:
        return render(
            request,
            "dossiers/reception_mre_detail.html",
            {
                "avocat": None,
                "dossier": None,
                "presentation": None,
                "message": "Reserve aux comptes avocats connectes.",
            },
        )
    dossier = get_object_or_404(DossierF8, pk=dossier_id, avocat=avocat)
    message = ""
    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        if action == "accepter":
            message = _message_action_f8(accepter_dossier_f8(dossier, avocat))
        elif action == "refuser":
            message = _message_action_f8(refuser_dossier_f8(dossier, avocat))
        dossier.refresh_from_db()
    presentation = presenter_dossier_pour_avocat(dossier, avocat)
    courriel_citoyen = None
    if dossier.statut == DOSSIER_ACCEPTE and dossier.avocat_id == avocat.pk:
        courriel_citoyen = dossier.citoyen.utilisateur.email
    return render(
        request,
        "dossiers/reception_mre_detail.html",
        {
            "avocat": avocat,
            "dossier": dossier,
            "presentation": presentation,
            "textes_applicables": dossier.textes_applicables or [],
            "courriel_citoyen": courriel_citoyen,
            "message": message,
        },
    )
