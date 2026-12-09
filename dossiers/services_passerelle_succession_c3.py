"""Passerelle calculateur successoral vers le cycle du Passeport (lot C, C3)."""

import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from communs.constantes import PALIER_2, PALIER_3, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Utilisateur
from dossiers.models import Passeport
from dossiers.services_succession import (
    ETIQUETTE_HYPOTHESE_SUCCESSION,
    calculer_succession_moudawana,
)

COMMISSION_TRANSMISSION_DH = 0


def _resoudre_profil_citoyen(utilisateur_ou_citoyen):
    """Retourne l'instance comptes.Citoyen associee a l'utilisateur ou au profil."""
    if isinstance(utilisateur_ou_citoyen, Citoyen):
        return utilisateur_ou_citoyen

    if utilisateur_ou_citoyen is None or not getattr(
        utilisateur_ou_citoyen, "is_authenticated", False
    ):
        raise PermissionDenied("Authentification du citoyen requise.")

    if getattr(utilisateur_ou_citoyen, "role", None) != ROLE_CITOYEN:
        raise PermissionDenied("Seul un compte citoyen peut preparer ce dossier.")

    profil = (
        getattr(utilisateur_ou_citoyen, "profil_citoyen", None)
        or getattr(utilisateur_ou_citoyen, "citoyen", None)
        or Citoyen.objects.filter(utilisateur=utilisateur_ou_citoyen).first()
    )
    if profil is None:
        raise ValidationError("Profil citoyen introuvable pour ce compte.")
    return profil


def _resoudre_profil_avocat(avocat_ou_utilisateur):
    """Retourne un profil comptes.Avocat de palier 2 ou 3, ou None.
    En acces ouvert, tout profil avocat est accepte, quel que soit
    son palier (decision Moulay 2026-12-08 : Gratuit = palier 3 le
    temps des tests)."""
    if avocat_ou_utilisateur is None:
        return None

    if isinstance(avocat_ou_utilisateur, Avocat):
        profil = avocat_ou_utilisateur
    elif isinstance(avocat_ou_utilisateur, Utilisateur):
        if getattr(avocat_ou_utilisateur, "role", None) != ROLE_AVOCAT:
            raise ValidationError(
                "Le destinataire selectionne doit etre un avocat."
            )
        profil = (
            getattr(avocat_ou_utilisateur, "profil_avocat", None)
            or getattr(avocat_ou_utilisateur, "avocat", None)
            or Avocat.objects.filter(
                utilisateur=avocat_ou_utilisateur
            ).first()
        )
    else:
        raise ValidationError("Destinataire avocat invalide.")

    if profil is None:
        raise ValidationError(
            "La transmission du Passeport est reservee aux avocats de palier 2 ou 3."
        )
    from django.conf import settings

    if getattr(settings, "MIZANE_ACCES_OUVERT", False):
        return profil
    if getattr(profil, "palier", None) not in (
        PALIER_2,
        PALIER_3,
    ):
        raise ValidationError(
            "La transmission du Passeport est reservee aux avocats de palier 2 ou 3."
        )
    return profil


def _construire_etiquette_theorique(calcul_successoral):
    """Conserve l'etiquette theorique du calculateur successoral."""
    etiquette = str(
        calcul_successoral.get("etiquette")
        or calcul_successoral.get("etiquette_theorique")
        or ETIQUETTE_HYPOTHESE_SUCCESSION
    ).strip()
    return etiquette or ETIQUETTE_HYPOTHESE_SUCCESSION


def _lire_mere_vivante(hypotheses):
    """Lit la cle canonique mere_vivante (avec repli lecture seule si besoin)."""
    if "mere_vivante" in hypotheses:
        return bool(hypotheses.get("mere_vivante", False))
    return bool(hypotheses.get("mere_vivant", False))


@transaction.atomic
def preparer_dossier_succession_passeport(
    citoyen,
    hypotheses_ou_calcul,
    avocat_cible=None,
    marquer_pret=False,
    transmettre_maintenant=False,
    inventaire_patrimoine=None,
    membres_famille=None,
):
    """Prepare ou met a jour un Passeport depuis le calculateur successoral.

    Refuse avant toute creation si un Passeport transmis existe deja pour ce citoyen.
    Reprend les memes hypotheses que le calcul affiche (dont mere_vivante), conserve
    l'etiquette theorique et applique la regle metier de commission zero.
    """
    profil_citoyen = _resoudre_profil_citoyen(citoyen)

    if Passeport.objects.filter(
        citoyen=profil_citoyen,
        statut=Passeport.STATUT_TRANSMIS,
    ).exists():
        raise ValidationError(
            "Ce Passeport est verrouille apres transmission."
        )

    if not isinstance(hypotheses_ou_calcul, dict) or not hypotheses_ou_calcul:
        raise ValidationError(
            "Les hypotheses ou le resultat du calculateur successoral sont requis."
        )

    if "hypotheses" in hypotheses_ou_calcul and isinstance(
        hypotheses_ou_calcul.get("hypotheses"), dict
    ):
        hypotheses_brutes = dict(hypotheses_ou_calcul["hypotheses"])
        hypotheses = dict(hypotheses_brutes)
        hypotheses["mere_vivante"] = _lire_mere_vivante(hypotheses_brutes)
        hypotheses.pop("mere_vivant", None)
        resultat_calcul = dict(hypotheses_ou_calcul)
        resultat_calcul["hypotheses"] = hypotheses
    elif "statut" in hypotheses_ou_calcul and "repartition" in hypotheses_ou_calcul:
        hypotheses_brutes = dict(hypotheses_ou_calcul.get("hypotheses") or {})
        hypotheses = dict(hypotheses_brutes)
        hypotheses["mere_vivante"] = _lire_mere_vivante(hypotheses_brutes)
        hypotheses.pop("mere_vivant", None)
        resultat_calcul = dict(hypotheses_ou_calcul)
        resultat_calcul["hypotheses"] = hypotheses
    else:
        mere_vivante_val = _lire_mere_vivante(hypotheses_ou_calcul)
        hypotheses = dict(hypotheses_ou_calcul)
        hypotheses["mere_vivante"] = mere_vivante_val
        hypotheses.pop("mere_vivant", None)
        resultat_calcul = calculer_succession_moudawana(
            epouse_survivante=bool(hypotheses.get("epouse_survivante", False)),
            pere_vivant=bool(hypotheses.get("pere_vivant", False)),
            mere_vivante=mere_vivante_val,
            nb_fils=hypotheses.get("nb_fils", 0),
            nb_filles=hypotheses.get("nb_filles", 0),
            cas_complexe_ou_incomplet=bool(
                hypotheses.get("cas_complexe_ou_incomplet", False)
            ),
        )
        resultat_calcul["hypotheses"] = hypotheses

    etiquette_theorique = _construire_etiquette_theorique(resultat_calcul)

    passeport = (
        Passeport.objects.filter(
            citoyen=profil_citoyen,
            statut__in=[Passeport.STATUT_BROUILLON, Passeport.STATUT_PRET],
        )
        .order_by("-id")
        .first()
    )

    situation_familiale = {
        "origine": "calculateur_successoral",
        "etiquette_theorique": etiquette_theorique,
        "hypotheses": hypotheses,
        "resultat_calcul": resultat_calcul,
        "commission": COMMISSION_TRANSMISSION_DH,
    }

    liste_membres = (
        list(membres_famille)
        if isinstance(membres_famille, list)
        else []
    )
    liste_patrimoine = (
        list(inventaire_patrimoine)
        if isinstance(inventaire_patrimoine, list)
        else []
    )
    texte_dossier = json.dumps(
        {
            "type": "preparation_succession_moudawana",
            "etiquette_theorique": etiquette_theorique,
            "hypotheses": hypotheses,
            "resultat_calcul": resultat_calcul,
            "commission": COMMISSION_TRANSMISSION_DH,
        },
        ensure_ascii=False,
    )

    if passeport is None:
        passeport = Passeport.objects.create(
            citoyen=profil_citoyen,
            situation_familiale=situation_familiale,
            membres_famille=liste_membres,
            inventaire_patrimoine=liste_patrimoine,
            dossier_prepare=texte_dossier,
            statut=Passeport.STATUT_BROUILLON,
        )
    else:
        passeport.situation_familiale = situation_familiale
        if membres_famille is not None:
            passeport.membres_famille = liste_membres
        if inventaire_patrimoine is not None:
            passeport.inventaire_patrimoine = liste_patrimoine
        passeport.dossier_prepare = texte_dossier
        passeport.save()

    if marquer_pret and passeport.statut == Passeport.STATUT_BROUILLON:
        passeport.statut = Passeport.STATUT_PRET
        passeport.save(update_fields=["statut", "modifie_le"])

    if transmettre_maintenant:
        profil_avocat = _resoudre_profil_avocat(avocat_cible)
        if profil_avocat is None:
            raise ValidationError(
                "Un avocat palier 2 ou 3 est requis pour transmettre le Passeport."
            )
        passeport.avocat = profil_avocat
        passeport.statut = Passeport.STATUT_TRANSMIS
        passeport.save(update_fields=["avocat", "statut", "modifie_le"])

    return passeport
