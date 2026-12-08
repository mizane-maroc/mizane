"""Vues des calculateurs (Lot 2) : ecrans HTML et API JSON.

Avertissement permanent sur chaque ecran (settings MIZANE_AVERTISSEMENT,
defini au Lot 1) : information juridique generale, ne remplace pas la
consultation d'un avocat.

Enregistrement : un calcul n'est enregistre dans dossiers.Calcul que
si l'utilisateur est connecte ET le demande (case ou champ
'enregistrer'). Sans compte, rien n'est envoye ni stocke.
"""
import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from calculateurs.forms import DelaiForm, IndemniteForm
from calculateurs.services import (
    DELAIS,
    calculer_delai,
    calculer_indemnite,
)
from communs.constantes import LANGUES_CHAMP_DATE
from comptes.jeton_api import jeton_api_requis
from dossiers.models import Calcul

AVERTISSEMENT = settings.MIZANE_AVERTISSEMENT["fr"]


def _veut_enregistrer(request, donnees=None):
    """Vrai si l'utilisateur connecte demande l'enregistrement."""
    if not request.user.is_authenticated:
        return False
    if donnees is not None:
        return bool(donnees.get("enregistrer"))
    return bool(request.POST.get("enregistrer"))


def _enregistrer_calcul(request, type_calcul, entrees, resultat, enregistrer):
    """Enregistre le calcul dans dossiers.Calcul, sans modifier
    dossiers/models.py. Ne fait rien sans compte ou sans demande
    explicite (parametre enregistrer)."""
    if not enregistrer or not request.user.is_authenticated:
        return None
    return Calcul.objects.create(
        utilisateur=request.user,
        type_calcul=type_calcul,
        entrees=entrees,
        resultat=resultat,
    )


def _entrees_delai_json(resultat):
    return {
        "date_depart": resultat["date_depart"],
        "delai": resultat["delai_id"],
    }


def index(request):
    """Page d'accueil des calculateurs : liste fermee des 4 delais,
    liens vers les deux calculateurs, avertissement permanent."""
    return render(
        request,
        "calculateurs/index.html",
        {"delais": DELAIS, "avertissement": AVERTISSEMENT},
    )


def delais(request):
    """Calculateur de delais (HTML). Date de depart vide : aucun
    resultat, aucun plantage (critere 4.4-9)."""
    resultat = None
    message = None
    enregistre = False
    formulaire = DelaiForm(request.POST or None)
    # Lot 1 (2026-12-07) : la date s'affiche dans la langue du
    # site, pas dans celle du navigateur (mm/dd/yyyy).
    langue = request.GET.get("langue") or request.session.get("langue") or "fr"
    formulaire.fields["date_depart"].widget.attrs["lang"] = (
        LANGUES_CHAMP_DATE.get(langue, "fr-FR")
    )
    if request.method == "POST" and formulaire.is_valid():
        date_depart = formulaire.cleaned_data["date_depart"]
        delai_id = formulaire.cleaned_data["delai"]
        if date_depart is None:
            message = "Indique une date de depart pour calculer."
        else:
            resultat = calculer_delai(date_depart, delai_id)
            if _veut_enregistrer(request):
                _enregistrer_calcul(
                    request,
                    Calcul.TYPE_DELAI,
                    _entrees_delai_json(resultat),
                    resultat,
                    enregistrer=True,
                )
                enregistre = True
    return render(
        request,
        "calculateurs/delais.html",
        {
            "formulaire": formulaire,
            "resultat": resultat,
            "message": message,
            "enregistre": enregistre,
            "avertissement": AVERTISSEMENT,
        },
    )


def indemnite(request):
    """Simulateur d'indemnite de licenciement (HTML)."""
    resultat = None
    enregistre = False
    formulaire = IndemniteForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        donnees = formulaire.cleaned_data
        resultat = calculer_indemnite(
            salaire_mensuel=donnees["salaire_mensuel"],
            anciennete_annees=donnees["anciennete_annees"],
            anciennete_mois=donnees["anciennete_mois"],
            contrat=donnees["contrat"],
            faute_grave=donnees["faute_grave"] == "oui",
            delegue=donnees["delegue"] == "oui",
            abusif=donnees["abusif"] == "oui",
            categorie=donnees["categorie"] or None,
        )
        if _veut_enregistrer(request):
            _enregistrer_calcul(
                request,
                Calcul.TYPE_INDEMNITE,
                {
                    key: resultat[key]
                    for key in (
                        "salaire_mensuel",
                        "anciennete_annees",
                        "anciennete_mois",
                        "contrat",
                        "faute_grave",
                        "delegue",
                        "abusif",
                        "categorie",
                    )
                },
                resultat,
                enregistrer=True,
            )
            enregistre = True
    return render(
        request,
        "calculateurs/indemnite.html",
        {
            "formulaire": formulaire,
            "resultat": resultat,
            "enregistre": enregistre,
            "avertissement": AVERTISSEMENT,
        },
    )


@require_GET
def api_delais_liste(request):
    """GET : liste fermee des 4 delais et avertissement."""
    return JsonResponse(
        {"delais": DELAIS, "avertissement": AVERTISSEMENT}
    )


@csrf_exempt
@jeton_api_requis
@require_POST
def api_delais(request):
    """POST JSON : {"date_depart": "2026-11-17",
    "delai": "mise_en_demeure", "enregistrer": false}.

    Date de depart absente ou vide : 200, resultat nul, aucun
    plantage (critere 4.4-9). Delai inconnu ou date invalide : 400.
    """
    try:
        donnees = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"erreur": "Corps JSON invalide."}, status=400)
    date_depart = donnees.get("date_depart") or None
    delai_id = donnees.get("delai")
    if date_depart is None:
        return JsonResponse(
            {
                "resultat": None,
                "message": "Indique une date de depart pour calculer.",
                "avertissement": AVERTISSEMENT,
            }
        )
    formulaire = DelaiForm(
        {"date_depart": date_depart, "delai": delai_id}
    )
    if not formulaire.is_valid():
        return JsonResponse(
            {"erreur": formulaire.errors.get_json_data()}, status=400
        )
    resultat = calculer_delai(
        formulaire.cleaned_data["date_depart"],
        formulaire.cleaned_data["delai"],
    )
    if donnees.get("enregistrer"):
        _enregistrer_calcul(
            request,
            Calcul.TYPE_DELAI,
            _entrees_delai_json(resultat),
            resultat,
            enregistrer=True,
        )
    return JsonResponse(
        {"resultat": resultat, "avertissement": AVERTISSEMENT}
    )


@csrf_exempt
@jeton_api_requis
@require_POST
def api_indemnite(request):
    """POST JSON : salaire_mensuel, anciennete_annees,
    anciennete_mois, contrat ('cdi' ou 'autre'), faute_grave,
    delegue, abusif (booleens ou 'oui'/'non'), categorie
    ('cadre', 'employe' ou null), enregistrer (booleen).

    Contrat autre que CDI : 200, applicable faux, message
    'Ce bareme vaut pour le CDI...' (critere 4.5-11).
    Entrees invalides : 400.
    """
    try:
        donnees = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"erreur": "Corps JSON invalide."}, status=400)
    for champ in ("faute_grave", "delegue", "abusif"):
        valeur = donnees.get(champ)
        if isinstance(valeur, bool):
            donnees[champ] = "oui" if valeur else "non"
    formulaire = IndemniteForm(donnees)
    if not formulaire.is_valid():
        return JsonResponse(
            {"erreur": formulaire.errors.get_json_data()}, status=400
        )
    nettoyees = formulaire.cleaned_data
    resultat = calculer_indemnite(
        salaire_mensuel=nettoyees["salaire_mensuel"],
        anciennete_annees=nettoyees["anciennete_annees"],
        anciennete_mois=nettoyees["anciennete_mois"],
        contrat=nettoyees["contrat"],
        faute_grave=nettoyees["faute_grave"] == "oui",
        delegue=nettoyees["delegue"] == "oui",
        abusif=nettoyees["abusif"] == "oui",
        categorie=nettoyees["categorie"] or None,
    )
    if donnees.get("enregistrer"):
        _enregistrer_calcul(
            request,
            Calcul.TYPE_INDEMNITE,
            {
                key: resultat[key]
                for key in (
                    "salaire_mensuel",
                    "anciennete_annees",
                    "anciennete_mois",
                    "contrat",
                    "faute_grave",
                    "delegue",
                    "abusif",
                    "categorie",
                )
            },
            resultat,
            enregistrer=True,
        )
    return JsonResponse(
        {"resultat": resultat, "avertissement": AVERTISSEMENT}
    )
