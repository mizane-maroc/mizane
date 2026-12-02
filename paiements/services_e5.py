"""Paiements especes E5 (Lot E) sur BonPrepaye et TraceRappelJ3.

Regles metier :
- Carte de paiement partageable : code de reference (`BonPrepaye.code_secret`),
  montant exact (`Decimal`), validite stricte de 7 jours a compter de
  `BonPrepaye.cree_le` ;
- Rappel J-3 avec renouvellement du code en 1 clic ;
- Si le code est expire (plus de 7 jours apres `cree_le` et non utilise),
  aucune prolongation silencieuse : l'ancien code est invalide (marque
  consomme/neutralise sans activation d'abonnement) et un nouveau
  `BonPrepaye` avec un nouveau `code_secret` est emis proprement.
"""
from datetime import timedelta
from decimal import Decimal
import secrets

from django.db import transaction
from django.utils import timezone

from paiements.models import BonPrepaye
from paiements.services_rappels import (
    cle_echeance_rappel_j3,
    executer_rappel_j3,
)

VALIDITE_CARTE_ESPECES_JOURS = 7


def _generer_code_bon_unique():
    """Genere un code secret de 16 caracteres hexadecimaux majuscules."""
    while True:
        code = f"MIZ-{secrets.token_hex(6).upper()}"
        if not BonPrepaye.objects.filter(code_secret=code).exists():
            return code


def est_bon_especes_expire(bon, maintenant=None):
    """Vrai si le bon n'a pas ete utilise et depasse 7 jours depuis cree_le."""
    if bon.est_utilise:
        return False
    maintenant = maintenant or timezone.now()
    limite = bon.cree_le + timedelta(days=VALIDITE_CARTE_ESPECES_JOURS)
    return maintenant > limite


def emettre_carte_paiement_especes_e5(formule_cible, montant_exact, maintenant=None):
    """Cree un BonPrepaye et retourne la carte de paiement partageable."""
    montant = Decimal(str(montant_exact))
    if montant <= Decimal("0"):
        raise ValueError("Le montant exact doit etre strictement positif.")

    bon = BonPrepaye.objects.create(
        code_secret=_generer_code_bon_unique(),
        formule_cible=formule_cible,
    )
    ref_temps = maintenant or bon.cree_le
    valide_jusqu_au = ref_temps + timedelta(days=VALIDITE_CARTE_ESPECES_JOURS)

    return {
        "bon_id": bon.id,
        "code_reference": bon.code_secret,
        "formule_cible": bon.formule_cible,
        "montant_exact": f"{montant:.2f}",
        "devise": "MAD",
        "valide_jusqu_au": valide_jusqu_au.isoformat(),
        "validite_jours": VALIDITE_CARTE_ESPECES_JOURS,
    }


@transaction.atomic
def utiliser_carte_paiement_especes_e5(code_reference, utilisateur, maintenant=None):
    """Consomme un BonPrepaye non expire pour un utilisateur."""
    maintenant = maintenant or timezone.now()
    bon = (
        BonPrepaye.objects.select_for_update()
        .filter(code_secret=code_reference)
        .first()
    )
    if bon is None:
        raise ValueError("Code de paiement introuvable.")
    if bon.est_utilise:
        raise ValueError("Ce code a deja ete utilise ou neutralise.")
    if est_bon_especes_expire(bon, maintenant=maintenant):
        raise ValueError(
            "Ce code a expire (validite 7 jours depassee) : "
            "generez un nouveau code."
        )

    bon.est_utilise = True
    bon.utilise_par = utilisateur
    bon.date_utilisation = maintenant
    bon.save(update_fields=["est_utilise", "utilise_par", "date_utilisation"])
    return bon


@transaction.atomic
def renouveler_code_especes_e5(
    ancien_code_reference,
    montant_exact,
    maintenant=None,
):
    """Renouvellement en 1 clic (ou reprise propre apres expiration)."""
    maintenant = maintenant or timezone.now()
    ancien_bon = (
        BonPrepaye.objects.select_for_update()
        .filter(code_secret=ancien_code_reference)
        .first()
    )
    if ancien_bon is None:
        raise ValueError("Ancien code de paiement introuvable.")
    if ancien_bon.est_utilise and ancien_bon.utilise_par_id is not None:
        raise ValueError(
            "Un code deja encaisse par un utilisateur ne peut pas etre renouvele."
        )

    etait_expire = est_bon_especes_expire(ancien_bon, maintenant=maintenant)

    if not ancien_bon.est_utilise:
        ancien_bon.est_utilise = True
        ancien_bon.utilise_par = None
        ancien_bon.date_utilisation = maintenant
        ancien_bon.save(
            update_fields=["est_utilise", "utilise_par", "date_utilisation"]
        )

    nouvelle_carte = emettre_carte_paiement_especes_e5(
        formule_cible=ancien_bon.formule_cible,
        montant_exact=montant_exact,
        maintenant=maintenant,
    )
    nouvelle_carte["ancien_code_neutralise"] = ancien_bon.code_secret
    nouvelle_carte["reprise_apres_expiration"] = etait_expire
    return nouvelle_carte


def executer_rappel_j3_avec_renouvellement_e5(
    abonnement,
    ancien_code_reference,
    montant_exact,
    message,
    passerelle_whatsapp,
    passerelle_sms,
    notif_plateforme=None,
    maintenant=None,
):
    """Execute le rappel J-3 via services_rappels.executer_rappel_j3."""
    carte_renouvellement = renouveler_code_especes_e5(
        ancien_code_reference=ancien_code_reference,
        montant_exact=montant_exact,
        maintenant=maintenant,
    )
    cle = cle_echeance_rappel_j3(abonnement)
    resultat_rappel = executer_rappel_j3(
        abonnement=abonnement,
        cle_echeance=cle,
        message=message,
        passerelle_whatsapp=passerelle_whatsapp,
        passerelle_sms=passerelle_sms,
        notif_plateforme=notif_plateforme,
    )
    return {
        "rappel": resultat_rappel,
        "carte_renouvellement": carte_renouvellement,
    }
