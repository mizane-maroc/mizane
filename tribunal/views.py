"""Vues du GPS tribunal.

Lecture publique, sans compte. Aucune adresse n'est jamais inventee :
quand la base ne contient pas le tribunal, l'ecran affiche la donnee
comme manquante. L'avertissement permanent est affiche sur chaque
ecran.
"""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from comptes.jeton_api import jeton_api_requis
from tribunal.models import Tribunal
from tribunal.regles import NATURES, tribunal_competent


def _contexte_avertissement():
    return {
        "avertissement": settings.MIZANE_AVERTISSEMENT["fr"],
    }


@require_GET
def accueil(request):
    """Page du GPS tribunal : formulaire (nature, montant, ville)."""
    contexte = _contexte_avertissement()
    contexte.update(
        {
            "natures": NATURES,
            "tribunaux": Tribunal.objects.all(),
        }
    )
    return render(request, "tribunal/accueil.html", contexte)


@require_GET
def resultat(request):
    """Resultat du GPS : tribunal competent et son adresse.

    Parametres GET : nature (obligatoire), montant (optionnel, en DH),
    ville (optionnelle). Le tribunal affiche en base est cherche par
    type et par ville ; s'il est absent, ou si son adresse est vide,
    l'ecran affiche "adresse non verifiee, donnee manquante
    signalee".
    """
    nature = request.GET.get("nature", "")
    montant_brut = request.GET.get("montant", "").strip()
    ville = request.GET.get("ville", "").strip()
    montant_dh = None
    erreur_montant = None
    if montant_brut:
        try:
            montant_dh = int(montant_brut)
            if montant_dh < 0:
                erreur_montant = "Le montant ne peut pas etre negatif."
                montant_dh = None
        except ValueError:
            erreur_montant = "Le montant doit etre un nombre entier en DH."

    donnees = tribunal_competent(nature, montant_dh, ville or None)
    contexte = _contexte_avertissement()
    contexte.update(
        {
            "natures": NATURES,
            "nature": nature,
            "montant": montant_brut,
            "ville": ville,
            "montant_dh": montant_dh,
            "erreur_montant": erreur_montant,
            "donnees": donnees,
        }
    )
    return render(request, "tribunal/resultat.html", contexte)


@require_GET
def liste_tribunaux(request):
    """Liste des tribunaux enregistres, avec leur etat de verification.

    La base demarre vide : tant qu'aucune donnee verifiee n'a ete
    fournie, cette page l'affiche clairement.
    """
    contexte = _contexte_avertissement()
    contexte.update(
        {
            "tribunaux": Tribunal.objects.all(),
            "nombre_total": Tribunal.objects.count(),
            "nombre_verifies": Tribunal.objects.filter(
                verifie=True
            ).count(),
        }
    )
    return render(request, "tribunal/liste.html", contexte)


@jeton_api_requis
@require_GET
def api_competence(request):
    """API JSON du GPS : meme regle que l'ecran, sans adresse inventee.
    Jeton API obligatoire (Authorization: Token <cle>), decision
    Lot 1 n. 9 (18 novembre 2026)."""
    nature = request.GET.get("nature", "")
    montant_brut = request.GET.get("montant", "").strip()
    ville = request.GET.get("ville", "").strip()
    montant_dh = None
    if montant_brut:
        try:
            montant_dh = int(montant_brut)
            if montant_dh < 0:
                montant_dh = None
        except ValueError:
            montant_dh = None
    donnees = tribunal_competent(nature, montant_dh, ville or None)
    tribunal = donnees["tribunal"]
    return JsonResponse(
        {
            "nature": donnees["nature"],
            "type_tribunal": donnees["type_tribunal"],
            "type_tribunal_libelle": donnees["type_tribunal_libelle"],
            "regle": donnees["regle"],
            "reference": donnees["reference"],
            "notes": donnees["notes"],
            "rappels": donnees["rappels"],
            "ville": donnees["ville"],
            "erreur": donnees["erreur"],
            "tribunal": (
                {
                    "id": tribunal.id,
                    "type_tribunal": tribunal.type_tribunal,
                    "ville": tribunal.ville,
                    "adresse": tribunal.adresse,
                    "adresse_affichee": tribunal.adresse_affichee,
                    "telephone": tribunal.telephone,
                    "source_verification": tribunal.source_verification,
                    "verifie": tribunal.verifie,
                }
                if tribunal
                else None
            ),
            "avertissement": settings.MIZANE_AVERTISSEMENT["fr"],
        }
    )
