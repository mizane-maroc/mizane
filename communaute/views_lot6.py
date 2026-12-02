"""API Lot 6 : SOS, Boite a Idees, Traducteur, Bourse (section 4.14).

Authentification par jeton API (comptes.jeton_api), comme les
autres API JSON de la plateforme. Aucune conversion int() nue :
toute entree invalide donne 400, jamais 500.
"""
import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from communaute.donnees_sos import (
    AVERTISSEMENT_SOS,
    BANDEAU_NUMEROS_URGENCE,
    FICHES_SOS,
)
from communaute.models import Idee, NoteBourse
from communaute.services_bourse import (
    lister_notes_bourse_espace_prive,
    moderer_note_bourse,
    publier_note_bourse,
)
from communaute.services_idees import (
    fusionner_idees,
    moderer_et_publier_idee,
    refuser_idee,
    soumettre_idee,
    voter_pour_idee,
)
from communaute.services_traducteur import (
    analyser_clauses_avant_signature,
)
from comptes.jeton_api import jeton_api_requis
from corpus.models import ArticleBO, Domaine

STATUTS_SUCCES = (
    "RECUE",
    "PUBLIEE",
    "REFUSEE",
    "VOTE_ENREGISTRE",
    "FUSIONNEE",
    "MODERE",
    "OK",
)


def _corps_json(request):
    """Corps JSON de la requete, ou (None, reponse 400)."""
    try:
        return json.loads(request.body or b"{}"), None
    except json.JSONDecodeError:
        return None, JsonResponse(
            {"erreur": "Corps JSON invalide."}, status=400
        )


def _donnees_requete(request):
    """Donnees de la requete : formulaire multipart (avec fichier)
    ou corps JSON. Renvoie (donnees, fichiers, erreur)."""
    if request.content_type.startswith("multipart/"):
        return dict(request.POST), request.FILES, None
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return None, None, erreur
    return donnees, {}, None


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
    if statut in STATUTS_SUCCES or statut == "DEJA_VOTE":
        return JsonResponse(resultat)
    if statut == "REFUSE":
        return JsonResponse(resultat, status=403)
    return JsonResponse(resultat, status=400)


def _profil_avocat(request):
    """Profil Avocat de l'utilisateur, ou None."""
    return getattr(request.user, "profil_avocat", None)


def _mur_de(request):
    """Mur de l'utilisateur selon son role."""
    if request.user.role == "avocat":
        return Idee.MUR_AVOCATS
    return Idee.MUR_CITOYENS


# --- SOS URGENCE TERRAIN ---
@jeton_api_requis
@require_GET
def api_sos_urgence(request):
    """GET : bandeau des numeros d'urgence, 5 fiches verifiees au
    BO (corrections C1-C9) et avertissement standard. Aucun numero
    d'article n'est expose."""
    return JsonResponse(
        {
            "bandeau_urgence": BANDEAU_NUMEROS_URGENCE,
            "fiches": FICHES_SOS,
            "avertissement": AVERTISSEMENT_SOS,
        }
    )


# --- BOITE A IDEES ---
@csrf_exempt
@jeton_api_requis
@require_POST
def api_soumettre_idee(request):
    """POST JSON ou multipart : {"domaine_id": 1, "categorie":
    "outil_calcul", "description_texte": "..."} et, en option,
    "note_vocale_darija" (fichier) + "duree_audio_secondes".

    Privee par defaut, jamais publiee automatiquement."""
    donnees, fichiers, erreur = _donnees_requete(request)
    if erreur is not None:
        return erreur

    domaine_id, erreur = _entier(donnees.get("domaine_id"), "domaine_id")
    if erreur is not None:
        return erreur
    domaine = Domaine.objects.filter(pk=domaine_id).first()
    if domaine is None:
        return JsonResponse(
            {"erreur": "Domaine introuvable."}, status=404
        )

    duree, erreur = _entier(
        donnees.get("duree_audio_secondes"),
        "duree_audio_secondes",
        obligatoire=False,
        defaut=0,
    )
    if erreur is not None:
        return erreur

    resultat = soumettre_idee(
        utilisateur=request.user,
        categorie=donnees.get("categorie", ""),
        domaine=domaine,
        description_texte=donnees.get("description_texte", ""),
        fichier_audio=fichiers.get("note_vocale_darija"),
        duree_audio_secondes=duree,
    )
    return _reponse_service(resultat)


@jeton_api_requis
@require_GET
def api_mur_idees(request):
    """GET : idees publiees du mur de l'utilisateur, anonymisees
    (titre et texte seulement, jamais le nom de l'auteur)."""
    mur = _mur_de(request)
    idees = (
        Idee.objects.filter(mur=mur, statut=Idee.STATUT_PUBLIEE)
        .select_related("domaine")
        .order_by("-nombre_votes", "-cree_le")
    )
    donnees = [
        {
            "id": idee.pk,
            "titre": idee.titre_court,
            "categorie": idee.get_categorie_display(),
            "domaine": idee.domaine.nom if idee.domaine else "",
            "statut": idee.get_statut_display(),
            "votes": idee.nombre_votes,
        }
        for idee in idees
    ]
    return JsonResponse({"mur": mur, "idees": donnees})


@csrf_exempt
@jeton_api_requis
@require_POST
def api_voter_idee(request, idee_id):
    """POST : vote +1 sur une idee publiee de son mur. Un seul
    vote par compte et par idee."""
    idee = Idee.objects.filter(pk=idee_id).first()
    if idee is None:
        return JsonResponse({"erreur": "Idee introuvable."}, status=404)
    return _reponse_service(voter_pour_idee(idee, request.user))


@csrf_exempt
@jeton_api_requis
@require_POST
def api_admin_publier_idee(request, idee_id):
    """POST JSON : {"titre_court_public": "..."}. Reserve a
    l'admin. Publie l'idee anonymisee sur le mur et notifie
    l'auteur et les votants."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    idee = Idee.objects.filter(pk=idee_id).first()
    if idee is None:
        return JsonResponse({"erreur": "Idee introuvable."}, status=404)
    resultat = moderer_et_publier_idee(
        idee, request.user, donnees.get("titre_court_public", "")
    )
    return _reponse_service(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_admin_refuser_idee(request, idee_id):
    """POST JSON : {"motif": "..."}. Reserve a l'admin. Refuse
    une idee : elle reste privee, avec un motif."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    idee = Idee.objects.filter(pk=idee_id).first()
    if idee is None:
        return JsonResponse({"erreur": "Idee introuvable."}, status=404)
    resultat = refuser_idee(
        idee, request.user, donnees.get("motif", "")
    )
    return _reponse_service(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_admin_fusionner_idees(request):
    """POST JSON : {"idee_principale_id": 1, "idee_doublon_id": 2}.
    Reserve a l'admin. Fusionne un doublon sans double comptage."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    principale_id, erreur = _entier(
        donnees.get("idee_principale_id"), "idee_principale_id"
    )
    if erreur is not None:
        return erreur
    doublon_id, erreur = _entier(
        donnees.get("idee_doublon_id"), "idee_doublon_id"
    )
    if erreur is not None:
        return erreur
    principale = Idee.objects.filter(pk=principale_id).first()
    doublon = Idee.objects.filter(pk=doublon_id).first()
    if principale is None or doublon is None:
        return JsonResponse({"erreur": "Idee introuvable."}, status=404)
    resultat = fusionner_idees(principale, doublon, request.user)
    return _reponse_service(resultat)


# --- TRADUCTEUR D'ACTES AVANT SIGNATURE ---
@csrf_exempt
@jeton_api_requis
@require_POST
def api_traducteur_clauses(request):
    """POST JSON : {"texte": "..."}. Feu ORANGE ou ROUGE
    uniquement, jamais VERT, avec la mention obligatoire."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    texte = donnees.get("texte", "")
    if not isinstance(texte, str) or not texte.strip():
        return JsonResponse(
            {"erreur": "Le champ texte est obligatoire."}, status=400
        )
    return JsonResponse(analyser_clauses_avant_signature(texte))


# --- BOURSE AUX JURISPRUDENCES (AVOCATS VERIFIES UNIQUEMENT) ---
@csrf_exempt
@jeton_api_requis
def api_bourse_avocats(request):
    """GET : notes de la Bourse (espace prive, disclaimer sur
    chaque note). POST JSON : publie une note."""
    if request.method == "GET":
        domaine_id = request.GET.get("domaine_id")
        if domaine_id is not None:
            domaine_id, erreur = _entier(domaine_id, "domaine_id")
            if erreur is not None:
                return erreur
        resultat = lister_notes_bourse_espace_prive(
            request.user, domaine_id=domaine_id
        )
        return _reponse_service(resultat)

    if request.method != "POST":
        return JsonResponse({"erreur": "Methode non autorisee."}, status=405)

    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    domaine_id, erreur = _entier(donnees.get("domaine_id"), "domaine_id")
    if erreur is not None:
        return erreur
    domaine = Domaine.objects.filter(pk=domaine_id).first()
    if domaine is None:
        return JsonResponse(
            {"erreur": "Domaine introuvable."}, status=404
        )
    article_bo = None
    if donnees.get("article_bo_id") is not None:
        article_id, erreur = _entier(
            donnees.get("article_bo_id"), "article_bo_id"
        )
        if erreur is not None:
            return erreur
        article_bo = ArticleBO.objects.filter(pk=article_id).first()
        if article_bo is None:
            return JsonResponse(
                {"erreur": "Article BO introuvable."}, status=404
            )
    resultat = publier_note_bourse(
        auteur=request.user,
        domaine=domaine,
        article_bo=article_bo,
        juridiction=donnees.get("juridiction", ""),
        titre=donnees.get("titre", ""),
        contenu=donnees.get("contenu", ""),
    )
    return _reponse_service(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def api_admin_moderer_bourse(request, note_id):
    """POST JSON : {"masquer": true, "motif": "..."}. Reserve a
    l'admin. Masque ou demasque une note (moderation tracee)."""
    donnees, erreur = _corps_json(request)
    if erreur is not None:
        return erreur
    note = NoteBourse.objects.filter(pk=note_id).first()
    if note is None:
        return JsonResponse({"erreur": "Note introuvable."}, status=404)
    resultat = moderer_note_bourse(
        note,
        request.user,
        masquer=donnees.get("masquer", True) is True,
        motif=donnees.get("motif", ""),
    )
    return _reponse_service(resultat)
