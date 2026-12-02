"""Rappels J-3 : traces et passerelles (P1.6).

Logique portee sur le rappel existant : WhatsApp d'abord, SMS en
secours, notification plateforme en plus. Chaque tentative laisse
une trace (canal, succes ou echec, erreur, date). Un statut FAILED
est rejoue au passage suivant, sans marquage mensonger : rien ne
bloque la relance tant qu'aucun succes n'existe pour l'echeance.

Les passerelles sont abstraites : elles levent NotImplementedError
en attendant les contrats externes (WhatsApp, SMS). Aucun vrai
envoi n'a lieu ici, l'echec est trace proprement.
"""
from abc import ABC, abstractmethod

from paiements.models import TraceRappelJ3


def cle_echeance_rappel_j3(abonnement):
    """Cle deterministe d'une echeance de rappel J-3 : elle lie
    l'abonnement et sa date de fin, donc deux passages sur la meme
    echeance partagent la meme cle."""
    date_fin = (
        abonnement.date_fin.isoformat()
        if abonnement.date_fin
        else "sans-fin"
    )
    return f"J3-ESPECES-{abonnement.id}-{date_fin}"


class PasserelleMessage(ABC):
    """Contrat d'envoi d'un message de rappel par un canal
    externe. La methode retourne un tuple (succes, erreur) :
    succes vrai si le message est parti, erreur vide en cas de
    succes, sinon le message d'erreur du fournisseur."""

    @abstractmethod
    def envoyer(self, destinataire, message):
        """Envoie le message au destinataire. Retourne le tuple
        (succes, erreur)."""
        raise NotImplementedError


class PasserelleWhatsApp(PasserelleMessage):
    """Passerelle WhatsApp, a brancher sur le contrat externe.
    En attendant, chaque envoi leve NotImplementedError."""

    def envoyer(self, destinataire, message):
        raise NotImplementedError(
            "Passerelle WhatsApp non branchee : "
            "contrat externe a venir."
        )


class PasserelleSMS(PasserelleMessage):
    """Passerelle SMS, a brancher sur le contrat externe.
    En attendant, chaque envoi leve NotImplementedError."""

    def envoyer(self, destinataire, message):
        raise NotImplementedError(
            "Passerelle SMS non branchee : contrat externe a venir."
        )


def _tenter_envoi(
    passerelle, abonnement, cle_echeance, canal, destinataire, message
):
    """Tente un envoi par une passerelle et trace la tentative.
    Renvoie vrai si le message est parti. Un echec, y compris une
    passerelle non branchee (NotImplementedError) ou l'absence de
    numero de telephone, est trace FAILED et jamais propage."""
    if not destinataire:
        succes = False
        erreur = "Aucun numero de telephone pour cet utilisateur."
    else:
        try:
            succes, erreur = passerelle.envoyer(
                destinataire, message
            )
            erreur = "" if succes else (
                erreur or "Echec sans message d'erreur."
            )
        except NotImplementedError as exc:
            succes = False
            erreur = str(exc) or "Passerelle non branchee."
        except Exception as exc:
            succes = False
            erreur = str(exc) or "Echec sans message d'erreur."
    TraceRappelJ3.objects.create(
        utilisateur=abonnement.utilisateur,
        abonnement=abonnement,
        cle_echeance=cle_echeance,
        canal=canal,
        statut=(
            TraceRappelJ3.STATUT_SUCCESS
            if succes
            else TraceRappelJ3.STATUT_FAILED
        ),
        erreur="" if succes else erreur,
    )
    return succes


def executer_rappel_j3(
    abonnement,
    cle_echeance,
    message,
    passerelle_whatsapp,
    passerelle_sms,
    notif_plateforme=None,
):
    """Execute un rappel J-3 pour une echeance donnee.

    Ordre des canaux : WhatsApp d'abord, SMS en secours si
    WhatsApp echoue, notification plateforme en plus. Un succes
    WhatsApp deja trace pour cette echeance n'est jamais renvoye,
    et une notification plateforme deja creee pour cette echeance
    n'est jamais recreee. Un echec est rejoue au passage suivant.

    notif_plateforme est un appelable sans argument qui cree la
    vraie notification plateforme (ou None si la plateforme n'est
    pas utilisee a ce passage). Son echec est trace FAILED.

    Retourne un dictionnaire : rappel_delivre (vrai si au moins
    un canal a abouti, a ce passage ou a un passage precedent),
    canal_final (WHATSAPP, SMS ou PLATEFORME, None si aucun
    canal n'a abouti) et notification_plateforme_creee (vrai si
    la notification plateforme existe pour cette echeance)."""
    utilisateur = abonnement.utilisateur
    destinataire = utilisateur.telephone

    def _succes_existe(canal):
        return TraceRappelJ3.objects.filter(
            cle_echeance=cle_echeance,
            canal=canal,
            statut=TraceRappelJ3.STATUT_SUCCESS,
        ).exists()

    whatsapp_delivre = _succes_existe(TraceRappelJ3.CANAL_WHATSAPP)
    if not whatsapp_delivre:
        whatsapp_delivre = _tenter_envoi(
            passerelle_whatsapp,
            abonnement,
            cle_echeance,
            TraceRappelJ3.CANAL_WHATSAPP,
            destinataire,
            message,
        )
    sms_delivre = False
    if not whatsapp_delivre:
        sms_delivre = _tenter_envoi(
            passerelle_sms,
            abonnement,
            cle_echeance,
            TraceRappelJ3.CANAL_SMS,
            destinataire,
            message,
        )

    notification_creee = False
    if notif_plateforme is not None:
        if _succes_existe(TraceRappelJ3.CANAL_PLATEFORME):
            notification_creee = True
        else:
            try:
                notif_plateforme()
                notification_creee = True
                erreur_plateforme = ""
            except Exception as exc:
                erreur_plateforme = str(exc) or (
                    "Echec sans message d'erreur."
                )
            TraceRappelJ3.objects.create(
                utilisateur=utilisateur,
                abonnement=abonnement,
                cle_echeance=cle_echeance,
                canal=TraceRappelJ3.CANAL_PLATEFORME,
                statut=(
                    TraceRappelJ3.STATUT_SUCCESS
                    if notification_creee
                    else TraceRappelJ3.STATUT_FAILED
                ),
                erreur=erreur_plateforme,
            )

    if whatsapp_delivre:
        canal_final = TraceRappelJ3.CANAL_WHATSAPP
    elif sms_delivre:
        canal_final = TraceRappelJ3.CANAL_SMS
    elif notification_creee:
        canal_final = TraceRappelJ3.CANAL_PLATEFORME
    else:
        canal_final = None

    return {
        "rappel_delivre": canal_final is not None,
        "canal_final": canal_final,
        "notification_plateforme_creee": notification_creee,
    }
