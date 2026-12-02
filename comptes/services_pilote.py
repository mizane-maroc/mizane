"""Automatisation du pilote avocat 1 mois (cahier des charges,
section 4.11 critere 4, lot 4).

Regles appliquees :
- 1 mois gratuit, palier 2 offert, frais d'entree 0 DH, un seul
  pilote par avocat ;
- convention pilote signee et justificatif d'inscription au
  barreau verifie obligatoires avant activation ;
- rappels aux jours 23, 27 et 29 ;
- expiration au jour 30 sans aucun debit automatique, palier 2
  en pause (retour au palier d'avant le pilote), donnees
  conservees ;
- un avocat palier 3 garde son palier 3 : le pilote ne promeut
  que du palier 1 vers le palier 2, et l'expiration restaure le
  palier d'avant le pilote ;
- chaque rappel cree une vraie notification dans l'application
  (journal.Notification) : le drapeau "envoye" ne passe a Vrai
  qu'apres la creation de la notification.

La duree et le palier offert viennent de settings
(MIZANE_TARIFS pilote_duree_jours, pilote_palier). Les jours de
rappel (23, 27, 29) sont fixes par le cahier 4.11.4.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from journal.models import JournalHorodate, Notification

JOURS_RAPPELS_PILOTE = (23, 27, 29)


def _duree_pilote_jours():
    """Duree du pilote en jours (30 par defaut)."""
    tarifs = getattr(settings, "MIZANE_TARIFS", {}) or {}
    return int(tarifs.get("pilote_duree_jours", 30))


def _palier_pilote():
    """Palier offert pendant le pilote (2 par defaut)."""
    tarifs = getattr(settings, "MIZANE_TARIFS", {}) or {}
    return int(tarifs.get("pilote_palier", 2))


def _convention(avocat):
    """Convention pilote de l'avocat, ou None."""
    return getattr(avocat, "convention_pilote", None)


def _notifier(utilisateur, contenu):
    """Cree une vraie notification dans l'application."""
    return Notification.objects.create(
        utilisateur=utilisateur,
        type_notification=Notification.TYPE_DELAI,
        canal=Notification.CANAL_APPLICATION,
        contenu=contenu,
    )


@transaction.atomic
def activer_pilote_avocat(avocat, admin_utilisateur):
    """Active le pilote 1 mois pour un avocat. Retourne un dict
    avec 'statut' : ACTIF ou REFUSE."""
    convention = _convention(avocat)
    if convention is None or not avocat.convention_pilote_signee:
        return {
            "statut": "REFUSE",
            "message": "La convention pilote doit etre signee "
            "avant activation.",
        }
    if convention.date_activation is not None:
        return {
            "statut": "REFUSE",
            "message": "Cet avocat a deja beneficie d'un "
            "programme pilote.",
        }
    if not avocat.justificatif_barreau_verifie:
        return {
            "statut": "REFUSE",
            "message": "Le justificatif d'inscription au "
            "barreau doit etre verifie.",
        }

    maintenant = timezone.now()
    palier_avant = avocat.palier
    convention.palier_avant_pilote = palier_avant
    convention.date_activation = maintenant
    convention.date_fin = maintenant + timedelta(
        days=_duree_pilote_jours()
    )
    convention.rappels_envoyes = []
    convention.save()

    # Seul un palier 1 est promu vers le palier pilote. Un
    # palier 2 reste palier 2, un palier 3 reste palier 3.
    if avocat.palier == 1:
        avocat.palier = _palier_pilote()
    avocat.est_pilote = True
    avocat.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_ACTIVATION_PILOTE,
        acteur=admin_utilisateur,
        details={
            "avocat_id": str(avocat.pk),
            "barreau": avocat.barreau,
            "duree_jours": _duree_pilote_jours(),
            "palier_offert": _palier_pilote(),
            "palier_avant": palier_avant,
            "frais_entree": 0,
            "date_fin": convention.date_fin.isoformat(),
        },
    )

    return {
        "statut": "ACTIF",
        "date_activation": convention.date_activation.isoformat(),
        "date_fin": convention.date_fin.isoformat(),
        "palier": avocat.palier,
        "frais_entree": 0,
    }


def statut_pilote(avocat):
    """Statut du pilote derive des dates de la convention :
    'actif', 'expire' ou 'aucun'."""
    convention = _convention(avocat)
    if convention is None or convention.date_activation is None:
        return "aucun"
    if convention.date_fin and timezone.now() >= convention.date_fin:
        return "expire"
    return "actif"


def _expirer_pilote(avocat, convention):
    """Expire le pilote sans debit : palier 2 en pause (retour au
    palier d'avant le pilote), donnees conservees."""
    avocat.est_pilote = False
    if convention.palier_avant_pilote is not None:
        avocat.palier = convention.palier_avant_pilote
    else:
        avocat.palier = 1
    avocat.save()
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_EXPIRATION_PILOTE,
        acteur=None,
        details={
            "avocat_id": str(avocat.pk),
            "debit_effectue": 0,
            "donnees_conservees": True,
        },
    )


@transaction.atomic
def traiter_cycle_pilotes(maintenant=None):
    """Traite les pilotes actifs (appele par la tache planifiee) :
    rappels aux jours 23, 27 et 29, expiration au jour 30 sans
    aucun debit automatique. Chaque rappel cree une vraie
    notification avant de marquer le jour comme envoye. Renvoie
    les compteurs."""
    if maintenant is None:
        maintenant = timezone.now()
    from comptes.models import Avocat

    compteurs = {"j23": 0, "j27": 0, "j29": 0, "expires": 0}
    pilotes = Avocat.objects.filter(est_pilote=True).select_related(
        "convention_pilote", "utilisateur"
    )
    for avocat in pilotes:
        convention = _convention(avocat)
        if (
            convention is None
            or convention.date_activation is None
            or convention.date_fin is None
        ):
            continue
        if maintenant >= convention.date_fin:
            _expirer_pilote(avocat, convention)
            compteurs["expires"] += 1
            continue
        jours_ecoules = (
            maintenant - convention.date_activation
        ).days
        envoyes = list(convention.rappels_envoyes or [])
        duree = _duree_pilote_jours()
        for jour in JOURS_RAPPELS_PILOTE:
            cle = f"j{jour}"
            if jours_ecoules >= jour and cle not in envoyes:
                restants = duree - jour
                _notifier(
                    avocat.utilisateur,
                    f"Rappel : votre pilote Mizane se termine "
                    f"dans {restants} jour"
                    f"{'s' if restants > 1 else ''}. Pensez a "
                    f"choisir votre abonnement, sans obligation.",
                )
                envoyes.append(cle)
                compteurs[cle] += 1
        if envoyes != (convention.rappels_envoyes or []):
            convention.rappels_envoyes = envoyes
            convention.save(
                update_fields=["rappels_envoyes", "modifie_le"]
            )
    return compteurs
