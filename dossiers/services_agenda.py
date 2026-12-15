"""Agenda avocat : delais et audiences (etape 1 du rattrapage
des 47 items, conception du 9 decembre 2026).

L agenda assemble les echeances existantes sans table propre :
limites d acceptation F8, alertes de delai F4, prochaines dates
Mahakim saisies a la main, rendez-vous confirmes. Les dates
candidates confirmees passent par l alerte de delai liee, jamais
en double. Aucune logique de couleur dupliquee : couleur_delai,
delai_restant_texte et AlerteDelai.calculer_niveau font foi.

Ce n est pas un logiciel de gestion de cabinet : ni clients hors
Mizane, ni collaborateurs, ni temps passe, ni facturation.
L identite du citoyen reste masquee avant acceptation.
"""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from alertes.services import (
    COULEUR_DEPASSEE,
    COULEUR_NORMALE,
    COULEUR_ORANGE,
    couleur_delai,
    delai_restant_texte,
)
from communs.constantes import DOSSIER_ACCEPTE, DOSSIER_NOUVEAU
from comptes.models import nettoyer_texte_simple
from dossiers.models import (
    AlerteDelai,
    DossierF8,
    RendezVous,
    SuiviMahakimManuel,
)
from dossiers.services_cockpit_avocat_f3 import _rang_urgence
from journal.models import Notification

# Seuils de rappel d agenda, en heures avant l echeance :
# 7 jours, 48 heures, 24 heures (conception 1.4).
SEUILS_RAPPEL_HEURES = [168, 48, 24]


def acces_agenda(avocat):
    """Regle de palier de l agenda. En acces ouvert, tout avocat
    connecte voit l agenda. Hors acces ouvert, paliers 2 et 3
    seulement : le palier 1 voit l explication, jamais un agenda
    vide trompeur."""
    if avocat is None:
        return False
    if getattr(settings, "MIZANE_ACCES_OUVERT", False):
        return True
    return avocat.palier in (2, 3)


def _ligne(
    type_echeance,
    libelle,
    date_limite,
    couleur,
    maintenant,
    dossier=None,
    detail="",
    identifiant=None,
):
    return {
        "type": type_echeance,
        "libelle": libelle,
        "detail": detail,
        "date_limite": date_limite,
        "couleur": couleur,
        "rang_urgence": _rang_urgence(couleur),
        "delai_restant": delai_restant_texte(
            date_limite, maintenant=maintenant
        ),
        "dossier_id": dossier.pk if dossier else None,
        "dossier_titre": dossier.titre if dossier else "",
        "identifiant": identifiant,
        "urgente": couleur in ("rouge", COULEUR_DEPASSEE),
    }


def construire_agenda_avocat(avocat, maintenant=None):
    """Liste unique des echeances de l avocat, triee par urgence
    puis par date. Chaque ligne est une lecture d une source
    existante, aucune echeance inventee."""
    maintenant = maintenant or timezone.now()
    lignes = []

    # Source 1 : limites d acceptation F8, identite masquee tant
    # que le dossier n est pas accepte.
    dossiers = DossierF8.objects.filter(
        avocat=avocat,
        statut__in=(DOSSIER_NOUVEAU, DOSSIER_ACCEPTE),
        date_limite_acceptation__isnull=False,
    ).select_related("citoyen")
    for dossier in dossiers:
        if dossier.statut == DOSSIER_ACCEPTE:
            detail = nettoyer_texte_simple(
                dossier.citoyen.nom_complet
            )
        else:
            detail = "Identite masquee avant acceptation"
        lignes.append(
            _ligne(
                "acceptation_f8",
                f"Limite d acceptation : {dossier.titre}",
                dossier.date_limite_acceptation,
                couleur_delai(
                    dossier.date_limite_acceptation,
                    maintenant=maintenant,
                ),
                maintenant,
                dossier=dossier,
                detail=detail,
                identifiant=dossier.pk,
            )
        )

    # Source 2 : alertes de delai F4 actives. Une date candidate
    # confirmee apparait ici via son alerte liee, jamais en
    # double.
    alertes = AlerteDelai.objects.filter(
        avocat=avocat, statut=AlerteDelai.STATUT_ACTIVE
    ).select_related("dossier")
    for alerte in alertes:
        couleur = couleur_delai(
            alerte.date_limite, maintenant=maintenant
        )
        if couleur != COULEUR_DEPASSEE:
            niveau = alerte.calculer_niveau()
            couleur = {
                AlerteDelai.NIVEAU_ROUGE: "rouge",
                AlerteDelai.NIVEAU_ORANGE: COULEUR_ORANGE,
                AlerteDelai.NIVEAU_NORMAL: COULEUR_NORMALE,
            }[niveau]
        lignes.append(
            _ligne(
                "delai",
                alerte.libelle,
                alerte.date_limite,
                couleur,
                maintenant,
                dossier=alerte.dossier,
                detail=alerte.affaire_libelle,
                identifiant=alerte.pk,
            )
        )

    # Source 3 : prochaines dates Mahakim saisies a la main,
    # futures seulement.
    suivis = SuiviMahakimManuel.objects.filter(
        avocat=avocat,
        prochaine_date__isnull=False,
        prochaine_date__gte=maintenant.date(),
    ).select_related("dossier")
    for suivi in suivis:
        moment = timezone.make_aware(
            datetime.combine(suivi.prochaine_date, time(9, 0))
        )
        libelle = f"Audience / prochaine date : {suivi.statut_saisi}"
        if suivi.reference_mahakim:
            libelle += f" ({suivi.reference_mahakim})"
        lignes.append(
            _ligne(
                "mahakim",
                libelle,
                moment,
                couleur_delai(moment, maintenant=maintenant),
                maintenant,
                dossier=suivi.dossier,
                detail=suivi.note,
                identifiant=suivi.pk,
            )
        )

    # Source 4 : rendez-vous confirmes seulement. Un creneau
    # seulement propose reste sur la page du dossier.
    rendez_vous = RendezVous.objects.filter(
        dossier__avocat=avocat,
        dossier__statut=DOSSIER_ACCEPTE,
        statut=RendezVous.STATUT_CONFIRME,
    ).select_related("dossier", "dossier__citoyen")
    for rdv in rendez_vous:
        couleur = couleur_delai(
            rdv.date_heure, maintenant=maintenant
        )
        if couleur == "rouge":
            couleur = COULEUR_ORANGE
        lignes.append(
            _ligne(
                "rendez_vous",
                f"Rendez-vous : {rdv.dossier.titre}",
                rdv.date_heure,
                couleur,
                maintenant,
                dossier=rdv.dossier,
                detail=(
                    f"{nettoyer_texte_simple(rdv.dossier.citoyen.nom_complet)}"
                    f" : {rdv.get_mode_display()}"
                ),
                identifiant=rdv.pk,
            )
        )

    lignes.sort(
        key=lambda ligne: (
            ligne["rang_urgence"],
            ligne["date_limite"],
            ligne["identifiant"] or 0,
        )
    )
    return {
        "lignes": lignes,
        "total": len(lignes),
        "urgentes": sum(1 for ligne in lignes if ligne["urgente"]),
    }


def _parties_dossier(dossier):
    """Utilisateurs des deux parties du dossier, citoyen et
    avocat destinataire si transmis."""
    parties = [dossier.citoyen.utilisateur_id]
    if dossier.avocat_id:
        parties.append(dossier.avocat.utilisateur_id)
    return parties


@transaction.atomic
def proposer_rendez_vous(dossier, propose_par, date_heure, mode, note=""):
    """Propose un creneau sur un dossier transmis. Le citoyen
    peut proposer a la transmission ou apres acceptation,
    l avocat aussi. Aucun rendez-vous sans dossier."""
    if propose_par.pk not in _parties_dossier(dossier):
        return {
            "statut": "ERREUR",
            "message": "Seules les parties du dossier peuvent "
            "proposer un rendez-vous.",
        }
    if not dossier.avocat_id:
        return {
            "statut": "ERREUR",
            "message": "Le dossier doit etre transmis a un "
            "avocat avant tout rendez-vous.",
        }
    if mode not in dict(RendezVous.MODES):
        return {
            "statut": "ERREUR",
            "message": "Mode de rendez-vous inconnu.",
        }
    if date_heure is None:
        return {
            "statut": "ERREUR",
            "message": "La date et l heure sont obligatoires.",
        }
    if timezone.is_naive(date_heure):
        date_heure = timezone.make_aware(date_heure)
    if date_heure <= timezone.now():
        return {
            "statut": "ERREUR",
            "message": "Le rendez-vous doit être dans le futur.",
        }
    rdv = RendezVous.objects.create(
        dossier=dossier,
        propose_par=propose_par,
        date_heure=date_heure,
        mode=mode,
        note=(note or "").strip(),
        statut=RendezVous.STATUT_PROPOSE,
    )
    return {
        "statut": "PROPOSE",
        "rendez_vous_id": str(rdv.pk),
        "message": "Creneau propose.",
    }


@transaction.atomic
def confirmer_rendez_vous(rendez_vous, utilisateur):
    """Confirme un creneau propose. L avocat confirme la
    proposition du citoyen, le citoyen confirme celle de
    l avocat. Un seul rendez-vous confirme par dossier : les
    autres propositions du dossier sont annulees."""
    dossier = rendez_vous.dossier
    if utilisateur.pk not in _parties_dossier(dossier):
        return {
            "statut": "ERREUR",
            "message": "Seules les parties du dossier peuvent "
            "confirmer ce rendez-vous.",
        }
    if rendez_vous.propose_par_id == utilisateur.pk:
        return {
            "statut": "ERREUR",
            "message": "L autre partie doit confirmer ce "
            "creneau.",
        }
    if dossier.statut != DOSSIER_ACCEPTE:
        # Regle d or : aucun contact et aucune identite visible
        # avant acceptation. La proposition peut attendre, la
        # confirmation vient apres la prise en charge.
        return {
            "statut": "ERREUR",
            "message": "Le rendez-vous se confirme après "
            "acceptation du dossier.",
        }
    if rendez_vous.statut != RendezVous.STATUT_PROPOSE:
        return {
            "statut": "ERREUR",
            "message": "Ce creneau n est plus en attente de "
            "confirmation.",
        }
    RendezVous.objects.filter(
        dossier=dossier,
        statut__in=(
            RendezVous.STATUT_PROPOSE,
            RendezVous.STATUT_CONFIRME,
        ),
    ).exclude(pk=rendez_vous.pk).update(
        statut=RendezVous.STATUT_ANNULE
    )
    rendez_vous.statut = RendezVous.STATUT_CONFIRME
    rendez_vous.save(update_fields=["statut", "modifie_le"])
    return {
        "statut": "CONFIRME",
        "rendez_vous_id": str(rendez_vous.pk),
        "message": "Rendez-vous confirme.",
    }


@transaction.atomic
def annuler_rendez_vous(rendez_vous, utilisateur):
    """Annule un rendez-vous : il disparait de l agenda et reste
    dans l historique du dossier."""
    if utilisateur.pk not in _parties_dossier(rendez_vous.dossier):
        return {
            "statut": "ERREUR",
            "message": "Seules les parties du dossier peuvent "
            "annuler ce rendez-vous.",
        }
    if rendez_vous.statut in (
        RendezVous.STATUT_ANNULE,
        RendezVous.STATUT_TERMINE,
    ):
        return {
            "statut": "ERREUR",
            "message": "Ce rendez-vous est deja clos.",
        }
    rendez_vous.statut = RendezVous.STATUT_ANNULE
    rendez_vous.save(update_fields=["statut", "modifie_le"])
    return {
        "statut": "ANNULE",
        "rendez_vous_id": str(rendez_vous.pk),
        "message": "Rendez-vous annule.",
    }


def rendez_vous_dossier(dossier):
    """Historique des rendez-vous du dossier, recents d abord,
    avec le rendez-vous confirme courant."""
    tous = list(
        dossier.rendez_vous.select_related("propose_par").order_by(
            "-date_heure", "-id"
        )
    )
    confirme = next(
        (
            rdv
            for rdv in tous
            if rdv.statut == RendezVous.STATUT_CONFIRME
        ),
        None,
    )
    proposes = [
        rdv
        for rdv in tous
        if rdv.statut == RendezVous.STATUT_PROPOSE
    ]
    return {
        "confirme": confirme,
        "proposes": proposes,
        "historique": tous,
    }


def mes_rendez_vous_citoyen(citoyen):
    """Rendez-vous confirmes du citoyen, lecture seule, avec le
    nom de l avocat. Le citoyen ne voit que les siens."""
    return list(
        RendezVous.objects.filter(
            dossier__citoyen=citoyen,
            statut=RendezVous.STATUT_CONFIRME,
        )
        .select_related("dossier", "dossier__avocat")
        .order_by("date_heure", "id")
    )


def _notifier_delai(utilisateur, contenu):
    return Notification.objects.create(
        utilisateur=utilisateur,
        type_notification=Notification.TYPE_DELAI,
        canal=Notification.CANAL_APPLICATION,
        contenu=contenu,
    )


@transaction.atomic
def envoyer_rappels_agenda(avocat, maintenant=None):
    """Rappels 7 jours, 48 h et 24 h avant chaque echeance
    d agenda (alerte F4, prochaine date Mahakim, rendez-vous
    confirme), une seule fois par seuil, par notification de
    type delai dans l application. Jamais de SMS pour un
    rendez-vous, jamais de courriel de rappel en v1.

    L anti-doublon des alertes et des suivis passe par la
    notification elle-meme : un seuil deja notifie pour la meme
    echeance n est pas renotifie. Pour les rendez-vous, les
    seuils envoyes sont marques sur le rendez-vous.
    Retourne le nombre de rappels crees.
    """
    maintenant = maintenant or timezone.now()
    crees = 0

    def seuil_atteint(date_limite):
        restant = date_limite - maintenant
        if restant < timedelta(0):
            return None
        for seuil in sorted(SEUILS_RAPPEL_HEURES):
            if restant <= timedelta(hours=seuil):
                return seuil
        return None

    def deja_notifie(contenu):
        return Notification.objects.filter(
            utilisateur=avocat.utilisateur,
            type_notification=Notification.TYPE_DELAI,
            contenu=contenu,
        ).exists()

    alertes = AlerteDelai.objects.filter(
        avocat=avocat, statut=AlerteDelai.STATUT_ACTIVE
    ).select_related("dossier")
    for alerte in alertes:
        seuil = seuil_atteint(alerte.date_limite)
        if seuil is None:
            continue
        titre = alerte.dossier.titre if alerte.dossier else ""
        contenu = (
            f"Rappel delai ({seuil} h) : {alerte.libelle}, "
            f"echeance le "
            f"{alerte.date_limite.strftime('%d/%m/%Y a %H:%M')}"
            + (f", dossier {titre}" if titre else "")
        )
        if not deja_notifie(contenu):
            _notifier_delai(avocat.utilisateur, contenu)
            crees += 1

    suivis = SuiviMahakimManuel.objects.filter(
        avocat=avocat, prochaine_date__isnull=False
    ).select_related("dossier")
    for suivi in suivis:
        moment = timezone.make_aware(
            datetime.combine(suivi.prochaine_date, time(9, 0))
        )
        seuil = seuil_atteint(moment)
        if seuil is None:
            continue
        contenu = (
            f"Rappel delai ({seuil} h) : prochaine date "
            f"Mahakim {suivi.statut_saisi}, echeance le "
            f"{moment.strftime('%d/%m/%Y a %H:%M')}, "
            f"dossier {suivi.dossier.titre}"
        )
        if not deja_notifie(contenu):
            _notifier_delai(avocat.utilisateur, contenu)
            crees += 1

    rendez_vous = RendezVous.objects.filter(
        dossier__avocat=avocat,
        dossier__statut=DOSSIER_ACCEPTE,
        statut=RendezVous.STATUT_CONFIRME,
    ).select_related("dossier", "dossier__citoyen")
    for rdv in rendez_vous:
        seuil = seuil_atteint(rdv.date_heure)
        if seuil is None or seuil in (rdv.rappels_envoyes or []):
            continue
        contenu = (
            f"Rappel delai ({seuil} h) : rendez-vous "
            f"{rdv.dossier.titre}, echeance le "
            f"{rdv.date_heure.strftime('%d/%m/%Y a %H:%M')}, "
            f"dossier {rdv.dossier.titre}"
        )
        _notifier_delai(avocat.utilisateur, contenu)
        rdv.rappels_envoyes = list(rdv.rappels_envoyes or []) + [
            seuil
        ]
        rdv.save(update_fields=["rappels_envoyes", "modifie_le"])
        crees += 1

    return crees


def traiter_rappels_agenda_tous(maintenant=None):
    """Rappels d agenda de tous les avocats ayant une echeance
    proche, pour la tache planifiee horaire. Sans ce branchement,
    un avocat qui n ouvre pas son agenda ne recevrait aucun
    rappel 7 jours, 48 h ou 24 h. Retourne le total cree."""
    from comptes.models import Avocat

    maintenant = maintenant or timezone.now()
    horizon = maintenant + timedelta(days=7)
    avocat_ids = set(
        AlerteDelai.objects.filter(
            statut=AlerteDelai.STATUT_ACTIVE,
            date_limite__gte=maintenant,
            date_limite__lte=horizon,
            avocat__isnull=False,
        ).values_list("avocat_id", flat=True)
    )
    avocat_ids.update(
        SuiviMahakimManuel.objects.filter(
            prochaine_date__isnull=False,
            prochaine_date__gte=maintenant.date(),
            prochaine_date__lte=horizon.date(),
        ).values_list("avocat_id", flat=True)
    )
    avocat_ids.update(
        RendezVous.objects.filter(
            statut=RendezVous.STATUT_CONFIRME,
            date_heure__gte=maintenant,
            date_heure__lte=horizon,
        ).values_list("dossier__avocat_id", flat=True)
    )
    total = 0
    for avocat in Avocat.objects.filter(
        pk__in=[pk for pk in avocat_ids if pk]
    ).select_related("utilisateur"):
        total += envoyer_rappels_agenda(avocat, maintenant)
    return total
