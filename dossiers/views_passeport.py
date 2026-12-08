"""API Passeport juridique familial et MRE (Lot 6, section 4.14.8).

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. Aucune conversion int() nue :
toute entree invalide donne 400, jamais 500.
"""
import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from comptes.jeton_api import jeton_api_requis
from comptes.models import Avocat
from dossiers.services_passeport import (
    enregistrer_brouillon_passeport,
    marquer_passeport_pret,
    preparer_dossier_pour_avocat,
    transmettre_passeport_a_avocat,
)
from dossiers.services_succession import calculer_succession_moudawana


def _corps_json(request):
    """Corps JSON de la requete, ou (None, reponse 400)."""
    try:
        return json.loads(request.body or b"{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse(
            {"erreur": "Corps JSON invalide."}, status=400
        )


def _entier(valeur, nom, obligatoire=True, defaut=None):
    """Convertit en entier strict, ou (None, reponse 400)."""
    if valeur is None:
        if obligatoire:
            return None, JsonResponse(
                {"erreur": "Le champ " + nom + " est obligatoire."},
                status=400,
            )
        return defaut, None
    if isinstance(valeur, bool):
        return None, JsonResponse(
            {"erreur": "Le champ " + nom + " doit etre un nombre entier."},
            status=400,
        )
    try:
        return int(valeur), None
    except (TypeError, ValueError):
        return None, JsonResponse(
            {"erreur": "Le champ " + nom + " doit etre un nombre entier."},
            status=400,
        )


def _reponse_service(resultat):
    """Traduit le statut d'un service en reponse HTTP."""
    statut = resultat.get("statut")
    if statut in (
        "brouillon",
        "pret",
        "transmis",
        "HYPOTHESE_CALCULEE",
        "NECESSITE_AVOCAT",
    ):
        return JsonResponse(resultat)
    if statut == "REFUSE":
        return JsonResponse(resultat, status=403)
    return JsonResponse(resultat, status=400)


def _profil_citoyen(request):
    """Profil Citoyen de l'utilisateur, ou None."""
    return getattr(request.user, "profil_citoyen", None)


def _citoyen_ou_403(request):
    """Profil Citoyen de l'utilisateur, ou (None, reponse 403)."""
    citoyen = _profil_citoyen(request)
    if citoyen is None:
        return None, JsonResponse(
            {"erreur": "Reserve aux citoyens."}, status=403
        )
    return citoyen, None


@csrf_exempt
@jeton_api_requis
@require_POST
def api_passeport_brouillon(request):
    """POST JSON : personne de confiance, inventaire, situation
    familiale, membres de la famille. Reserve au citoyen
    proprietaire. Cree ou met a jour le brouillon."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    citoyen, erreur = _citoyen_ou_403(request)
    if erreur is not None:
        return erreur
    inventaire = donnees.get("inventaire_patrimoine")
    if inventaire is not None and not isinstance(inventaire, list):
        return JsonResponse(
            {
                "erreur": "Le champ inventaire_patrimoine doit etre "
                "une liste."
            },
            status=400,
        )
    situation = donnees.get("situation_familiale")
    if situation is not None and not isinstance(situation, dict):
        return JsonResponse(
            {
                "erreur": "Le champ situation_familiale doit etre "
                "un objet."
            },
            status=400,
        )
    membres = donnees.get("membres_famille")
    if membres is not None and not isinstance(membres, list):
        return JsonResponse(
            {
                "erreur": "Le champ membres_famille doit etre une liste."
            },
            status=400,
        )
    resultat = enregistrer_brouillon_passeport(
        citoyen,
        personne_confiance_nom=donnees.get("personne_confiance_nom", ""),
        personne_confiance_contact=donnees.get(
            "personne_confiance_contact", ""
        ),
        inventaire_patrimoine=inventaire,
        situation_familiale=situation,
        membres_famille=membres,
    )
    return _reponse_service(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_passeport_pret(request):
    """POST : passe le passeport au statut PRET (informations
    minimales exigees). Reserve au citoyen proprietaire."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    citoyen, erreur = _citoyen_ou_403(request)
    if erreur is not None:
        return erreur
    return _reponse_service(marquer_passeport_pret(citoyen))


@csrf_exempt
@jeton_api_requis
@require_POST
def api_passeport_transmettre(request):
    """POST JSON : {"avocat_id": 2, "consentement_explicite":
    true}. Reserve au citoyen proprietaire. Consentement
    explicite obligatoire. Avocat palier 2 ou 3 seulement,
    sauf en acces ouvert (mode test) ou tous les paliers
    peuvent recevoir."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    citoyen, erreur = _citoyen_ou_403(request)
    if erreur is not None:
        return erreur
    if donnees.get("consentement_explicite") is not True:
        return JsonResponse(
            {
                "erreur": "Le consentement explicite du citoyen "
                "est obligatoire avant transmission."
            },
            status=400,
        )
    avocat_id, erreur = _entier(donnees.get("avocat_id"), "avocat_id")
    if erreur is not None:
        return erreur
    avocat = Avocat.objects.filter(pk=avocat_id).first()
    if avocat is None:
        return JsonResponse(
            {"erreur": "Avocat introuvable."}, status=404
        )
    resultat = transmettre_passeport_a_avocat(
        citoyen, avocat, consentement_explicite=True
    )
    return _reponse_service(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_passeport_preparer_dossier(request):
    """POST JSON : {"situation_familiale": {...}}. Prepare le
    dossier pour l'avocat : la situation du cas complexe ou
    incomplet est enregistree dans le passeport (critere
    4.14.8)."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    citoyen, erreur = _citoyen_ou_403(request)
    if erreur is not None:
        return erreur
    situation = donnees.get("situation_familiale")
    if not isinstance(situation, dict):
        return JsonResponse(
            {
                "erreur": "Le champ situation_familiale est "
                "obligatoire."
            },
            status=400,
        )
    resultat = preparer_dossier_pour_avocat(citoyen, situation)
    return _reponse_service(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_passeport_calcul_succession(request):
    """POST JSON : {"epouse_survivante": true, "pere_vivant":
    false, "mere_vivante": true, "nb_fils": 1, "nb_filles": 1,
    "cas_complexe_ou_incomplet": false}.

    Repartition theorique avec l'etiquette d'hypothese
    obligatoire, ou renvoi vers un avocat."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    nb_fils, erreur = _entier(
        donnees.get("nb_fils"), "nb_fils", obligatoire=False, defaut=0
    )
    if erreur is not None:
        return erreur
    nb_filles, erreur = _entier(
        donnees.get("nb_filles"),
        "nb_filles",
        obligatoire=False,
        defaut=0,
    )
    if erreur is not None:
        return erreur
    resultat = calculer_succession_moudawana(
        epouse_survivante=donnees.get("epouse_survivante") is True,
        pere_vivant=donnees.get("pere_vivant") is True,
        mere_vivante=donnees.get("mere_vivante") is True,
        nb_fils=nb_fils,
        nb_filles=nb_filles,
        cas_complexe_ou_incomplet=donnees.get(
            "cas_complexe_ou_incomplet"
        )
        is True,
    )
    if resultat.get("statut") == "ERREUR":
        return JsonResponse(resultat, status=400)
    return JsonResponse(resultat)
