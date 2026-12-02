"""Traitement des confirmations recues par webhook (CMI et Mobile
Money). Idempotent : une double confirmation ne cree ni second
abonnement, ni second paiement, ni second recu.

Regles, dans cet ordre : secret manquant, signature invalide,
JSON invalide, reference manquante, paiement introuvable, garde
apres refus, montant, confirmation ou refus. Chaque appel est
journalise dans JournalWebhook avec l'empreinte SHA256 du corps
brut et la reference complete, jamais tronquee. Toutes les issues
viennent de StatutWebhook, jamais d'une chaine brute.
"""
import hashlib
import json
import logging
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone

from paiements import signature_webhook
from paiements.models import JournalWebhook, Paiement, StatutWebhook
from paiements.services import confirmer_paiement
from paiements.services_recu import assurer_recu

log = logging.getLogger("mizane.paiements.webhook")

STATUTS_SUCCES = {"CONFIRME", "SUCCESS", "APPROVED", "PAID"}
STATUTS_EXPIRE = {"EXPIRE", "EXPIRED"}
STATUTS_REFUSE = {"REFUSE", "REFUSED", "ECHEC", "FAILED"}


@dataclass
class ResultatWebhook:
    """Issue d'un appel webhook : code et statut HTTP."""

    code: str
    http_status: int


def _empreinte(corps_brut):
    """Empreinte SHA256 hexadecimale du corps brut."""
    return hashlib.sha256(corps_brut).hexdigest()


def _journaliser(
    canal, reference, signature_valide, issue, corps_brut, maintenant
):
    """Journalise l'appel, reference complete jamais tronquee."""
    JournalWebhook.objects.create(
        canal=canal,
        reference=reference,
        signature_valide=signature_valide,
        issue=issue,
        empreinte_corps_sha256=_empreinte(corps_brut),
        recu_le=maintenant,
    )


def _reference_du_corps(corps_brut):
    """Reference lue au mieux dans le corps, pour le journal
    seulement : elle ne sert jamais a valider l'appel."""
    try:
        donnees = json.loads(corps_brut.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return ""
    if not isinstance(donnees, dict):
        return ""
    return str(donnees.get("reference_paiement") or "")


def traiter_confirmation_webhook(
    canal, corps_brut, signature, secret, maintenant=None
):
    """Traite une confirmation webhook et retourne son issue.

    Payload attendu : {"paiement_id": int, "reference_paiement":
    str, "statut": str, "montant_dh": nombre}. Le secret vide ou
    absent refuse tout (SECRET_NON_CONFIGURE) : aucune cle de
    test ne sert jamais de repli.
    """
    maintenant = maintenant or timezone.now()
    if isinstance(corps_brut, str):
        corps_brut = corps_brut.encode("utf-8")
    reference_journal = _reference_du_corps(corps_brut)

    if not secret:
        _journaliser(
            canal,
            reference_journal,
            False,
            StatutWebhook.SECRET_NON_CONFIGURE,
            corps_brut,
            maintenant,
        )
        return ResultatWebhook(StatutWebhook.SECRET_NON_CONFIGURE, 403)
    # Verification par l'interface : le seul point d'appel.
    # creer_verificateur est le point de remplacement unique
    # pour le vrai schema CMI (voir signature_webhook).
    verificateur = signature_webhook.creer_verificateur(secret)
    if not verificateur.verifier(corps_brut, signature):
        _journaliser(
            canal,
            reference_journal,
            False,
            StatutWebhook.SIGNATURE_INVALIDE,
            corps_brut,
            maintenant,
        )
        return ResultatWebhook(StatutWebhook.SIGNATURE_INVALIDE, 403)
    try:
        donnees = json.loads(corps_brut.decode("utf-8"))
        if not isinstance(donnees, dict):
            raise ValueError("Corps JSON non objet")
    except (ValueError, UnicodeDecodeError):
        _journaliser(
            canal,
            "",
            True,
            StatutWebhook.DEMANDE_INVALIDE,
            corps_brut,
            maintenant,
        )
        return ResultatWebhook(StatutWebhook.DEMANDE_INVALIDE, 400)

    reference = str(donnees.get("reference_paiement") or "").strip()
    if not reference:
        _journaliser(
            canal,
            "",
            True,
            StatutWebhook.REFERENCE_MANQUANTE,
            corps_brut,
            maintenant,
        )
        return ResultatWebhook(StatutWebhook.REFERENCE_MANQUANTE, 400)

    try:
        paiement_id = int(donnees.get("paiement_id"))
    except (TypeError, ValueError):
        paiement_id = None

    paiement = None
    resultat = None
    try:
        with transaction.atomic():
            if paiement_id is not None:
                paiement = (
                    Paiement.objects.select_for_update()
                    .filter(pk=paiement_id)
                    .first()
                )
            if paiement is None:
                resultat = ResultatWebhook(
                    StatutWebhook.PAIEMENT_INTROUVABLE, 404
                )
            else:
                resultat = _appliquer(
                    paiement, reference, donnees, maintenant
                )
    except IntegrityError:
        # Course sur la meme reference : une autre requete a deja
        # gagne. L'appel est deja traite, sans doublon.
        resultat = ResultatWebhook(StatutWebhook.DEJA_TRAITE, 200)
    _journaliser(
        canal, reference, True, resultat.code, corps_brut, maintenant
    )
    if (
        paiement is not None
        and resultat.code == StatutWebhook.PAIEMENT_CONFIRME
    ):
        try:
            assurer_recu(paiement, maintenant=maintenant)
        except Exception:
            # L'activation reste acquise, le recu est rejouable.
            log.exception(
                "Recu non genere pour le paiement %s, a rejouer",
                paiement.pk,
            )
    return resultat


def _appliquer(paiement, reference, donnees, maintenant):
    """Applique le statut recu au paiement verrouille."""
    statut = str(donnees.get("statut") or "").strip().upper()
    if paiement.statut == "confirme":
        return ResultatWebhook(StatutWebhook.DEJA_TRAITE, 200)
    if (
        Paiement.objects.filter(reference_transaction=reference)
        .exclude(pk=paiement.pk)
        .exists()
    ):
        return ResultatWebhook(StatutWebhook.DEJA_TRAITE, 200)
    if statut in STATUTS_SUCCES:
        if paiement.statut == "echoue":
            # Garde apres refus : un succes recu apres un refus
            # ne reactive jamais le paiement.
            return ResultatWebhook(
                StatutWebhook.REFUS_CONFIRME_BLOQUE, 409
            )
        try:
            montant = Decimal(str(donnees.get("montant_dh")))
        except (InvalidOperation, TypeError, ValueError):
            montant = None
        if montant is None or montant != paiement.montant:
            return ResultatWebhook(StatutWebhook.MONTANT_INCORRECT, 400)
        resultat = confirmer_paiement(paiement, reference)
        if resultat["statut"] == "ACTIF":
            return ResultatWebhook(StatutWebhook.PAIEMENT_CONFIRME, 200)
        if resultat["statut"] == "DEJA_CONFIRME":
            return ResultatWebhook(StatutWebhook.DEJA_TRAITE, 200)
        if resultat["statut"] == "CODE_EXPIRE":
            return ResultatWebhook(StatutWebhook.CODE_EXPIRE, 200)
        return ResultatWebhook(StatutWebhook.DEMANDE_INVALIDE, 400)
    if statut in STATUTS_EXPIRE:
        paiement.statut = "echoue"
        paiement.save(update_fields=["statut"])
        return ResultatWebhook(StatutWebhook.CODE_EXPIRE, 200)
    if statut in STATUTS_REFUSE:
        paiement.statut = "echoue"
        paiement.save(update_fields=["statut"])
        return ResultatWebhook(StatutWebhook.PAIEMENT_REFUSE, 200)
    # Statut non reconnu : on ne marque pas le paiement echoue,
    # pour ne pas bloquer une confirmation valide ulterieure.
    return ResultatWebhook(StatutWebhook.STATUT_INVALIDE, 400)
