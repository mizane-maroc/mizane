"""Messagerie interne avocat et citoyen (etape 1 du rattrapage
des 47 items, conception du 9 decembre 2026).

Regles appliquees :
- une conversation par dossier F8 accepte, creee automatiquement
  a l acceptation, dans la meme transaction que la prise en
  charge (voir dossiers/services_f8.accepter_dossier_f8) ;
- aucune conversation avant acceptation, aucun contact avant ;
- texte seul, 4 000 caracteres maximum, pas de piece jointe :
  les pieces voyagent par le dossier et le coffre-fort ;
- chaque message cree une vraie notification de type message
  pour le destinataire, sans le texte du message ;
- jamais de SMS ni de courriel contenant un message ;
- aucun paiement ni lien de paiement dans le fil, Mizane ne
  detient jamais d argent et ne lit pas le contenu ;
- creation, cloture et signalement journalises, sans le contenu.
"""
from django.db import transaction
from django.utils import timezone

from communs.constantes import DOSSIER_ACCEPTE
from comptes.models import nettoyer_texte_simple
from dossiers.models import Conversation, Message
from journal.models import JournalHorodate, Notification


def _nom_auteur(utilisateur, conversation):
    """Nom affiche de l auteur, sans exposer de coordonnees."""
    if utilisateur.pk == conversation.citoyen.utilisateur_id:
        return nettoyer_texte_simple(
            conversation.citoyen.nom_complet
        )
    if utilisateur.pk == conversation.avocat.utilisateur_id:
        return nettoyer_texte_simple(
            conversation.avocat.nom_complet
        )
    return ""


def est_partie(conversation, utilisateur):
    """Vrai si l utilisateur est le citoyen ou l avocat du
    dossier de la conversation."""
    if utilisateur is None or not getattr(
        utilisateur, "is_authenticated", False
    ):
        return False
    return utilisateur.pk in (
        conversation.citoyen.utilisateur_id,
        conversation.avocat.utilisateur_id,
    )


def autre_partie_utilisateur(conversation, utilisateur):
    """Utilisateur de l autre partie, ou None."""
    if utilisateur.pk == conversation.citoyen.utilisateur_id:
        return conversation.avocat.utilisateur
    if utilisateur.pk == conversation.avocat.utilisateur_id:
        return conversation.citoyen.utilisateur
    return None


@transaction.atomic
def creer_conversation_a_acceptation(dossier):
    """Cree la conversation du dossier accepte, une seule fois.

    Appelee dans la transaction de l acceptation. Un dossier non
    accepte ou sans avocat ne cree rien. Retourne la conversation
    ou None.
    """
    if dossier.statut != DOSSIER_ACCEPTE or not dossier.avocat_id:
        return None
    conversation, creee = Conversation.objects.get_or_create(
        dossier=dossier,
        defaults={
            "citoyen_id": dossier.citoyen_id,
            "avocat_id": dossier.avocat_id,
        },
    )
    if creee:
        JournalHorodate.objects.create(
            evenement=(
                JournalHorodate.EVENEMENT_CONVERSATION_CREEE
            ),
            acteur=dossier.avocat.utilisateur,
            dossier=dossier,
            details={
                "dossier_id": str(dossier.pk),
                "conversation_id": str(conversation.pk),
                "commission": 0,
            },
        )
    return conversation


@transaction.atomic
def envoyer_message(conversation, auteur, texte):
    """Envoie un message texte seul dans une conversation
    ouverte. Retourne un dict avec statut ENVOYE ou ERREUR."""
    texte = texte.strip() if isinstance(texte, str) else ""
    if not est_partie(conversation, auteur):
        return {
            "statut": "ERREUR",
            "message": "Vous n etes pas partie a cette "
            "conversation.",
        }
    if conversation.cloturee:
        return {
            "statut": "ERREUR",
            "message": "Cette conversation est cloturee. "
            "Le fil reste visible en lecture seule.",
        }
    if conversation.dossier.statut != DOSSIER_ACCEPTE:
        return {
            "statut": "ERREUR",
            "message": "La messagerie s ouvre seulement apres "
            "acceptation du dossier.",
        }
    if not texte:
        return {
            "statut": "ERREUR",
            "message": "Le message est vide.",
        }
    if len(texte) > Message.LONGUEUR_MAX:
        return {
            "statut": "ERREUR",
            "message": "Le message depasse 4 000 caracteres.",
        }
    message = Message.objects.create(
        conversation=conversation, auteur=auteur, texte=texte
    )
    destinataire = autre_partie_utilisateur(conversation, auteur)
    Notification.objects.create(
        utilisateur=destinataire,
        type_notification=Notification.TYPE_MESSAGE,
        canal=Notification.CANAL_APPLICATION,
        contenu=(
            f"Nouveau message de "
            f"{_nom_auteur(auteur, conversation)} sur le "
            f"dossier {conversation.dossier.titre}"
        ),
    )
    return {
        "statut": "ENVOYE",
        "message_id": str(message.pk),
        "message": "Message envoye.",
    }


@transaction.atomic
def marquer_lus(conversation, utilisateur):
    """Marque comme lus les messages recus par l utilisateur.
    Retourne le nombre de messages marques."""
    if not est_partie(conversation, utilisateur):
        return 0
    maintenant = timezone.now()
    return (
        Message.objects.filter(
            conversation=conversation, lu=False
        )
        .exclude(auteur=utilisateur)
        .update(lu=True, lu_le=maintenant, modifie_le=maintenant)
    )


@transaction.atomic
def cloturer_conversation(conversation, motif, acteur=None):
    """Cloture la conversation : fil en lecture seule pour les
    deux parties. Idempotent. Journalise sans le contenu."""
    if conversation.cloturee:
        return conversation
    conversation.cloturee = True
    conversation.date_cloture = timezone.now()
    conversation.motif_cloture = motif
    conversation.save(
        update_fields=[
            "cloturee",
            "date_cloture",
            "motif_cloture",
            "modifie_le",
        ]
    )
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_CONVERSATION_CLOTUREE,
        acteur=acteur,
        dossier=conversation.dossier,
        details={
            "dossier_id": str(conversation.dossier_id),
            "conversation_id": str(conversation.pk),
            "motif": motif,
        },
    )
    return conversation


@transaction.atomic
def signaler_conversation(conversation, utilisateur):
    """Signale un probleme au back-office avec le seul
    identifiant de la conversation, sans le contenu du fil."""
    if not est_partie(conversation, utilisateur):
        return {
            "statut": "ERREUR",
            "message": "Vous n etes pas partie a cette "
            "conversation.",
        }
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_CONVERSATION_SIGNALEE,
        acteur=utilisateur,
        dossier=conversation.dossier,
        details={
            "dossier_id": str(conversation.dossier_id),
            "conversation_id": str(conversation.pk),
        },
    )
    return {
        "statut": "SIGNALE",
        "message": "Signalement transmis. Le contenu du fil "
        "n a pas ete transmis.",
    }


def conversations_utilisateur(utilisateur):
    """Conversations de l utilisateur, message recent d abord,
    avec le nombre de non lus par conversation."""
    conversations = (
        Conversation.objects.filter(
            citoyen__utilisateur=utilisateur
        )
        | Conversation.objects.filter(
            avocat__utilisateur=utilisateur
        )
    )
    conversations = conversations.select_related(
        "dossier",
        "citoyen__utilisateur",
        "avocat__utilisateur",
    ).distinct()
    lignes = []
    for conversation in conversations:
        dernier = (
            conversation.messages.order_by("-cree_le", "-id")
            .first()
        )
        non_lus = (
            conversation.messages.filter(lu=False)
            .exclude(auteur=utilisateur)
            .count()
        )
        if utilisateur.pk == conversation.citoyen.utilisateur_id:
            autre_nom = nettoyer_texte_simple(
                conversation.avocat.nom_complet
            )
        else:
            autre_nom = nettoyer_texte_simple(
                conversation.citoyen.nom_complet
            )
        lignes.append(
            {
                "conversation": conversation,
                "dossier": conversation.dossier,
                "autre_nom": autre_nom,
                "dernier_message": dernier,
                "dernier_texte": (
                    dernier.texte[:80] if dernier else ""
                ),
                "non_lus": non_lus,
                "tri": (
                    dernier.cree_le
                    if dernier
                    else conversation.cree_le
                ),
            }
        )
    lignes.sort(key=lambda ligne: ligne["tri"], reverse=True)
    return lignes


def nombre_messages_non_lus(utilisateur):
    """Badge de non lus : messages recus non lus de
    l utilisateur, toutes conversations confondues."""
    if utilisateur is None or not getattr(
        utilisateur, "is_authenticated", False
    ):
        return 0
    return (
        Message.objects.filter(lu=False)
        .exclude(auteur=utilisateur)
        .filter(
            conversation__citoyen__utilisateur=utilisateur
        )
        .count()
        + Message.objects.filter(lu=False)
        .exclude(auteur=utilisateur)
        .filter(
            conversation__avocat__utilisateur=utilisateur
        )
        .count()
    )
