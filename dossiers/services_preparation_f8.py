"""Indicateur factuel de preparation d'un dossier F8.

L'indicateur montre les pieces, les dates, l'urgence et le prochain
pas. Il ne calcule aucun score de solvabilite. Le budget apparait
seulement si le citoyen l'a declare. L'accord de provision apparait
seulement s'il est explicite.
"""

from django.utils import timezone

from dossiers.models import AlerteDelai
from dossiers.pdf_bundle import obtenir_liste_pieces_ordonnee
from dossiers.services_coherence_prescription import (
    analyser_coherence_dossier,
    extraire_dates_citees,
)

MENTION_PREPARATION_F8 = (
    "Indicateur de preparation seulement : aucun score de solvabilite, "
    "aucune promesse de resultat. Le budget est affiche seulement si "
    "le citoyen le declare. Une provision exige un accord explicite."
)


def _pieces_manquantes(coherence):
    manquantes = []
    for alerte in coherence["alertes"]:
        if alerte["categorie"] in {
            "piece_manquante",
            "piece_attendue_a_verifier",
            "piece_a_verifier",
        }:
            manquantes.append(alerte["detail"])
    return manquantes


def _urgence(dossier, coherence):
    categories = {item["categorie"] for item in coherence["alertes"]}
    if coherence["critiques"] or "echeance_critique" in categories:
        return "critique"
    if "echeance_f8" in categories:
        return "proche"
    if categories:
        return "a_verifier"
    return "normale"


def _prochain_pas(coherence, pieces_manquantes, urgence):
    categories = {item["categorie"] for item in coherence["alertes"]}
    if urgence == "critique":
        return "Traiter l'echeance critique avant toute autre etape."
    if pieces_manquantes:
        return "Demander les pieces manquantes ou noter pourquoi elles ne peuvent pas etre fournies."
    if "date_cle_manquante" in categories or "contradiction_chronologique" in categories:
        return "Confirmer les dates cles avec le client et les pieces qui les prouvent."
    if "texte_applicable_a_verifier" in categories:
        return "Verifier les textes applicables au Bulletin officiel."
    return "Relire le dossier, puis accepter, refuser ou demander une precision."


def construire_indicateur_preparation_f8(dossier, maintenant=None):
    reference = maintenant or timezone.now()
    coherence = analyser_coherence_dossier(dossier, maintenant=reference)
    pieces = obtenir_liste_pieces_ordonnee(dossier)
    pieces_presentes = [
        {
            "numero": item["numero"],
            "nom": item["piece_obj"].nom_fichier,
            "source": item["piece_obj"].source,
        }
        for item in pieces
    ]
    pieces_manquantes = _pieces_manquantes(coherence)
    dates_cles = [item.isoformat() for item in extraire_dates_citees(dossier.faits_resumes)]
    alertes_delai = list(
        AlerteDelai.objects.filter(
            dossier=dossier, statut=AlerteDelai.STATUT_ACTIVE
        ).order_by("date_limite", "id")
    )
    for alerte in alertes_delai:
        dates_cles.append(alerte.date_limite.date().isoformat())
    if dossier.date_limite_acceptation:
        dates_cles.append(dossier.date_limite_acceptation.date().isoformat())
    urgence = _urgence(dossier, coherence)
    budget = None
    if dossier.budget_declare_mad is not None:
        budget = {
            "declare_par_citoyen": True,
            "montant_mad": format(dossier.budget_declare_mad, ".2f"),
        }
    provision = None
    if dossier.accord_provision_explicite:
        provision = {
            "accord_explicite": True,
            "date_accord": dossier.date_accord_provision.isoformat()
            if dossier.date_accord_provision
            else None,
            "mizane_detient_argent": False,
        }
    return {
        "mention": MENTION_PREPARATION_F8,
        "pieces_presentes": pieces_presentes,
        "pieces_presentes_total": len(pieces_presentes),
        "pieces_manquantes": pieces_manquantes,
        "pieces_manquantes_total": len(pieces_manquantes),
        "dates_cles": sorted(set(dates_cles)),
        "urgence": urgence,
        "prochain_pas": _prochain_pas(coherence, pieces_manquantes, urgence),
        "budget": budget,
        "provision": provision,
        "score_solvabilite": None,
    }
