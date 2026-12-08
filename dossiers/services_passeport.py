"""Cycle de vie du Passeport juridique familial et MRE (Lot 6,
section 4.14.8).

Adapte a notre modele dossiers.Passeport (pas de doublon) : le
citoyen prepare son dossier (BROUILLON, PRET) puis le transmet a
un avocat palier 2 ou 3 de son choix (TRANSMIS). Une fois transmis,
le passeport est verrouille : ni le brouillon ni le passage a PRET
ne peuvent le rouvrir.

La transmission est journalisee avec commission 0 et base legale
« Loi n° 66-23, art. 143 » (voir rapport : cette base legale est
a confirmer par l'avocat, l'art. 143 visant le courtage F8).
"""
from django.db import transaction

from communs.constantes import PALIER_2, PALIER_3
from comptes.models import nettoyer_texte_simple
from dossiers.models import Passeport
from journal.models import JournalHorodate

MESSAGE_ESPACE_PERSONNEL = (
    "Passeport enregistré en brouillon dans ton espace personnel."
)


def _passeport_du_citoyen(citoyen):
    """Passeport du citoyen (le plus ancien), ou None."""
    return (
        Passeport.objects.filter(citoyen=citoyen)
        .order_by("pk")
        .first()
    )


@transaction.atomic
def enregistrer_brouillon_passeport(
    citoyen,
    personne_confiance_nom="",
    personne_confiance_contact="",
    inventaire_patrimoine=None,
    situation_familiale=None,
    membres_famille=None,
):
    """Cree ou met a jour le passeport au statut BROUILLON
    (propriete exclusive du citoyen)."""
    passeport = _passeport_du_citoyen(citoyen)
    if passeport is None:
        passeport = Passeport.objects.create(citoyen=citoyen)

    if passeport.statut == Passeport.STATUT_TRANSMIS:
        return {
            "statut": "VERROUILLE",
            "message": "Ce passeport a deja ete transmis a l'avocat.",
        }

    if personne_confiance_nom:
        passeport.personne_confiance_nom = personne_confiance_nom.strip()
    if personne_confiance_contact:
        passeport.personne_confiance_contact = (
            personne_confiance_contact.strip()
        )
    if inventaire_patrimoine is not None:
        passeport.inventaire_patrimoine = inventaire_patrimoine
    if situation_familiale is not None:
        passeport.situation_familiale = situation_familiale
    if membres_famille is not None:
        passeport.membres_famille = membres_famille

    passeport.statut = Passeport.STATUT_BROUILLON
    passeport.save()

    return {
        "statut": passeport.statut,
        "passeport_id": passeport.pk,
        "message": MESSAGE_ESPACE_PERSONNEL,
    }


@transaction.atomic
def marquer_passeport_pret(citoyen):
    """Verifie que le dossier contient les informations minimales
    et passe le statut a PRET. Un passeport transmis reste
    VERROUILLE : il ne repasse jamais a PRET."""
    passeport = _passeport_du_citoyen(citoyen)
    if passeport is None:
        return {
            "statut": "ERREUR",
            "message": "Aucun passeport trouve pour ce compte.",
        }

    if passeport.statut == Passeport.STATUT_TRANSMIS:
        return {
            "statut": "VERROUILLE",
            "message": "Ce passeport a deja ete transmis a l'avocat.",
        }

    if not passeport.personne_confiance_nom or not passeport.inventaire_patrimoine:
        return {
            "statut": "INCOMPLET",
            "message": "Veuillez renseigner une personne de confiance "
            "et au moins un element de patrimoine avant de passer le "
            "dossier a Pret.",
        }

    passeport.statut = Passeport.STATUT_PRET
    passeport.save()

    return {
        "statut": passeport.statut,
        "passeport_id": passeport.pk,
        "message": "Votre passeport familial est pret.",
    }


@transaction.atomic
def transmettre_passeport_a_avocat(
    citoyen, avocat, consentement_explicite
):
    """Transmet le passeport PRET a un avocat palier 2 ou 3 choisi
    librement (statut TRANSMIS). En acces ouvert (mode test),
    tous les paliers peuvent recevoir, comme pour les dossiers
    F8 (Avocat.peut_recevoir_f8)."""
    if not consentement_explicite:
        return {
            "statut": "ERREUR",
            "message": "Le consentement explicite est obligatoire "
            "avant transmission.",
        }

    from django.conf import settings

    if not getattr(settings, "MIZANE_ACCES_OUVERT", False):
        if avocat is None or avocat.palier not in (PALIER_2, PALIER_3):
            return {
                "statut": "REFUSE",
                "message": "Transmission reservee aux avocats partenaires "
                "des paliers 2 et 3.",
            }
    elif avocat is None:
        return {
            "statut": "ERREUR",
            "message": "Avocat introuvable.",
        }

    passeport = _passeport_du_citoyen(citoyen)
    if passeport is None:
        return {"statut": "ERREUR", "message": "Aucun passeport trouve."}

    if passeport.statut != Passeport.STATUT_PRET:
        return {
            "statut": "BLOQUE",
            "message": "Le passeport doit etre au statut Pret avant "
            "toute transmission.",
        }

    passeport.avocat = avocat
    passeport.statut = Passeport.STATUT_TRANSMIS
    passeport.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_TRANSMISSION_PASSEPORT,
        acteur=citoyen.utilisateur,
        details={
            "passeport_id": passeport.pk,
            "avocat_id": avocat.pk,
            "consentement_explicite": True,
            "commission": 0,
            "base_legale": "Loi n° 66-23, art. 143",
        },
    )

    return {
        "statut": passeport.statut,
        "passeport_id": passeport.pk,
        "avocat_destinataire": nettoyer_texte_simple(
            avocat.nom_complet
        ),
    }


@transaction.atomic
def preparer_dossier_pour_avocat(citoyen, situation_familiale):
    """Prepare le dossier pour l'avocat (critere 4.14.8) : la
    situation familiale du cas complexe ou incomplet est
    enregistree dans le passeport, prete a etre transmise."""
    if not isinstance(situation_familiale, dict) or not situation_familiale:
        return {
            "statut": "ERREUR",
            "message": "La situation familiale est obligatoire pour "
            "preparer le dossier.",
        }

    passeport = _passeport_du_citoyen(citoyen)
    if passeport is None:
        passeport = Passeport.objects.create(citoyen=citoyen)

    if passeport.statut == Passeport.STATUT_TRANSMIS:
        return {
            "statut": "VERROUILLE",
            "message": "Ce passeport a deja ete transmis a l'avocat.",
        }

    passeport.situation_familiale = situation_familiale
    passeport.statut = Passeport.STATUT_BROUILLON
    passeport.save()

    return {
        "statut": passeport.statut,
        "passeport_id": passeport.pk,
        "message": "Dossier prepare dans ton passeport : complete-le "
        "puis transmets-le a un avocat.",
    }
