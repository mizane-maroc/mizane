"""Service deterministe du Pack Audience et Mahakim en 1 clic (lot F, F4)."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from communs.constantes import DOSSIER_ACCEPTE, ROLE_AVOCAT
from dossiers.models import DossierF8, Piece
from dossiers.pdf_bundle import generer_bundle_pdf, obtenir_liste_pieces_ordonnee
from dossiers.services_coherence_prescription import (
    analyser_coherence_dossier,
    construire_fiche_preparation_audience,
)
from dossiers.services_preparation_f8 import construire_indicateur_preparation_f8
from journal.models import JournalHorodate
from parcours.models import VerificationF10

MENTION_PACK_AUDIENCE_F4 = (
    "Preparation du pack audience : verifiez chaque piece du bordereau et "
    "les points de controle F10 restants avant toute demarche."
)


def _peut_generer_bundle_f4(utilisateur, dossier):
    """Verifie les conditions d'acces a la generation du bundle PDF du dossier."""
    if utilisateur is None or not getattr(utilisateur, "is_authenticated", False):
        return False, "Authentification requise."
    profil_avocat = getattr(utilisateur, "profil_avocat", None)
    if (
        getattr(utilisateur, "role", None) != ROLE_AVOCAT
        or profil_avocat is None
        or profil_avocat.palier not in (2, 3)
    ):
        return False, "Fonctionnalite reservee aux avocats des paliers 2 et 3."
    if dossier.avocat_id != profil_avocat.id:
        return False, "Seul l'avocat destinataire peut generer le bundle PDF."
    if dossier.statut != DOSSIER_ACCEPTE:
        return False, "Le dossier doit etre accepte avant generation du bundle PDF."
    if dossier.compteur_expire:
        return False, "Le compteur de 72 heures est expire."
    return True, None


def _collecter_points_controle_f10(dossier, verifications_f10=None, langue="fr"):
    """Collecte les points de controle F10 restants (points_a_controler) sans conclusion."""
    if verifications_f10 is not None:
        liste_verifs = list(verifications_f10)
    else:
        liste_verifs = list(
            VerificationF10.objects.filter(utilisateur=dossier.citoyen.utilisateur)
            .select_related("question")
            .order_by("-cree_le")
        )

    points_restants = []
    for verif in liste_verifs:
        if not isinstance(verif, VerificationF10):
            continue
        for pt in verif.points_a_controler(langue=langue):
            points_restants.append(
                {
                    "verification_id": verif.id,
                    "question_id": verif.question_id,
                    "cle": pt.get("cle"),
                    "libelle": pt.get("libelle") or pt.get("titre") or str(pt.get("cle")),
                }
            )
    return points_restants


@transaction.atomic
def construire_pack_audience_f4(
    dossier,
    utilisateur=None,
    verifications_f10=None,
    langue="fr",
    inclure_bundle_pdf=True,
    journaliser=True,
):
    """Assemble en 1 clic le Pack Audience : bordereau F3, points F10 et bundle PDF."""
    if not isinstance(dossier, DossierF8):
        raise ValidationError("Un DossierF8 existant est requis.")

    liste_ordonnee = obtenir_liste_pieces_ordonnee(dossier)
    pieces_f3 = [
        {
            "numero": item["numero"],
            "nom": item["nom"],
            "source": item["source"],
            "date_depot": item["date_depot"],
            "est_checklist_f3": item["piece_obj"].source == Piece.SOURCE_CHECK_LIST_F3,
        }
        for item in liste_ordonnee
    ]
    nb_pieces_f3 = sum(1 for p in pieces_f3 if p["est_checklist_f3"])

    points_f10 = _collecter_points_controle_f10(
        dossier=dossier,
        verifications_f10=verifications_f10,
        langue=langue,
    )

    bundle_bytes = None
    bordereau_bundle = []
    bundle_genere = False
    raison_bundle_non_genere = None

    if inclure_bundle_pdf:
        autorise, motif = _peut_generer_bundle_f4(utilisateur, dossier)
        if not autorise:
            if utilisateur is not None and getattr(utilisateur, "role", None) == ROLE_AVOCAT:
                raise PermissionDenied(motif)
            raison_bundle_non_genere = motif
        else:
            bundle_bytes, bordereau_bundle = generer_bundle_pdf(dossier)
            bundle_genere = True
            if journaliser:
                JournalHorodate.objects.create(
                    evenement=JournalHorodate.EVENEMENT_GENERATION_BUNDLE,
                    acteur=utilisateur,
                    dossier=dossier,
                    details={
                        "dossier_id": dossier.id,
                        "total_pieces": len(bordereau_bundle),
                        "origine": "pack_audience_f4",
                    },
                )

    resultat = {
        "dossier_id": dossier.id,
        "titre": dossier.titre,
        "mention": MENTION_PACK_AUDIENCE_F4,
        "checklist_f3": {
            "total_pieces_bordereau": len(pieces_f3),
            "total_pieces_checklist_f3": nb_pieces_f3,
            "pieces": pieces_f3,
        },
        "points_a_controler_f10": points_f10,
        "indicateur_preparation_f8": construire_indicateur_preparation_f8(dossier),
        "alertes_coherence": analyser_coherence_dossier(dossier),
        "bundle_pdf": {
            "genere": bundle_genere,
            "octets": bundle_bytes,
            "bordereau": bordereau_bundle,
            "raison_non_generation": raison_bundle_non_genere,
        },
        "depot_automatique_mahakim": False,
    }
    resultat["fiche_preparation_audience"] = construire_fiche_preparation_audience(
        dossier, pack=resultat
    )
    return resultat
