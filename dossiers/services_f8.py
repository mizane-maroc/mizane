"""Moteur F8 : transmission d'un dossier a un avocat, compteur 72h,
acceptation, refus, liberation sans penalite et re-proposition
(cahier des charges, section 4.7, lot 4).

Regles appliquees :
- transmission a un seul avocat a la fois, palier 2 ou 3 seulement
  (palier 1 = vitrine, refuse) ;
- consentement explicite du citoyen obligatoire avant transmission ;
- nom complet et telephone du citoyen masques tant que l'avocat n'a
  pas accepte le dossier ;
- compteur de 72h a partir de la transmission (date de consentement),
  rappels a 24h et 48h ;
- refus ou expiration : dossier libere sans penalite, puis propose a
  un seul autre avocat a la fois, jamais a un avocat deja sollicite ;
- chaque acceptation est prouvee par une ligne du journal horodate
  (consentement explicite, commission 0, loi 66-23 art. 143) ;
- chaque rappel cree une vraie notification dans l'application
  (journal.Notification) : le drapeau "envoye" ne passe a Vrai
  qu'apres la creation de la notification.

Aucun contenu juridique en dur : les delais viennent de settings
(MIZANE_F8_COMPTEUR_HEURES, MIZANE_F8_RAPPELS_HEURES).
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from communs.constantes import (
    DOSSIER_ACCEPTE,
    DOSSIER_LIBERE,
    DOSSIER_NOUVEAU,
)
from comptes.models import nettoyer_texte_simple
from journal.models import JournalHorodate, Notification

BASE_LEGALE_ART_143 = (
    "Loi n° 66-23, art. 143 (aucune commission, "
    "forfait fixe uniquement)"
)
MENTION_SANS_COMMISSION = (
    "Aucune commission percue. Forfait fixe uniquement "
    "(loi 66-23 art. 143)."
)


def _heures_compteur():
    """Duree du compteur F8 en heures (72 par defaut)."""
    return getattr(settings, "MIZANE_F8_COMPTEUR_HEURES", 72)


def _heures_rappels():
    """Heures de rappel du compteur F8 ([24, 48] par defaut)."""
    return list(
        getattr(settings, "MIZANE_F8_RAPPELS_HEURES", [24, 48])
    )


def _moment_transmission(dossier):
    """Moment de depart du compteur 72h : la transmission, c'est
    a dire la date de consentement. Repli sur la date limite moins
    72h, puis sur la date d'envoi, pour les anciens dossiers."""
    if dossier.consentement_date:
        return dossier.consentement_date
    if dossier.date_limite_acceptation:
        return dossier.date_limite_acceptation - timedelta(
            hours=_heures_compteur()
        )
    return dossier.date_envoi


def _notifier(utilisateur, type_notification, contenu):
    """Cree une vraie notification dans l'application et la
    renvoie. C'est la livraison : aucun rappel n'est marque
    "envoye" sans cette creation."""
    return Notification.objects.create(
        utilisateur=utilisateur,
        type_notification=type_notification,
        canal=Notification.CANAL_APPLICATION,
        contenu=contenu,
    )


@transaction.atomic
def transmettre_dossier_f8(
    dossier, avocat, citoyen, consentement_explicite
):
    """Transmet le dossier a un seul avocat (palier 2 ou 3).

    citoyen est le profil Citoyen qui transmet : il doit etre le
    proprietaire du dossier. Retourne un dict avec 'statut' :
    TRANSMIS, ERREUR ou REFUSE_PALIER_1.
    """
    if dossier.citoyen_id != citoyen.pk:
        return {
            "statut": "ERREUR",
            "message": "Seul le citoyen proprietaire du dossier "
            "peut le transmettre.",
        }
    if not consentement_explicite:
        return {
            "statut": "ERREUR",
            "message": "Le consentement explicite du citoyen est "
            "obligatoire avant transmission.",
        }
    if not avocat.peut_recevoir_f8():
        return {
            "statut": "REFUSE_PALIER_1",
            "message": "Envoi du dossier reserve aux avocats "
            "des paliers 2 et 3.",
        }
    if (
        dossier.statut == DOSSIER_NOUVEAU
        and dossier.avocat_id is not None
    ):
        return {
            "statut": "ERREUR",
            "message": "Ce dossier est deja en attente de "
            "reponse chez un avocat. Un seul destinataire a "
            "la fois.",
        }
    if dossier.statut == DOSSIER_ACCEPTE:
        return {
            "statut": "ERREUR",
            "message": "Ce dossier est deja accepte par un avocat.",
        }
    if avocat.pk in (dossier.avocats_sollicites or []):
        return {
            "statut": "ERREUR",
            "message": "Cet avocat a deja ete sollicite pour "
            "ce dossier.",
        }

    maintenant = timezone.now()
    dossier.avocat = avocat
    dossier.consentement = True
    dossier.consentement_date = maintenant
    dossier.statut = DOSSIER_NOUVEAU
    dossier.date_limite_acceptation = maintenant + timedelta(
        hours=_heures_compteur()
    )
    dossier.rappels_envoyes = []
    sollicites = list(dossier.avocats_sollicites or [])
    if avocat.pk not in sollicites:
        sollicites.append(avocat.pk)
    dossier.avocats_sollicites = sollicites
    dossier.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_TRANSMISSION_F8,
        acteur=citoyen.utilisateur,
        dossier=dossier,
        details={
            "dossier_id": str(dossier.pk),
            "avocat_id": str(avocat.pk),
            "consentement_explicite": True,
            "date_limite_acceptation": (
                dossier.date_limite_acceptation.isoformat()
            ),
            "commission": 0,
            "mention_legale": MENTION_SANS_COMMISSION,
        },
    )
    _notifier(
        avocat.utilisateur,
        Notification.TYPE_NOUVEAU_DOSSIER_F8,
        f"Nouveau dossier F8 : « {dossier.titre} ». Vous avez "
        f"{_heures_compteur()} heures pour accepter ou refuser.",
    )

    return {
        "statut": "TRANSMIS",
        "dossier_id": str(dossier.pk),
        "date_limite_acceptation": (
            dossier.date_limite_acceptation.isoformat()
        ),
        "message": "Dossier transmis a un seul avocat avec un "
        "delai de reponse de 72 heures.",
    }


@transaction.atomic
def accepter_dossier_f8(dossier, avocat):
    """Accepte le dossier : debloque les coordonnees du citoyen et
    prouve le consentement et l'absence de commission au journal
    horodate (loi 66-23 art. 143). Si le compteur est expire, le
    dossier est libere puis repropose, et le statut EXPIRE est
    renvoye."""
    if dossier.avocat_id != avocat.pk:
        return {
            "statut": "ERREUR",
            "message": "Vous n'etes pas le destinataire actif "
            "de ce dossier.",
        }
    if dossier.statut != DOSSIER_NOUVEAU:
        return {
            "statut": "ERREUR",
            "message": "Ce dossier n'est plus en attente de "
            "reponse.",
        }
    if dossier.compteur_expire:
        liberer_dossier_f8(dossier, motif="EXPIRATION_72H")
        reproposition = reproposer_dossier(dossier)
        return {
            "statut": "EXPIRE",
            "message": "Le delai de 72 heures est expire. Le "
            "dossier a ete libere sans penalite.",
            "reproposition": reproposition,
        }

    dossier.statut = DOSSIER_ACCEPTE
    dossier.save()

    # Messagerie interne : la conversation s ouvre a
    # l acceptation, dans la meme transaction que la prise en
    # charge. Aucune conversation avant acceptation.
    from dossiers.services_messagerie import (
        creer_conversation_a_acceptation,
    )

    creer_conversation_a_acceptation(dossier)

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_ACCEPTATION_F8,
        acteur=avocat.utilisateur,
        dossier=dossier,
        details={
            "dossier_id": str(dossier.pk),
            "citoyen_id": str(dossier.citoyen_id),
            "consentement_citoyen_verifie": dossier.consentement,
            "date_consentement": (
                dossier.consentement_date.isoformat()
                if dossier.consentement_date
                else None
            ),
            "commission": 0,
            "base_legale": BASE_LEGALE_ART_143,
        },
    )

    return {
        "statut": "ACCEPTE",
        "dossier_id": str(dossier.pk),
        "coordonnees_citoyen": {
            "nom_complet": nettoyer_texte_simple(
                dossier.citoyen.nom_complet
            ),
            "telephone": dossier.citoyen.telephone,
            "email": dossier.citoyen.utilisateur.email,
        },
    }


@transaction.atomic
def liberer_dossier_f8(dossier, motif="REFUS_AVOCAT"):
    """Libere le dossier sans penalite : plus de destinataire, plus
    de date limite, statut libere. Journalise la liberation."""
    ancien_avocat = dossier.avocat
    # Messagerie interne : si une conversation existait, elle
    # est cloturee, fil en lecture seule (motif dossier libere).
    from dossiers.models import Conversation
    from dossiers.services_messagerie import cloturer_conversation

    conversation = Conversation.objects.filter(
        dossier=dossier
    ).first()
    if conversation is not None and not conversation.cloturee:
        cloturer_conversation(
            conversation,
            Conversation.MOTIF_DOSSIER_LIBERE,
            acteur=(
                ancien_avocat.utilisateur
                if ancien_avocat
                else None
            ),
        )
    dossier.avocat = None
    dossier.statut = DOSSIER_LIBERE
    dossier.date_limite_acceptation = None
    dossier.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_LIBERATION_F8,
        acteur=(
            ancien_avocat.utilisateur if ancien_avocat else None
        ),
        dossier=dossier,
        details={
            "dossier_id": str(dossier.pk),
            "motif": motif,
            "penalite": False,
        },
    )
    return {"statut": "LIBERE", "motif": motif}


@transaction.atomic
def refuser_dossier_f8(dossier, avocat):
    """Refus par l'avocat destinataire : le dossier est libere sans
    penalite puis repropose a un seul autre avocat."""
    if dossier.avocat_id != avocat.pk:
        return {
            "statut": "ERREUR",
            "message": "Vous n'etes pas le destinataire actif "
            "de ce dossier.",
        }
    if dossier.statut != DOSSIER_NOUVEAU:
        return {
            "statut": "ERREUR",
            "message": "Ce dossier n'est plus en attente de "
            "reponse.",
        }
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_REFUS_F8,
        acteur=avocat.utilisateur,
        dossier=dossier,
        details={
            "dossier_id": str(dossier.pk),
            "motif": "REFUS_AVOCAT",
        },
    )
    liberation = liberer_dossier_f8(dossier, motif="REFUS_AVOCAT")
    reproposition = reproposer_dossier(dossier)
    return {
        "statut": "LIBERE",
        "motif": "REFUS_AVOCAT",
        "liberation": liberation,
        "reproposition": reproposition,
    }


def choisir_prochain_avocat(dossier):
    """Prochain avocat eligible, un seul a la fois (cahier 4.7.5) :
    palier 2 ou 3, jamais deja sollicite pour ce dossier. Preference
    a la meme specialite et a la meme ville, puis a la meme
    specialite, puis a la meme ville, puis a n'importe quel avocat
    eligible. Ordre deterministe par cle primaire. Renvoie None
    s'il n'y a plus d'avocat eligible."""
    from comptes.models import Avocat

    sollicites = list(dossier.avocats_sollicites or [])
    base = Avocat.objects.filter(palier__in=(2, 3)).exclude(
        pk__in=sollicites
    )
    if dossier.specialite_id:
        meme_specialite = base.filter(
            specialites__pk=dossier.specialite_id
        )
    else:
        meme_specialite = base.none()
    if dossier.ville:
        meme_ville = base.filter(ville=dossier.ville)
        meme_specialite_ville = meme_specialite.filter(
            ville=dossier.ville
        )
    else:
        meme_ville = base.none()
        meme_specialite_ville = base.none()
    for candidats in (
        meme_specialite_ville,
        meme_specialite,
        meme_ville,
        base,
    ):
        choix = candidats.order_by("pk").first()
        if choix is not None:
            return choix
    return None


@transaction.atomic
def reproposer_dossier(dossier):
    """Propose le dossier libere a un seul autre avocat eligible.
    Reutilise le consentement explicite initial du citoyen : la
    re-proposition fait partie du meme parcours F8 consenti. Ne
    fait rien si le dossier n'est pas libere, ou s'il n'y a plus
    d'avocat eligible."""
    if dossier.statut != DOSSIER_LIBERE:
        return {
            "statut": "ERREUR",
            "message": "Seul un dossier libere peut etre "
            "repropose.",
        }
    prochain = choisir_prochain_avocat(dossier)
    if prochain is None:
        return {
            "statut": "AUCUN_AVOCAT",
            "message": "Plus aucun avocat eligible pour ce "
            "dossier. Il reste libere.",
        }
    transmission = transmettre_dossier_f8(
        dossier,
        prochain,
        dossier.citoyen,
        consentement_explicite=True,
    )
    return {
        "statut": "REPROPOSE",
        "avocat_id": str(prochain.pk),
        "transmission": transmission,
    }


def presenter_dossier_pour_avocat(
    dossier, avocat=None, pour_proprietaire=False
):
    """Vue du dossier pour un avocat : nom complet et telephone du
    citoyen strictement masques tant que le dossier n'est pas
    accepte par cet avocat. Avec pour_proprietaire=True, le
    citoyen proprietaire voit ses propres donnees. Inclut les
    heures restantes du compteur 72h pour l'affichage du compte
    a rebours."""
    est_accepte = pour_proprietaire or (
        avocat is not None
        and dossier.statut == DOSSIER_ACCEPTE
        and dossier.avocat_id == avocat.pk
    )
    if dossier.date_limite_acceptation:
        restant = dossier.date_limite_acceptation - timezone.now()
        heures_restantes = max(
            0, int(restant.total_seconds() // 3600)
        )
    else:
        heures_restantes = None
    return {
        "id": str(dossier.pk),
        "titre": dossier.titre,
        "specialite": (
            dossier.specialite.get_nom_display()
            if dossier.specialite_id
            else ""
        ),
        "ville": dossier.ville,
        "statut": dossier.statut,
        "date_envoi": dossier.date_envoi.isoformat(),
        "date_limite_acceptation": (
            dossier.date_limite_acceptation.isoformat()
            if dossier.date_limite_acceptation
            else None
        ),
        "heures_restantes": heures_restantes,
        "faits_resumes": dossier.faits_resumes,
        "budget_declare_mad": (
            str(dossier.budget_declare_mad)
            if dossier.budget_declare_mad is not None
            else None
        ),
        "accord_provision": (
            {
                "explicite": True,
                "date": dossier.date_accord_provision.isoformat()
                if dossier.date_accord_provision
                else None,
                "mizane_detient_argent": False,
            }
            if dossier.accord_provision_explicite
            else None
        ),
        "citoyen": {
            "nom_complet": (
                nettoyer_texte_simple(dossier.citoyen.nom_complet)
                if est_accepte
                else "Identite masquee avant acceptation"
            ),
            "telephone": (
                dossier.citoyen.telephone
                if est_accepte
                else "Masque avant acceptation"
            ),
        },
    }


@transaction.atomic
def envoyer_rappel_f8(dossier, heures):
    """Envoie le rappel du compteur F8 a l'avocat destinataire :
    cree la notification, puis seulement marque l'heure comme
    envoyee dans rappels_envoyes. Renvoie True si le rappel a
    ete cree, False sinon (pas de destinataire, heure deja
    envoyee)."""
    if dossier.avocat_id is None:
        return False
    if heures in (dossier.rappels_envoyes or []):
        return False
    _notifier(
        dossier.avocat.utilisateur,
        Notification.TYPE_DELAI,
        f"Rappel : il reste moins de {72 - heures} heures pour "
        f"repondre au dossier F8 « {dossier.titre} ».",
    )
    envoyes = list(dossier.rappels_envoyes or [])
    envoyes.append(heures)
    dossier.rappels_envoyes = envoyes
    dossier.save(update_fields=["rappels_envoyes", "modifie_le"])
    return True


def traiter_compteurs_f8(maintenant=None):
    """Traite les compteurs 72h en attente (appele par la tache
    planifiee horaire) : rappels a 24h et 48h depuis la
    transmission, liberation a l'expiration puis re-proposition
    a un seul autre avocat. Renvoie les compteurs."""
    if maintenant is None:
        maintenant = timezone.now()
    from dossiers.models import DossierF8

    compteurs = {
        "liberes": 0,
        "reproposes": 0,
        "rappels_24": 0,
        "rappels_48": 0,
    }
    dossiers_en_attente = DossierF8.objects.filter(
        statut=DOSSIER_NOUVEAU
    ).select_related("citoyen", "avocat")
    for dossier in dossiers_en_attente:
        if dossier.compteur_expire:
            liberer_dossier_f8(dossier, motif="EXPIRATION_72H")
            compteurs["liberes"] += 1
            reproposition = reproposer_dossier(dossier)
            if reproposition.get("statut") == "REPROPOSE":
                compteurs["reproposes"] += 1
            continue
        if dossier.date_limite_acceptation is None:
            continue
        heures_ecoulees = (
            maintenant - _moment_transmission(dossier)
        ).total_seconds() / 3600
        for heures in _heures_rappels():
            if heures_ecoulees >= heures and envoyer_rappel_f8(
                dossier, heures
            ):
                compteurs[f"rappels_{heures}"] = (
                    compteurs.get(f"rappels_{heures}", 0) + 1
                )
    return compteurs
