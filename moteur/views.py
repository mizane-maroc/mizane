"""Vues API du moteur (domaines, questions, recherche).

Lecture publique sans compte pour les domaines et les questions.
Aucune vue ne renvoie de donnee d'un autre utilisateur : la
recherche ne renvoie que la reponse publique et, pour un appelant
connecte, ne trace que sa propre question dans son historique.
Les erreurs sont en JSON, avec un message clair.
"""
import json

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from corpus.models import Domaine, QuestionVerifiee
from moteur.services import MoteurReponses

TAILLE_PAGE_DEFAUT = 20
TAILLE_PAGE_MAX = 100


def _erreur(message, statut=400):
    """Reponse d'erreur JSON, sans donnee d'un autre utilisateur."""
    return JsonResponse({"erreur": message}, status=statut)


def _domaine_json(domaine, nombre_questions=None):
    """Serialisation publique d'un domaine. Le nombre de questions
    est compte en base, pas relu du champ stocke, pour rester vrai
    meme si le champ stocke n'a pas ete mis a jour."""
    if nombre_questions is None:
        nombre_questions = domaine.questions.count()
    return {
        "slug": domaine.slug,
        "nom": domaine.nom,
        "nom_i18n": domaine.nom_i18n or {},
        "nombre_questions": nombre_questions,
        "statut": domaine.statut,
    }


def _question_resume_json(question):
    """Resume public d'une question, sans ses 8 points."""
    return {
        "id": question.id,
        "domaine": question.domaine.slug,
        "numero": question.numero,
        "intitule": question.intitule,
        "intitule_i18n": question.intitule_i18n or {},
        "statut_verification": question.statut_verification,
        "date_derniere_verification": (
            question.date_derniere_verification.isoformat()
            if question.date_derniere_verification
            else None
        ),
        "version": question.version,
    }


def _taille_page(request):
    """Taille de page demandee, bornee entre 1 et TAILLE_PAGE_MAX."""
    try:
        taille = int(request.GET.get("taille_page", TAILLE_PAGE_DEFAUT))
    except (TypeError, ValueError):
        return TAILLE_PAGE_DEFAUT
    return max(1, min(taille, TAILLE_PAGE_MAX))


@require_GET
def liste_domaines(request):
    """GET /api/domaines/ : liste publique des domaines, avec le
    nombre de questions de chacun."""
    domaines = Domaine.objects.all().order_by("nom")
    donnees = []
    for domaine in domaines:
        donnees.append(_domaine_json(domaine))
    return JsonResponse({"domaines": donnees, "total": len(donnees)})


@require_GET
def detail_domaine(request, slug):
    """GET /api/domaines/<slug>/ : detail d'un domaine et ses
    questions, paginees (?page=, ?taille_page=, 20 par defaut)."""
    try:
        domaine = Domaine.objects.get(slug=slug)
    except Domaine.DoesNotExist:
        return _erreur("Domaine introuvable.", statut=404)
    questions = (
        QuestionVerifiee.objects.filter(domaine=domaine)
        .select_related("domaine")
        .order_by("numero")
    )
    paginateur = Paginator(questions, _taille_page(request))
    page = paginateur.get_page(request.GET.get("page", 1))
    return JsonResponse(
        {
            "domaine": _domaine_json(domaine, nombre_questions=paginateur.count),
            "questions": [
                _question_resume_json(question)
                for question in page.object_list
            ],
            "pagination": {
                "page": page.number,
                "pages": paginateur.num_pages,
                "total": paginateur.count,
                "taille_page": paginateur.per_page,
            },
        }
    )


@require_GET
def detail_question(request, question_id):
    """GET /api/questions/<id>/ : reponse en 8 points d'une question
    verifiee, dans la langue demandee (?langue=, defaut fr, repli
    francais signale point par point)."""
    try:
        question = (
            QuestionVerifiee.objects.select_related("domaine")
            .prefetch_related("articles")
            .get(pk=question_id)
        )
    except QuestionVerifiee.DoesNotExist:
        return _erreur("Question introuvable.", statut=404)
    langue = request.GET.get("langue", "fr")
    rendu = MoteurReponses().rendre(question, langue)
    return JsonResponse(rendu)


@csrf_exempt
@require_POST
def recherche(request):
    """POST /api/recherche/ : JSON {question, langue, domaine
    optionnel} -> resultat de repondre() (reponse, liste de
    questions proches, ou je ne sais pas). Lecture publique sans
    compte ; un appelant connecte voit sa question tracee dans
    son propre historique. L'exemption CSRF vise les clients JSON
    sans session ; l'authentification par jeton reste a trancher
    dans un lot ulterieur."""
    try:
        donnees = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return _erreur("Le corps de la requete n'est pas du JSON valide.")
    if not isinstance(donnees, dict):
        return _erreur("Le corps de la requete doit etre un objet JSON.")
    question = donnees.get("question")
    if question is None or not str(question).strip():
        return _erreur("Le champ question est obligatoire.")
    langue = donnees.get("langue", "fr") or "fr"
    domaine = donnees.get("domaine")
    utilisateur = None
    if request.user.is_authenticated:
        utilisateur = request.user
    try:
        resultat = MoteurReponses().repondre(
            question,
            langue=langue,
            domaine=domaine,
            utilisateur=utilisateur,
        )
    except ValueError as exc:
        return _erreur(str(exc))
    return JsonResponse(resultat)
