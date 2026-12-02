"""Vues de recherche F1 (Lot 2) : page web, API JSON, détail d'une
question, page Mes réponses consultées, service worker hors ligne.

Lecture publique sans compte pour la recherche et les réponses.
Aucune vue ne renvoie les données d'un autre utilisateur : la page
Mes réponses consultées ne montre que l'historique de l'appelant
(son compte s'il est connecté, sinon les lignes mémorisées dans sa
session). L'avertissement permanent vient des paramètres, via le
moteur, et s'affiche sur chaque réponse. Aucun contenu juridique
n'est écrit ici : tout vient du corpus, via le moteur.
"""
import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from comptes.jeton_api import jeton_api_requis
from corpus.models import QuestionVerifiee
from moteur.models import (
    STATUT_JE_NE_SAIS_PAS,
    STATUT_REPONSE,
    HistoriqueRecherche,
)
from moteur.services import LANGUES_CODES, MoteurReponses
from recherche.services import domaines_proches
from recherche.textes import LANGUES_AFFICHAGE, textes_langue

LIMITE_MES_REPONSES = 50
CLE_SESSION_MES_REPONSES = "recherche_mes_reponses"


def _langue(request):
    """Langue demandée (?langue=), sinon langue mémorisée en
    session, sinon français. Le choix est persisté en session."""
    langue = request.GET.get("langue") or request.session.get("langue")
    if langue not in LANGUES_CODES:
        langue = "fr"
    request.session["langue"] = langue
    return langue


def _utilisateur(request):
    """Utilisateur connecté, ou None pour un visiteur sans compte."""
    if request.user.is_authenticated:
        return request.user
    return None


def _contexte(request, langue):
    """Contexte commun aux pages : textes d'interface, langues."""
    return {
        "langue": langue,
        "t": textes_langue(langue),
        "langues": LANGUES_AFFICHAGE,
    }


def _memoriser_reponse(request, question_texte, langue, utilisateur):
    """Mémorise la ligne d'historique d'une réponse dans la session,
    pour la page Mes réponses consultées d'un visiteur sans compte.
    La ligne est retrouvée telle que le moteur vient de la tracer :
    même texte, même langue, même utilisateur (ou sans utilisateur).
    Au plus 50 lignes, la plus récente d'abord."""
    lignes = HistoriqueRecherche.objects.filter(
        question_texte=question_texte,
        langue=langue,
        statut_reponse=STATUT_REPONSE,
    )
    if utilisateur is not None:
        lignes = lignes.filter(utilisateur=utilisateur)
    else:
        lignes = lignes.filter(utilisateur__isnull=True)
    ligne = lignes.order_by("-cree_le").first()
    if ligne is None:
        return
    identifiants = request.session.get(CLE_SESSION_MES_REPONSES, [])
    if ligne.id in identifiants:
        identifiants.remove(ligne.id)
    identifiants.insert(0, ligne.id)
    request.session[CLE_SESSION_MES_REPONSES] = identifiants[
        :LIMITE_MES_REPONSES
    ]


def _repondre(request, question_texte, langue, domaine=None):
    """Appelle le moteur et ajoute les domaines proches quand il
    répond je ne sais pas. Mémorise aussi la réponse en session."""
    utilisateur = _utilisateur(request)
    resultat = MoteurReponses().repondre(
        question_texte,
        langue=langue,
        domaine=domaine,
        utilisateur=utilisateur,
    )
    if resultat["statut"] == STATUT_JE_NE_SAIS_PAS:
        resultat["domaines_proches"] = domaines_proches(
            MoteurReponses.normaliser(question_texte)
        )
    else:
        resultat["domaines_proches"] = []
    if resultat["statut"] == STATUT_REPONSE:
        _memoriser_reponse(request, question_texte, langue, utilisateur)
    return resultat


@require_GET
def page_recherche(request):
    """GET /recherche/ : page de recherche. Sans paramètre q, le
    formulaire seul. Avec q, le résultat du moteur : réponse en
    8 points, liste de questions proches, ou je ne sais pas avec
    domaines proches."""
    langue = _langue(request)
    question_texte = (request.GET.get("q") or "").strip()
    contexte = _contexte(request, langue)
    contexte["question_texte"] = question_texte
    contexte["resultat"] = None
    if question_texte:
        try:
            contexte["resultat"] = _repondre(
                request, question_texte, langue
            )
        except Exception:
            contexte["resultat"] = {
                "statut": STATUT_JE_NE_SAIS_PAS,
                "question": None,
                "points": [],
                "avertissement": "",
                "sources": [],
                "questions_proches": [],
                "domaines_proches": [],
                "erreur_technique": (
                    "La recherche n'a pas pu aboutir. Réessaie dans "
                    "un instant."
                ),
            }
    return render(request, "recherche/recherche.html", contexte)


@csrf_exempt
@jeton_api_requis
def api_recherche(request):
    """POST /recherche/api/ (JSON {question, langue, domaine
    optionnel}) ou GET /recherche/api/?question=... : même résultat
    que la page, en JSON, avec la clé domaines_proches en plus
    (remplie seulement pour je ne sais pas). L'exemption CSRF vise
    les clients JSON sans session ; l'authentification se fait par
    jeton API (Authorization: Token <cle>), obligatoire depuis
    la decision Lot 1 n. 9 (18 novembre 2026)."""
    if request.method == "POST":
        try:
            donnees = json.loads(request.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return JsonResponse(
                {"erreur": "Le corps de la requête n'est pas du JSON valide."},
                status=400,
            )
        if not isinstance(donnees, dict):
            return JsonResponse(
                {"erreur": "Le corps de la requête doit être un objet JSON."},
                status=400,
            )
        question_texte = donnees.get("question")
        langue = donnees.get("langue", "fr") or "fr"
        domaine = donnees.get("domaine")
    elif request.method == "GET":
        question_texte = request.GET.get("question")
        langue = request.GET.get("langue", "fr") or "fr"
        domaine = request.GET.get("domaine")
    else:
        return JsonResponse(
            {"erreur": "Méthode non autorisée."}, status=405
        )
    if question_texte is None or not str(question_texte).strip():
        return JsonResponse(
            {"erreur": "Le champ question est obligatoire."}, status=400
        )
    if langue not in LANGUES_CODES:
        langue = "fr"
    try:
        resultat = _repondre(
            request, question_texte, langue, domaine=domaine
        )
    except ValueError as exc:
        return JsonResponse({"erreur": str(exc)}, status=400)
    return JsonResponse(resultat)


@require_GET
def detail_question(request, question_id):
    """GET /recherche/questions/<id>/ : réponse en 8 points d'une
    question vérifiée, dans la langue demandée (?langue=, défaut
    fr, repli français signalé point par point). Page mise en cache
    par le service worker pour la lecture hors ligne."""
    langue = _langue(request)
    try:
        question = (
            QuestionVerifiee.objects.select_related("domaine")
            .prefetch_related("articles")
            .get(pk=question_id)
        )
    except QuestionVerifiee.DoesNotExist:
        contexte = _contexte(request, langue)
        return render(
            request,
            "recherche/question_introuvable.html",
            contexte,
            status=404,
        )
    contexte = _contexte(request, langue)
    contexte["question"] = question
    contexte["rendu"] = MoteurReponses().rendre(question, langue)
    return render(request, "recherche/question.html", contexte)


@require_GET
def mes_reponses(request):
    """GET /recherche/mes-reponses/ : réponses déjà consultées,
    lisibles hors ligne une fois téléchargées. Pour un utilisateur
    connecté, son historique en base ; pour un visiteur sans
    compte, les lignes mémorisées dans sa session. Seules les
    réponses (statut reponse) sont listées."""
    langue = _langue(request)
    utilisateur = _utilisateur(request)
    if utilisateur is not None:
        lignes = (
            HistoriqueRecherche.objects.filter(
                utilisateur=utilisateur,
                statut_reponse=STATUT_REPONSE,
            )
            .select_related(
                "question_selectionnee",
                "question_selectionnee__domaine",
            )
            .order_by("-cree_le")[:LIMITE_MES_REPONSES]
        )
        lignes = list(lignes)
    else:
        identifiants = request.session.get(CLE_SESSION_MES_REPONSES, [])
        lignes = list(
            HistoriqueRecherche.objects.filter(
                pk__in=identifiants,
                statut_reponse=STATUT_REPONSE,
            ).select_related(
                "question_selectionnee",
                "question_selectionnee__domaine",
            )
        )
        ordre = {pk: rang for rang, pk in enumerate(identifiants)}
        lignes.sort(key=lambda ligne: ordre.get(ligne.id, 0))
    contexte = _contexte(request, langue)
    contexte["lignes"] = lignes
    contexte["utilisateur_connecte"] = utilisateur is not None
    return render(request, "recherche/mes_reponses.html", contexte)


@require_GET
def service_worker(request):
    """GET /recherche/sw.js : service worker minimal du mode hors
    ligne. Il met en cache la page Mes réponses consultées et les
    pages de réponses déjà ouvertes. Servi sous /recherche/ pour
    que sa portée couvre les pages de recherche."""
    return render(
        request,
        "recherche/sw.js",
        content_type="application/javascript",
    )
