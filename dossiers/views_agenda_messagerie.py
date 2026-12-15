"""Vues agenda et messagerie interne (etape 1 du rattrapage des
47 items, conception du 9 decembre 2026).

Agenda avocat : liste triee par urgence et calendrier du mois,
meme donnees. Messagerie : liste des conversations et fil par
dossier accepte. Aucune conversation avant acceptation, aucun
paiement dans le fil, Mizane ne lit pas le contenu.
"""
import calendar as module_calendrier
import json
from datetime import date, datetime

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from communs.constantes import DOSSIER_ACCEPTE, ROLE_AVOCAT
from comptes.models import nettoyer_texte_simple
from dossiers.models import Conversation, DossierF8, RendezVous
from dossiers.services_agenda import (
    acces_agenda,
    annuler_rendez_vous,
    confirmer_rendez_vous,
    construire_agenda_avocat,
    envoyer_rappels_agenda,
    mes_rendez_vous_citoyen,
    proposer_rendez_vous,
    rendez_vous_dossier,
)
from dossiers.services_messagerie import (
    cloturer_conversation,
    conversations_utilisateur,
    envoyer_message,
    est_partie,
    marquer_lus,
    nombre_messages_non_lus,
    signaler_conversation,
)


def _avocat(request):
    if not request.user.is_authenticated:
        return None
    return getattr(request.user, "profil_avocat", None)


def _citoyen(request):
    if not request.user.is_authenticated:
        return None
    return getattr(request.user, "profil_citoyen", None)


def _connexion(request):
    url = reverse("comptes:page_connexion")
    return redirect(f"{url}?next={request.path}")


def _grille_mois(lignes, annee, mois):
    """Grille du mois, semaine de lundi a dimanche, au maximum
    3 pastilles par jour puis le nombre restant."""
    par_jour = {}
    for ligne in lignes:
        jour = timezone.localtime(ligne["date_limite"]).date()
        par_jour.setdefault(jour, []).append(ligne)
    semaines = []
    for semaine in module_calendrier.monthcalendar(annee, mois):
        jours = []
        for numero in semaine:
            if numero == 0:
                jours.append(None)
                continue
            jour = date(annee, mois, numero)
            echeances = par_jour.get(jour, [])
            jours.append(
                {
                    "date": jour,
                    "numero": numero,
                    "echeances": echeances[:3],
                    "autres": max(0, len(echeances) - 3),
                    "total": len(echeances),
                    "aujourdhui": jour == timezone.localdate(),
                }
            )
        semaines.append(jours)
    return semaines


@require_GET
def page_agenda(request):
    """Page agenda de l avocat connecte : liste et calendrier."""
    if not request.user.is_authenticated:
        return _connexion(request)
    avocat = _avocat(request)
    if avocat is None or request.user.role != ROLE_AVOCAT:
        return render(
            request,
            "dossiers/agenda.html",
            {"erreur_acces": "Accès réservé aux avocats."},
            status=403,
        )
    if not acces_agenda(avocat):
        return render(
            request,
            "dossiers/agenda.html",
            {
                "avocat": avocat,
                "palier_insuffisant": True,
                "agenda": None,
                "messages_non_lus": nombre_messages_non_lus(
                    request.user
                ),
            },
        )
    envoyer_rappels_agenda(avocat)
    agenda = construire_agenda_avocat(avocat)
    vue = request.GET.get("vue") or "liste"
    aujourd_hui = timezone.localdate()
    try:
        annee = int(request.GET.get("annee") or aujourd_hui.year)
        mois = int(request.GET.get("mois") or aujourd_hui.month)
        date(annee, mois, 1)
    except (TypeError, ValueError):
        annee, mois = aujourd_hui.year, aujourd_hui.month
    mois_precedent = (
        (annee - 1, 12) if mois == 1 else (annee, mois - 1)
    )
    mois_suivant = (
        (annee + 1, 1) if mois == 12 else (annee, mois + 1)
    )
    jour_choisi = None
    lignes_jour = []
    parametre_jour = request.GET.get("jour") or ""
    try:
        jour_choisi = date.fromisoformat(parametre_jour)
        lignes_jour = [
            ligne
            for ligne in agenda["lignes"]
            if timezone.localtime(ligne["date_limite"]).date()
            == jour_choisi
        ]
    except ValueError:
        jour_choisi = None
    dossiers_acceptes = DossierF8.objects.filter(
        avocat=avocat, statut=DOSSIER_ACCEPTE
    ).order_by("-cree_le")
    return render(
        request,
        "dossiers/agenda.html",
        {
            "avocat": avocat,
            "agenda": agenda,
            "vue": vue,
            "annee": annee,
            "mois": mois,
            "mois_precedent": mois_precedent,
            "mois_suivant": mois_suivant,
            "semaines": _grille_mois(agenda["lignes"], annee, mois),
            "jour_choisi": jour_choisi,
            "lignes_jour": lignes_jour,
            "dossiers_acceptes": dossiers_acceptes,
            "messages_non_lus": nombre_messages_non_lus(
                request.user
            ),
        },
    )


@require_POST
def proposer_rendez_vous_vue(request, dossier_id):
    """Proposition d un creneau par le citoyen ou l avocat."""
    if not request.user.is_authenticated:
        return _connexion(request)
    dossier = get_object_or_404(DossierF8, pk=dossier_id)
    brut = (request.POST.get("date_heure") or "").strip()
    try:
        date_heure = datetime.fromisoformat(brut)
    except ValueError:
        date_heure = None
    resultat = proposer_rendez_vous(
        dossier,
        request.user,
        date_heure,
        (request.POST.get("mode") or "").strip(),
        note=request.POST.get("note") or "",
    )
    if resultat["statut"] == "PROPOSE":
        messages.success(request, "Créneau proposé.")
    else:
        messages.error(request, resultat["message"])
    retour = request.POST.get("retour") or ""
    if (
        retour.startswith("/")
        and not retour.startswith("//")
        and not retour.startswith("/\\")
    ):
        return redirect(retour)
    return redirect("dossiers:page_agenda")


@require_POST
def confirmer_rendez_vous_vue(request, rendez_vous_id):
    if not request.user.is_authenticated:
        return _connexion(request)
    rdv = get_object_or_404(RendezVous, pk=rendez_vous_id)
    resultat = confirmer_rendez_vous(rdv, request.user)
    if resultat["statut"] == "CONFIRME":
        messages.success(request, "Rendez-vous confirmé.")
    else:
        messages.error(request, resultat["message"])
    retour = request.POST.get("retour") or ""
    if (
        retour.startswith("/")
        and not retour.startswith("//")
        and not retour.startswith("/\\")
    ):
        return redirect(retour)
    return redirect("dossiers:page_agenda")


@require_POST
def annuler_rendez_vous_vue(request, rendez_vous_id):
    if not request.user.is_authenticated:
        return _connexion(request)
    rdv = get_object_or_404(RendezVous, pk=rendez_vous_id)
    resultat = annuler_rendez_vous(rdv, request.user)
    if resultat["statut"] == "ANNULE":
        messages.success(request, "Rendez-vous annulé.")
    else:
        messages.error(request, resultat["message"])
    retour = request.POST.get("retour") or ""
    if (
        retour.startswith("/")
        and not retour.startswith("//")
        and not retour.startswith("/\\")
    ):
        return redirect(retour)
    return redirect("dossiers:page_agenda")


@require_GET
def page_mes_rendez_vous(request):
    """Mes rendez-vous cote citoyen, lecture seule."""
    if not request.user.is_authenticated:
        return _connexion(request)
    citoyen = _citoyen(request)
    rendez_vous = (
        mes_rendez_vous_citoyen(citoyen) if citoyen else []
    )
    propositions = []
    if citoyen:
        propositions = list(
            RendezVous.objects.filter(
                dossier__citoyen=citoyen,
                statut=RendezVous.STATUT_PROPOSE,
            )
            .select_related("dossier", "dossier__avocat")
            .order_by("date_heure", "id")
        )
    return render(
        request,
        "dossiers/mes_rendez_vous.html",
        {
            "citoyen": citoyen,
            "rendez_vous": rendez_vous,
            "propositions": propositions,
            "messages_non_lus": nombre_messages_non_lus(
                request.user
            ),
        },
    )


@require_GET
def page_conversations(request):
    """Liste des conversations de l avocat ou du citoyen."""
    if not request.user.is_authenticated:
        return _connexion(request)
    return render(
        request,
        "dossiers/conversations.html",
        {
            "lignes": conversations_utilisateur(request.user),
            "messages_non_lus": nombre_messages_non_lus(
                request.user
            ),
        },
    )


def _conversation_dossier(request, dossier_id):
    dossier = get_object_or_404(
        DossierF8.objects.select_related(
            "citoyen__utilisateur", "avocat__utilisateur"
        ),
        pk=dossier_id,
    )
    conversation = (
        Conversation.objects.select_related(
            "dossier",
            "citoyen__utilisateur",
            "avocat__utilisateur",
        )
        .filter(dossier=dossier)
        .first()
    )
    return dossier, conversation


def page_conversation(request, dossier_id):
    """Fil de la conversation du dossier. Ouvrir marque lu."""
    if not request.user.is_authenticated:
        return _connexion(request)
    dossier, conversation = _conversation_dossier(
        request, dossier_id
    )
    if conversation is None or not est_partie(
        conversation, request.user
    ):
        return render(
            request,
            "dossiers/conversation.html",
            {
                "dossier": dossier,
                "conversation": None,
                "erreur_acces": (
                    "La conversation s ouvre quand le dossier "
                    "est accepté."
                ),
            },
            status=403,
        )
    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        if action == "envoyer":
            resultat = envoyer_message(
                conversation,
                request.user,
                request.POST.get("texte") or "",
            )
            if resultat["statut"] != "ENVOYE":
                messages.error(request, resultat["message"])
        elif action == "cloturer":
            if (
                request.user.pk
                == conversation.avocat.utilisateur_id
            ):
                cloturer_conversation(
                    conversation,
                    Conversation.MOTIF_DOSSIER_CLOS,
                    acteur=request.user,
                )
                messages.success(
                    request, "Conversation clôturée."
                )
            elif (
                request.user.pk
                == conversation.citoyen.utilisateur_id
            ):
                cloturer_conversation(
                    conversation,
                    Conversation.MOTIF_CONSENTEMENT_RETIRE,
                    acteur=request.user,
                )
                messages.success(
                    request, "Conversation clôturée."
                )
        elif action == "signaler":
            resultat = signaler_conversation(
                conversation, request.user
            )
            if resultat["statut"] == "SIGNALE":
                messages.success(
                    request, "Signalement transmis."
                )
            else:
                messages.error(request, resultat["message"])
        return redirect(
            "dossiers:page_conversation", dossier_id=dossier.pk
        )
    marquer_lus(conversation, request.user)
    fil = list(conversation.messages.select_related("auteur"))
    if request.user.pk == conversation.citoyen.utilisateur_id:
        autre_nom = nettoyer_texte_simple(
            conversation.avocat.nom_complet
        )
        est_avocat = False
    else:
        autre_nom = nettoyer_texte_simple(
            conversation.citoyen.nom_complet
        )
        est_avocat = True
    dernier_envoye_lu = any(
        message.auteur_id == request.user.pk and message.lu
        for message in fil
    )
    return render(
        request,
        "dossiers/conversation.html",
        {
            "dossier": dossier,
            "conversation": conversation,
            "fil": fil,
            "autre_nom": autre_nom,
            "est_avocat": est_avocat,
            "dernier_envoye_lu": dernier_envoye_lu,
            "rendez_vous": rendez_vous_dossier(dossier),
            "messages_non_lus": nombre_messages_non_lus(
                request.user
            ),
        },
    )


def _corps(request):
    if request.content_type and "json" in request.content_type:
        try:
            corps = json.loads(request.body or b"{}")
        except json.JSONDecodeError:
            return {}
        return corps if isinstance(corps, dict) else {}
    return request.POST


def _api_conversation(request, dossier_id, action):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"erreur": "Connexion requise."}, status=401
        )
    dossier, conversation = _conversation_dossier(
        request, dossier_id
    )
    if conversation is None or not est_partie(
        conversation, request.user
    ):
        return JsonResponse(
            {
                "erreur": "La conversation s ouvre quand le "
                "dossier est accepté."
            },
            status=403,
        )
    corps = _corps(request)
    if action == "envoyer":
        resultat = envoyer_message(
            conversation, request.user, corps.get("texte") or ""
        )
        statut = 200 if resultat["statut"] == "ENVOYE" else 400
        return JsonResponse(resultat, status=statut)
    if action == "marquer_lu":
        nombre = marquer_lus(conversation, request.user)
        return JsonResponse(
            {"statut": "LU", "messages_marques": nombre}
        )
    if action == "cloturer":
        if request.user.pk == conversation.avocat.utilisateur_id:
            motif = Conversation.MOTIF_DOSSIER_CLOS
        else:
            motif = Conversation.MOTIF_CONSENTEMENT_RETIRE
        cloturer_conversation(
            conversation, motif, acteur=request.user
        )
        return JsonResponse({"statut": "CLOTUREE", "motif": motif})
    if action == "signaler":
        resultat = signaler_conversation(
            conversation, request.user
        )
        statut = 200 if resultat["statut"] == "SIGNALE" else 400
        return JsonResponse(resultat, status=statut)
    return JsonResponse({"erreur": "Action inconnue."}, status=400)


@require_POST
def api_envoyer_message(request, dossier_id):
    return _api_conversation(request, dossier_id, "envoyer")


@require_POST
def api_marquer_lu(request, dossier_id):
    return _api_conversation(request, dossier_id, "marquer_lu")


@require_POST
def api_cloturer_conversation(request, dossier_id):
    return _api_conversation(request, dossier_id, "cloturer")


@require_POST
def api_signaler_conversation(request, dossier_id):
    return _api_conversation(request, dossier_id, "signaler")
