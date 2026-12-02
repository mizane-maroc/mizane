"""Bibliotheque personnelle de modeles pour chaque avocat.

Chaque avocat enregistre ses propres modeles d'actes et documents de
travail dans son compte. Un avocat ne voit jamais les modeles d'un
autre : toutes les requetes sont filtrees par l'avocat connecte.
"""
import re

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from corpus.models import ModelePersonnelAvocat


def avocat_connecte(request):
    """Retourne le profil avocat de l'utilisateur connecte, ou None."""
    if not request.user.is_authenticated:
        return None
    return getattr(request.user, "profil_avocat", None)


def _donnees_formulaire(request):
    return {
        "titre": request.POST.get("titre", "").strip(),
        "type_acte": request.POST.get("type_acte", "autre"),
        "texte": request.POST.get("texte", "").strip(),
    }


def _variables_modele(texte):
    return sorted(set(re.findall(r"\{(\w+)\}", texte or "")))


def _controle_migration(avocat, modele):
    controles = [
        {
            "libelle": "Titre present",
            "ok": bool((modele.titre or "").strip()),
        },
        {
            "libelle": "Texte present",
            "ok": bool((modele.texte or "").strip()),
        },
        {
            "libelle": "Type d'acte choisi",
            "ok": bool(modele.type_acte),
        },
        {
            "libelle": "En-tete du cabinet depose",
            "ok": bool(avocat.en_tete_cabinet),
        },
        {
            "libelle": "Variables detectees",
            "ok": True,
            "detail": ", ".join(_variables_modele(modele.texte)) or "Aucune variable",
        },
    ]
    return controles


@login_required
def page_mes_modeles(request):
    avocat = avocat_connecte(request)
    if avocat is None:
        return HttpResponseForbidden(
            "Cette page est reservee aux comptes avocat."
        )
    message = ""
    if request.method == "POST":
        donnees = _donnees_formulaire(request)
        if donnees["titre"] and donnees["texte"]:
            ModelePersonnelAvocat.objects.create(avocat=avocat, **donnees)
            message = "Modele enregistre dans ta bibliotheque personnelle."
        else:
            message = "Le titre et le texte du modele sont obligatoires."
    modeles = ModelePersonnelAvocat.objects.filter(avocat=avocat)
    return render(
        request,
        "corpus/mes_modeles.html",
        {
            "modeles": modeles,
            "types_acte": ModelePersonnelAvocat._meta.get_field(
                "type_acte"
            ).choices,
            "message": message,
        },
    )


@login_required
def page_modifier_modele_personnel(request, modele_id):
    avocat = avocat_connecte(request)
    if avocat is None:
        return HttpResponseForbidden(
            "Cette page est reservee aux comptes avocat."
        )
    modele = get_object_or_404(
        ModelePersonnelAvocat, id=modele_id, avocat=avocat
    )
    message = ""
    if request.method == "POST":
        donnees = _donnees_formulaire(request)
        if donnees["titre"] and donnees["texte"]:
            modele.titre = donnees["titre"]
            modele.type_acte = donnees["type_acte"]
            modele.texte = donnees["texte"]
            modele.save()
            return redirect("corpus:page_mes_modeles")
        message = "Le titre et le texte du modele sont obligatoires."
    return render(
        request,
        "corpus/modifier_modele_personnel.html",
        {
            "modele": modele,
            "types_acte": ModelePersonnelAvocat._meta.get_field(
                "type_acte"
            ).choices,
            "message": message,
        },
    )


@login_required
def page_migration_modeles(request):
    avocat = avocat_connecte(request)
    if avocat is None:
        return HttpResponseForbidden(
            "Cette page est reservee aux comptes avocat."
        )
    message = ""
    if request.method == "POST":
        action = request.POST.get("action", "importer")
        if action == "activer":
            modele = get_object_or_404(
                ModelePersonnelAvocat,
                id=request.POST.get("modele_id"),
                avocat=avocat,
            )
            controles = _controle_migration(avocat, modele)
            if all(item["ok"] for item in controles[:4]):
                modele.statut_activation = ModelePersonnelAvocat.ACTIVATION_ACTIF
                modele.date_controle_activation = timezone.now()
                modele.note_controle = "Controle avocat confirme avant activation."
                modele.save()
                message = "Modele controle et actif dans le redacteur."
            else:
                message = "Controle incomplet : verifie le titre, le texte, le type et l'en-tete."
        else:
            fichier_texte = request.FILES.get("fichier_modele")
            texte_importe = ""
            if fichier_texte is not None:
                nom = (fichier_texte.name or "").lower()
                if nom.endswith((".txt", ".md")) and fichier_texte.size <= 1024 * 1024:
                    texte_importe = fichier_texte.read().decode(
                        "utf-8", errors="ignore"
                    ).strip()
                else:
                    message = "Import accepte : fichier texte .txt ou .md de 1 Mo maximum."
            donnees = _donnees_formulaire(request)
            if texte_importe:
                donnees["texte"] = texte_importe
            en_tete = request.FILES.get("en_tete_cabinet")
            if en_tete is not None:
                nom_entete = (en_tete.name or "").lower()
                if nom_entete.endswith((".pdf", ".png", ".jpg", ".jpeg")) and en_tete.size <= 5 * 1024 * 1024:
                    avocat.en_tete_cabinet = en_tete
                    avocat.save(update_fields=["en_tete_cabinet", "modifie_le"])
                else:
                    message = "En-tete refuse : formats acceptes PDF, PNG, JPG, 5 Mo maximum."
            if not message and donnees["titre"] and donnees["texte"]:
                source = (
                    ModelePersonnelAvocat.SOURCE_ASSISTANCE
                    if request.POST.get("assistance") == "oui"
                    else ModelePersonnelAvocat.SOURCE_IMPORT_TEXTE
                )
                ModelePersonnelAvocat.objects.create(
                    avocat=avocat,
                    statut_activation=ModelePersonnelAvocat.ACTIVATION_A_CONTROLER,
                    source_migration=source,
                    note_controle="Import en attente de controle avocat.",
                    **donnees,
                )
                message = "Modele importe. Controle-le avant activation dans le redacteur."
            elif not message:
                message = "Le titre et le texte du modele sont obligatoires."
    modeles = ModelePersonnelAvocat.objects.filter(avocat=avocat)
    modeles_controles = [
        {
            "modele": modele,
            "controles": _controle_migration(avocat, modele),
            "variables": _variables_modele(modele.texte),
        }
        for modele in modeles
    ]
    return render(
        request,
        "corpus/migration_modeles.html",
        {
            "modeles_controles": modeles_controles,
            "types_acte": ModelePersonnelAvocat._meta.get_field(
                "type_acte"
            ).choices,
            "message": message,
            "en_tete_present": bool(avocat.en_tete_cabinet),
        },
    )


@login_required
def page_supprimer_modele_personnel(request, modele_id):
    avocat = avocat_connecte(request)
    if avocat is None:
        return HttpResponseForbidden(
            "Cette page est reservee aux comptes avocat."
        )
    modele = get_object_or_404(
        ModelePersonnelAvocat, id=modele_id, avocat=avocat
    )
    if request.method == "POST":
        modele.delete()
    return redirect("corpus:page_mes_modeles")
