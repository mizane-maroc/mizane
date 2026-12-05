"""Paiements marocains sans carte (lot 5, section 4.13) : especes
chez un agent (code MZN-), Mobile Money, carte CMI et bon prepaye.

Regles appliquees :
- les montants viennent de settings.MIZANE_TARIFS, jamais en dur ;
- un paiement active l'abonnement, il ne change JAMAIS le role de
  l'utilisateur (ni promotion avocat en payant, ni retrogradation,
  ni perte du role admin) ; pour une formule pro, le palier de
  l'avocat est mis a jour, avec verification du profil ;
- un seul abonnement actif par utilisateur ;
- frais d'entree 999 DH convertis en credit sur le premier
  trimestre, 0 DH sur l'annuel, pendant le pilote et a l'ex-pilote
  qui continue apres son mois gratuit (ConventionPilote.date_activation
  renseignee) ;
- code especes valable 7 jours, collision geree par nouvel essai ;
- confirmation : reference agregateur obligatoire et non vide,
  journalisee comme manuelle et non verifiee. La verification
  reelle aupres de l'agregateur (webhook) viendra apres la
  creation de la societe et l'affiliation CMI : elle n'est pas
  simulee ici.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from communs.constantes import (
    ABONNEMENT_ACTIF,
    ABONNEMENT_EN_ATTENTE,
    MOYEN_BON_PREPAYE,
    MOYEN_ESPECES,
    MOYENS_PAIEMENT,
    PAIEMENT_CONFIRME,
    PAIEMENT_ECHOUE,
    PAIEMENT_EN_ATTENTE,
    ROLE_ADMIN,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from journal.models import JournalHorodate, Notification
from paiements.models import Abonnement, BonPrepaye, Paiement
from paiements.services_rappels import (
    cle_echeance_rappel_j3,
    executer_rappel_j3,
)
from paiements.services_sms import passerelle_sms_configuree
from paiements.services_whatsapp import passerelle_whatsapp_configuree

DUREE_VALIDITE_CODE_ESPECES_JOURS = 7
DELAI_RAPPEL_J3_JOURS = 3
ESSAIS_CODE_ESPECES_MAX = 5


def _a_deja_eu_pilote(utilisateur):
    """Vrai si l'utilisateur a un profil avocat avec une convention
    pilote deja activee (date_activation renseignee)."""
    profil = getattr(utilisateur, "profil_avocat", None)
    if profil is None:
        return False
    try:
        convention = profil.convention_pilote
    except AttributeError:
        return False
    return convention is not None and convention.date_activation is not None


def _calculer_frais_entree(utilisateur, type_abonnement):
    """Frais d'entree 999 DH convertis en credit, sauf formule
    citoyen (0 DH), formule annuelle (0 DH), pilote et ex-pilote
    qui continue apres son pilote (0 DH)."""
    abonnement = Abonnement(type_abonnement=type_abonnement)
    if not abonnement.est_pro:
        return 0
    if type_abonnement.endswith("_annuel"):
        return 0
    if _a_deja_eu_pilote(utilisateur):
        return 0
    tarifs = getattr(settings, "MIZANE_TARIFS", {})
    return tarifs.get("frais_entree_avocat_ttc_dh", 999)


def _calculer_credit_frais_entree(montant, frais_entree, type_abonnement):
    """Convertit les frais d'entree en credit du premier trimestre.

    Le paiement initial paie les frais d'entree, puis le credit reduit
    l'abonnement du premier trimestre. Pour une formule mensuelle, le
    credit restant est conserve pour les mois suivants du trimestre.
    """
    from decimal import Decimal

    montant = Decimal(str(montant))
    frais_entree = Decimal(str(frais_entree))
    credit = frais_entree
    if type_abonnement.endswith("_mensuel"):
        credit_applique = min(credit, montant)
        total_initial = frais_entree + (montant - credit_applique)
        credit_restant = credit - credit_applique
        total_premier_trimestre = (montant * 3) + frais_entree - credit
    else:
        total_initial = frais_entree + max(montant - credit, Decimal("0"))
        credit_restant = Decimal("0")
        total_premier_trimestre = total_initial
    return {
        "credit": credit,
        "credit_restant": credit_restant,
        "total_initial": total_initial,
        "total_premier_trimestre": total_premier_trimestre,
    }


def _generer_code_especes_unique():
    """Code MZN- suivi de 8 caracteres hexadecimaux en majuscules.
    En cas de collision (tres improbable), nouvel essai."""
    for _ in range(ESSAIS_CODE_ESPECES_MAX):
        code = f"MZN-{secrets.token_hex(4).upper()}"
        if not Paiement.objects.filter(
            code_reference_agent=code
        ).exists():
            return code
    raise RuntimeError(
        "Impossible de generer un code especes unique."
    )


def _verifier_eligibilite_formule(utilisateur, type_abonnement):
    """Une formule pro exige un compte avocat avec un profil dont
    le justificatif de barreau est verifie. Une formule citoyen
    exige un compte citoyen. Un administrateur ne souscrit pas."""
    if utilisateur.role == ROLE_ADMIN:
        return "Les administrateurs ne souscrivent pas d'abonnement."
    abonnement = Abonnement(type_abonnement=type_abonnement)
    if abonnement.est_pro:
        if utilisateur.role != ROLE_AVOCAT:
            return "Cette formule est reservee aux avocats."
        profil = getattr(utilisateur, "profil_avocat", None)
        if profil is None:
            return "Profil avocat introuvable."
        if not profil.justificatif_barreau_verifie:
            return "Justificatif d'inscription au barreau non verifie."
        return None
    if utilisateur.role != ROLE_CITOYEN:
        return "Cette formule est reservee aux citoyens."
    return None


def _abonnement_actif_existant(utilisateur):
    """Abonnement actif existant de l'utilisateur, ou None."""
    for abonnement in Abonnement.objects.filter(
        utilisateur=utilisateur, statut=ABONNEMENT_ACTIF
    ):
        if abonnement.est_actif:
            return abonnement
    return None


@transaction.atomic
def initier_paiement(utilisateur, type_abonnement, moyen, via_bon=False):
    """Cree un abonnement en attente et son paiement. Ne cree rien
    si l'utilisateur a deja un abonnement actif, ou deja un paiement
    en attente pour la meme formule. Le bon prepaye passe par
    utiliser_bon_prepaye, pas par cet appel direct."""
    types_valides = [t for t, _ in Abonnement.TYPES]
    if type_abonnement not in types_valides:
        return {"statut": "ERREUR", "message": "Formule inconnue."}
    moyens_valides = [m for m, _ in MOYENS_PAIEMENT]
    if moyen not in moyens_valides:
        return {"statut": "ERREUR", "message": "Moyen de paiement inconnu."}
    if moyen == MOYEN_BON_PREPAYE and not via_bon:
        return {
            "statut": "ERREUR",
            "message": "Un bon prepaye s'utilise par l'endpoint dedie.",
        }

    erreur = _verifier_eligibilite_formule(utilisateur, type_abonnement)
    if erreur is not None:
        return {"statut": "ERREUR", "message": erreur}

    if _abonnement_actif_existant(utilisateur) is not None:
        return {
            "statut": "ERREUR",
            "message": "Un abonnement actif existe deja.",
        }
    if Abonnement.objects.filter(
        utilisateur=utilisateur,
        type_abonnement=type_abonnement,
        statut=ABONNEMENT_EN_ATTENTE,
    ).exists():
        return {
            "statut": "ERREUR",
            "message": "Un paiement est deja en attente pour "
            "cette formule.",
        }

    montant = Abonnement(type_abonnement=type_abonnement).montant_reference()
    if montant is None:
        return {
            "statut": "ERREUR",
            "message": "Tarif non configure pour cette formule.",
        }
    frais_entree = _calculer_frais_entree(utilisateur, type_abonnement)
    credit = _calculer_credit_frais_entree(
        montant, frais_entree, type_abonnement
    )
    total = credit["total_initial"]

    abonnement = Abonnement.objects.create(
        utilisateur=utilisateur,
        type_abonnement=type_abonnement,
        montant=montant,
        frais_entree=frais_entree,
        credit_frais_entree=credit["credit"],
        credit_frais_entree_restant=credit["credit_restant"],
        statut=ABONNEMENT_EN_ATTENTE,
    )

    code_reference = None
    expiration_code = None
    if moyen == MOYEN_ESPECES:
        code_reference = _generer_code_especes_unique()
        expiration_code = timezone.now() + timedelta(
            days=DUREE_VALIDITE_CODE_ESPECES_JOURS
        )

    try:
        paiement = Paiement.objects.create(
            utilisateur=utilisateur,
            abonnement=abonnement,
            montant=total,
            moyen=moyen,
            code_reference_agent=code_reference,
            date_expiration_code=expiration_code,
            statut=PAIEMENT_EN_ATTENTE,
        )
    except IntegrityError:
        if moyen != MOYEN_ESPECES:
            raise
        code_reference = _generer_code_especes_unique()
        paiement = Paiement.objects.create(
            utilisateur=utilisateur,
            abonnement=abonnement,
            montant=total,
            moyen=moyen,
            code_reference_agent=code_reference,
            date_expiration_code=expiration_code,
            statut=PAIEMENT_EN_ATTENTE,
        )

    return {
        "statut": "EN_ATTENTE",
        "paiement_id": paiement.id,
        "abonnement_id": abonnement.id,
        "montant_total_dh": float(total),
        "frais_entree_dh": float(frais_entree),
        "credit_frais_entree_dh": float(credit["credit"]),
        "credit_frais_entree_restant_dh": float(credit["credit_restant"]),
        "total_premier_trimestre_dh": float(credit["total_premier_trimestre"]),
        "code_reference_agent": code_reference,
        "date_expiration_code": expiration_code.isoformat()
        if expiration_code
        else None,
    }


@transaction.atomic
def confirmer_paiement(paiement, reference_aggregateur, confirme_par=None):
    """Confirme un paiement et active l'abonnement. La reference
    agregateur est obligatoire et non vide ; elle est journalisee
    comme confirmation manuelle non verifiee, en attendant le
    webhook agregateur (apres la societe). Le role de l'utilisateur
    n'est jamais modifie ; pour une formule pro, seul le palier de
    l'avocat est mis a jour."""
    if paiement.statut == PAIEMENT_CONFIRME:
        return {
            "statut": "DEJA_CONFIRME",
            "abonnement_id": paiement.abonnement.id
            if paiement.abonnement
            else None,
        }
    if not reference_aggregateur or not str(reference_aggregateur).strip():
        return {
            "statut": "ERREUR",
            "message": "La reference agregateur est obligatoire.",
        }
    if paiement.abonnement is None:
        return {
            "statut": "ERREUR",
            "message": "Paiement sans abonnement.",
        }

    maintenant = timezone.now()
    if (
        paiement.date_expiration_code
        and maintenant > paiement.date_expiration_code
    ):
        paiement.statut = PAIEMENT_ECHOUE
        paiement.save()
        return {
            "statut": "CODE_EXPIRE",
            "message": "Ce code de paiement en especes a expire. "
            "Veuillez generer un nouveau code.",
        }

    paiement.statut = PAIEMENT_CONFIRME
    paiement.reference_transaction = str(reference_aggregateur).strip()
    paiement.confirme_le = maintenant
    paiement.save()

    abonnement = paiement.abonnement
    abonnement.statut = ABONNEMENT_ACTIF
    abonnement.date_debut = maintenant.date()
    abonnement.date_fin = maintenant.date() + timedelta(
        days=abonnement.duree_jours()
    )
    abonnement.save()

    if abonnement.est_pro:
        profil = getattr(paiement.utilisateur, "profil_avocat", None)
        if profil is not None:
            profil.palier = abonnement.palier_formule()
            profil.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_PAIEMENT,
        acteur=confirme_par or paiement.utilisateur,
        details={
            "paiement_id": paiement.id,
            "moyen": paiement.moyen,
            "montant_dh": float(paiement.montant),
            "formule": abonnement.type_abonnement,
            "date_fin": abonnement.date_fin.isoformat(),
            "verification": "manuelle_non_verifiee",
            "reference_aggregateur": paiement.reference_transaction,
        },
        paiement=paiement,
    )

    return {
        "statut": "ACTIF",
        "abonnement_id": abonnement.id,
        "date_fin": abonnement.date_fin.isoformat(),
    }


@transaction.atomic
def utiliser_bon_prepaye(utilisateur, code_secret):
    """Active la formule cible d'un bon prepaye, une seule fois.
    Le bon n'est marque utilise que si le paiement aboutit."""
    try:
        bon = BonPrepaye.objects.select_for_update().get(
            code_secret=code_secret.strip().upper()
        )
    except BonPrepaye.DoesNotExist:
        return {"statut": "ERREUR", "message": "Code prepaye invalide."}
    if bon.est_utilise:
        return {
            "statut": "REFUSE",
            "message": "Ce bon prepaye a deja ete utilise.",
        }

    init = initier_paiement(
        utilisateur, bon.formule_cible, MOYEN_BON_PREPAYE, via_bon=True
    )
    if init["statut"] != "EN_ATTENTE":
        return init

    bon.est_utilise = True
    bon.utilise_par = utilisateur
    bon.date_utilisation = timezone.now()
    bon.save()

    paiement = Paiement.objects.get(id=init["paiement_id"])
    return confirmer_paiement(
        paiement, reference_aggregateur=f"BON:{bon.code_secret}"
    )


def envoyer_rappels_j3_especes():
    """Rappel 3 jours avant expiration pour les abonnements payes
    en especes (critere 4.13.6). Chaque rappel passe par
    l'executeur P1.6 : WhatsApp d'abord, SMS en secours, puis la
    vraie notification dans l'application. Les passerelles sont
    abstraites pour l'instant : leurs echecs sont traces FAILED
    et n'empechent pas la notification plateforme. Le drapeau
    passe a vrai seulement apres la creation de cette
    notification. Aucun doublon au deuxieme passage. Retourne le
    nombre de rappels envoyes."""
    from datetime import date as date_classe

    date_cible = date_classe.today() + timedelta(
        days=DELAI_RAPPEL_J3_JOURS
    )
    envoyes = 0
    paiements = (
        Paiement.objects.filter(
            moyen=MOYEN_ESPECES,
            statut=PAIEMENT_CONFIRME,
            abonnement__statut=ABONNEMENT_ACTIF,
            abonnement__date_fin=date_cible,
            abonnement__rappel_j3_especes_envoye=False,
        )
        .select_related("abonnement", "utilisateur")
        .order_by("id")
    )
    for paiement in paiements:
        abonnement = paiement.abonnement
        message = (
            "Votre abonnement Mizane expire dans 3 jours. "
            "Renouvelez-le pour garder l'acces, ou genere un "
            "nouveau code especes chez un agent."
        )

        def creer_notification(paiement=paiement, message=message):
            Notification.objects.create(
                utilisateur=paiement.utilisateur,
                type_notification=Notification.TYPE_DELAI,
                canal=Notification.CANAL_APPLICATION,
                contenu=message,
            )

        resultat = executer_rappel_j3(
            abonnement,
            cle_echeance_rappel_j3(abonnement),
            message,
            passerelle_whatsapp_configuree(),
            passerelle_sms_configuree(),
            notif_plateforme=creer_notification,
        )
        if resultat["notification_plateforme_creee"]:
            abonnement.rappel_j3_especes_envoye = True
            abonnement.save(
                update_fields=["rappel_j3_especes_envoye"]
            )
            envoyes += 1
    return envoyes
