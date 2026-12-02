"""Point H1 (Lot H) : preparation structuree de la succession dans le
Passeport (avant ouverture).

S'appuie uniquement sur les champs reels de `dossiers.models.Passeport`,
`dossiers.services_passeport`, `dossiers.services_succession` et
`dossiers.services_passerelle_succession_c3`, sans creer de nouveau
modele ni inventer de regles ou delais juridiques.
"""
import json

from django.core.exceptions import ValidationError
from django.db import transaction

from dossiers.models import Passeport
from dossiers.services_passerelle_succession_c3 import (
    COMMISSION_TRANSMISSION_DH,
    _resoudre_profil_citoyen,
)
from dossiers.services_succession import (
    ETIQUETTE_HYPOTHESE_SUCCESSION,
    calculer_succession_moudawana,
)

RAPPEL_VALIDATION_AVOCAT_OU_ADOUL = (
    "Preparation avant ouverture uniquement : faites verifier et "
    "valider ces elements par un avocat ou un adoul avant toute "
    "demarche."
)


def _passeport_actif_ou_verrouille(profil_citoyen):
    """Retourne le Passeport le plus recent du citoyen, ou None."""
    return (
        Passeport.objects.filter(citoyen=profil_citoyen)
        .order_by("-id")
        .first()
    )


def construire_checklist_justificatifs_h1(
    inventaire_patrimoine=None,
    membres_famille=None,
    contrats=None,
):
    """Construit une checklist structuree de justificatifs par bien,
    membre de la famille et contrat, sans inventer de regle legale."""
    biens = (
        list(inventaire_patrimoine)
        if isinstance(inventaire_patrimoine, list)
        else []
    )
    membres = (
        list(membres_famille)
        if isinstance(membres_famille, list)
        else []
    )
    liste_contrats = (
        list(contrats)
        if isinstance(contrats, list)
        else []
    )

    par_bien = []
    for index, bien in enumerate(biens, start=1):
        if isinstance(bien, dict):
            reference = (
                bien.get("reference")
                or bien.get("designation")
                or bien.get("titre")
                or f"Bien #{index}"
            )
            justificatifs = list(bien.get("justificatifs") or [])
        else:
            reference = str(bien)
            justificatifs = []
        par_bien.append(
            {
                "ordre": index,
                "bien": reference,
                "justificatifs": justificatifs,
            }
        )

    par_membre = []
    for index, membre in enumerate(membres, start=1):
        if isinstance(membre, dict):
            identifiant = (
                membre.get("nom_complet")
                or membre.get("nom")
                or membre.get("lien")
                or f"Membre #{index}"
            )
            lien = membre.get("lien", "")
            justificatifs = list(membre.get("justificatifs") or [])
        else:
            identifiant = str(membre)
            lien = ""
            justificatifs = []
        par_membre.append(
            {
                "ordre": index,
                "membre": identifiant,
                "lien": lien,
                "justificatifs": justificatifs,
            }
        )

    par_contrat = []
    for index, contrat in enumerate(liste_contrats, start=1):
        if isinstance(contrat, dict):
            intitule = (
                contrat.get("intitule")
                or contrat.get("reference")
                or f"Contrat #{index}"
            )
            justificatifs = list(contrat.get("justificatifs") or [])
        else:
            intitule = str(contrat)
            justificatifs = []
        par_contrat.append(
            {
                "ordre": index,
                "contrat": intitule,
                "justificatifs": justificatifs,
            }
        )

    return {
        "par_bien": par_bien,
        "par_membre": par_membre,
        "par_contrat": par_contrat,
    }


@transaction.atomic
def preparer_succession_passeport_h1(
    citoyen,
    inventaire_patrimoine=None,
    membres_famille=None,
    personne_confiance_nom="",
    personne_confiance_contact="",
    contrats=None,
    hypotheses_succession=None,
    coffre=None,
    marquer_pret=False,
):
    """Prepare de maniere structuree la succession dans le Passeport
    (avant ouverture), en conservant le cycle BROUILLON / PRET / TRANSMIS.

    Leve ValidationError si le Passeport du citoyen est deja TRANSMIS
    (verrouillage conserve).
    """
    profil_citoyen = _resoudre_profil_citoyen(citoyen)
    passeport = _passeport_actif_ou_verrouille(profil_citoyen)

    if passeport is not None and passeport.statut == Passeport.STATUT_TRANSMIS:
        raise ValidationError(
            "Ce Passeport est verrouille apres transmission."
        )

    if passeport is None:
        passeport = Passeport.objects.create(citoyen=profil_citoyen)

    if inventaire_patrimoine is not None:
        passeport.inventaire_patrimoine = list(inventaire_patrimoine)
    if membres_famille is not None:
        passeport.membres_famille = list(membres_famille)
    if personne_confiance_nom:
        passeport.personne_confiance_nom = personne_confiance_nom.strip()
    if personne_confiance_contact:
        passeport.personne_confiance_contact = (
            personne_confiance_contact.strip()
        )
    if coffre is not None:
        passeport.coffre = coffre

    checklist = construire_checklist_justificatifs_h1(
        inventaire_patrimoine=passeport.inventaire_patrimoine,
        membres_famille=passeport.membres_famille,
        contrats=contrats,
    )

    calcul_theorique = None
    if isinstance(hypotheses_succession, dict) and hypotheses_succession:
        calcul_theorique = calculer_succession_moudawana(
            epouse_survivante=bool(
                hypotheses_succession.get("epouse_survivante", False)
            ),
            pere_vivant=bool(
                hypotheses_succession.get("pere_vivant", False)
            ),
            mere_vivante=bool(
                hypotheses_succession.get("mere_vivante", False)
            ),
            nb_fils=hypotheses_succession.get("nb_fils", 0),
            nb_filles=hypotheses_succession.get("nb_filles", 0),
            cas_complexe_ou_incomplet=bool(
                hypotheses_succession.get(
                    "cas_complexe_ou_incomplet", False
                )
            ),
        )

    situation = dict(passeport.situation_familiale or {})
    situation["preparation_succession_h1"] = {
        "statut_preparation": "avant_ouverture",
        "etiquette_theorique": ETIQUETTE_HYPOTHESE_SUCCESSION,
        "validation_requise": RAPPEL_VALIDATION_AVOCAT_OU_ADOUL,
        "commission": COMMISSION_TRANSMISSION_DH,
        "checklist_justificatifs": checklist,
        "hypotheses_succession": hypotheses_succession or {},
        "calcul_theorique": calcul_theorique,
    }
    passeport.situation_familiale = situation
    passeport.dossier_prepare = json.dumps(
        situation["preparation_succession_h1"],
        ensure_ascii=False,
    )

    if marquer_pret:
        if (
            not passeport.personne_confiance_nom
            or not passeport.inventaire_patrimoine
        ):
            raise ValidationError(
                "Personne de confiance et inventaire du patrimoine "
                "requis avant de passer le Passeport a Pret."
            )
        passeport.statut = Passeport.STATUT_PRET
    elif passeport.statut != Passeport.STATUT_PRET:
        passeport.statut = Passeport.STATUT_BROUILLON

    passeport.save()
    return {
        "passeport": passeport,
        "statut": passeport.statut,
        "checklist_justificatifs": checklist,
        "etiquette_theorique": ETIQUETTE_HYPOTHESE_SUCCESSION,
        "rappel_validation": RAPPEL_VALIDATION_AVOCAT_OU_ADOUL,
        "calcul_theorique": calcul_theorique,
    }
