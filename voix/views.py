"""Vues de l'application voix (F2, lot 2).

Saisie vocale en darija et en francais, lecture vocale des
reponses en darija. Regles :

- La reconnaissance vocale est celle du navigateur. La
  transcription s'affiche dans un champ que l'utilisateur voit et
  corrige avant envoi. L'enregistrement vocal n'est ni envoye au
  serveur ni conserve.
- La reponse est TOUJOURS calculee par le moteur deterministe
  (moteur/services.py) a partir du texte corrige par
  l'utilisateur, jamais a partir de la transcription brute. Le
  champ ``transcription_brute`` est accepte dans la requete pour
  tracer ce qui a ete dicte, mais il est ignore pour la reponse :
  l'endpoint refuse meme de repondre quand le texte corrige est
  absent, meme si une transcription est fournie.
- La lecture vocale passe par l'interface fournisseur de
  voix/tts.py : texte darija en ecriture arabe pret pour la
  synthese, voix Jamal (Azure, par defaut) ou Mouna (en
  option), locale ar-MA. Aucune synthese reelle ici.
  Le gabarit propose un apercu avec la voix du navigateur
  (API SpeechSynthesis de l'appareil), clairement etiquete
  comme apercu : ce n'est pas la voix Jamal choisie, qui est
  utilisee par la synthese Azure quand la lecture est
  disponible. La lecture
  continue (chapitres qui s'enchainent tout seuls, pause,
  retour a un chapitre precis, reecoute d'un seul passage)
  est pilotee par ce meme apercu, a partir du contrat
  ``lecture_continue`` de l'endpoint.
"""
import json

from django.conf import settings
from django.http import JsonResponse
from django.http.request import RawPostDataException
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from comptes.jeton_api import jeton_api_requis
from corpus.models import QuestionVerifiee
from moteur.services import MoteurReponses
from voix.tts import (
    VOIX_DARIJA_NOMS,
    fournisseur_tts,
    preparer_lecture,
    voix_disponibles,
)


def _erreur(message, statut=400):
    """Reponse d'erreur JSON, avec un message clair."""
    return JsonResponse({"erreur": message}, status=statut)


def _lire_donnees(request):
    """Lit le corps JSON d'une requete POST.

    Un POST avec un corps de formulaire (pas JSON) ne doit pas
    declencher d'erreur 500 : Django refuse alors l'acces a
    request.body une fois le flux lu (RawPostDataException).
    Dans ce cas, on lit les champs du formulaire quand ils sont
    presents, sinon on renvoie une erreur 400 claire. Renvoie
    (donnees, reponse_erreur) avec un seul des deux renseigne.
    """
    type_contenu = (request.content_type or "").lower()
    if "application/json" not in type_contenu and request.POST:
        return (
            {
                "texte_corrige": request.POST.get("texte_corrige"),
                "langue": request.POST.get("langue") or "fr",
                "transcription_brute": request.POST.get(
                    "transcription_brute"
                ),
            },
            None,
        )
    try:
        donnees = json.loads(request.body.decode("utf-8"))
    except RawPostDataException:
        if request.POST:
            return (
                {
                    "texte_corrige": request.POST.get("texte_corrige"),
                    "langue": request.POST.get("langue") or "fr",
                    "transcription_brute": request.POST.get(
                        "transcription_brute"
                    ),
                },
                None,
            )
        return (
            None,
            _erreur(
                "Le corps de la requete doit etre du JSON : "
                "envoyez un objet JSON avec le champ texte_corrige."
            ),
        )
    except (ValueError, UnicodeDecodeError):
        return (
            None,
            _erreur("Le corps de la requete n'est pas du JSON valide."),
        )
    if not isinstance(donnees, dict):
        return (
            None,
            _erreur("Le corps de la requete doit etre un objet JSON."),
        )
    return donnees, None


def _avertissement(langue="fr"):
    """Avertissement permanent, dans la langue demandee."""
    avertissements = settings.MIZANE_AVERTISSEMENT
    return avertissements.get(
        langue, avertissements.get("fr", "")
    )


@require_GET
def saisie_vocale(request):
    """GET /voix/ : page de saisie vocale. La page affiche les
    limites honnetes avant tout : reconnaissance darija faible,
    transcription a verifier et a corriger, reponse calculee sur
    le texte corrige, lecture darija avec la voix choisie par
    Moulay et son etat actuel."""
    fournisseur = fournisseur_tts()
    contexte = {
        "avertissement": _avertissement("fr"),
        "voix_nom": VOIX_DARIJA_NOMS[fournisseur.voix_id],
        "voix_disponibles": voix_disponibles(),
        "fournisseur_disponible": fournisseur.disponible(),
    }
    return render(request, "voix/saisie.html", contexte)


@require_POST
def repondre_voix_web(request):
    """POST /voix/repondre-web/ : même réponse que l'API, pour la
    page web publique. Protégée par le jeton CSRF de la page, sans
    jeton API : le navigateur de l'utilisateur ne détient pas de
    jeton API."""
    donnees, erreur = _lire_donnees(request)
    if erreur is not None:
        return erreur
    texte_corrige = donnees.get("texte_corrige")
    if texte_corrige is None or not str(texte_corrige).strip():
        return _erreur(
            "Le champ texte_corrige est obligatoire : verifiez et "
            "corrigez le texte avant de l'envoyer. La transcription "
            "brute ne suffit pas."
        )
    langue = donnees.get("langue", "fr") or "fr"
    utilisateur = request.user if request.user.is_authenticated else None
    try:
        resultat = MoteurReponses().repondre(
            str(texte_corrige),
            langue=langue,
            utilisateur=utilisateur,
        )
    except ValueError as exc:
        return _erreur(str(exc))
    resultat["source_reponse"] = "texte_corrige"
    return JsonResponse(resultat)


@csrf_exempt
@jeton_api_requis
@require_POST
def repondre_voix(request):
    """POST /voix/repondre/ : JSON {texte_corrige, langue
    optionnelle, transcription_brute optionnelle} -> resultat du
    moteur deterministe (reponse en 8 points, liste de questions
    proches, ou je ne sais pas).

    Seul ``texte_corrige`` sert a la reponse. ``transcription_brute``
    est ignoree : un appel sans texte corrige est refuse avec une
    erreur 400, meme si une transcription est fournie. La reponse
    porte le champ ``source_reponse`` (toujours "texte_corrige")
    pour que le contrat soit visible et testable. Lecture
    publique sans compte ; un appelant connecte voit sa question
    tracee dans son propre historique. L'exemption CSRF vise les
    clients JSON sans session, comme l'API du moteur.
    L'authentification se fait par jeton API
    (Authorization: Token <cle>), obligatoire depuis la decision
    Lot 1 n. 9 (18 novembre 2026).
    """
    donnees, erreur = _lire_donnees(request)
    if erreur is not None:
        return erreur
    texte_corrige = donnees.get("texte_corrige")
    if texte_corrige is None or not str(texte_corrige).strip():
        return _erreur(
            "Le champ texte_corrige est obligatoire : verifiez et "
            "corrigez le texte avant de l'envoyer. La transcription "
            "brute ne suffit pas."
        )
    langue = donnees.get("langue", "fr") or "fr"
    transcription_recue = "transcription_brute" in donnees
    utilisateur = None
    if request.user.is_authenticated:
        utilisateur = request.user
    try:
        resultat = MoteurReponses().repondre(
            str(texte_corrige),
            langue=langue,
            utilisateur=utilisateur,
        )
    except ValueError as exc:
        return _erreur(str(exc))
    resultat["source_reponse"] = "texte_corrige"
    resultat["transcription_brute_ignoree"] = transcription_recue
    return JsonResponse(resultat)


@require_GET
def lecture_reponse_web(request, question_id):
    """GET /voix/lecture-web/<id>/ : même lecture que l'API, pour
    la page web publique, sans jeton API."""
    try:
        question = (
            QuestionVerifiee.objects.select_related("domaine").get(
                pk=question_id
            )
        )
    except QuestionVerifiee.DoesNotExist:
        return _erreur("Question introuvable.", statut=404)
    try:
        return JsonResponse(
            preparer_lecture(
                question, voix_demandee=request.GET.get("voix")
            )
        )
    except ValueError as exc:
        return _erreur(str(exc), statut=400)


@jeton_api_requis
@require_GET
def lecture_reponse(request, question_id):
    """GET /voix/lecture/<question_id>/?voix=mouna : texte darija en
    ecriture arabe de la reponse, pret pour la synthese, avec la
    voix demandee (Jamal par defaut, Mouna en option) et l'etat de
    disponibilite. Une voix inconnue est refusee (400) avec un
    message clair qui liste les voix disponibles. Aucun audio
    n'est produit ici : le fournisseur Azure branche consomme
    cette charge utile pour synthetiser. Quand la lecture n'est pas
    disponible, la reponse l'explique clairement au lieu de
    simuler un audio."""
    try:
        question = (
            QuestionVerifiee.objects.select_related("domaine").get(
                pk=question_id
            )
        )
    except QuestionVerifiee.DoesNotExist:
        return _erreur("Question introuvable.", statut=404)
    try:
        return JsonResponse(
            preparer_lecture(
                question, voix_demandee=request.GET.get("voix")
            )
        )
    except ValueError as exc:
        return _erreur(str(exc), statut=400)
