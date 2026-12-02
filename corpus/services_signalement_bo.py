"""Service de signalement d'un nouveau BO par les avocats pilotes (lot A, A3)."""

import json
from datetime import date

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from communs.constantes import ROLE_ADMIN, ROLE_AVOCAT
from corpus.models import Domaine
from corpus.services_veille import (
    bo_deja_connu,
    extraire_articles_bo_pdf,
    proposer_brouillons_bo,
    telecharger_bo_pdf,
)
from journal.models import JournalHorodate


def _est_avocat_pilote(utilisateur):
    """Verifie si l'utilisateur avocat possede un profil Avocat pilote actif."""
    profil = getattr(utilisateur, "profil_avocat", None) or getattr(
        utilisateur, "avocat", None
    )
    if profil is None:
        return False
    return bool(getattr(profil, "est_pilote", False))


def _verifier_peut_signaler_bo(utilisateur):
    """Autorise uniquement l'administrateur et les avocats pilotes."""
    if not getattr(utilisateur, "is_authenticated", False):
        raise PermissionDenied("Authentification requise.")
    role = getattr(utilisateur, "role", None)
    if role == ROLE_ADMIN:
        return
    if role == ROLE_AVOCAT and _est_avocat_pilote(utilisateur):
        return
    raise PermissionDenied(
        "Le signalement de BO est reserve a l'administrateur et aux avocats pilotes."
    )


def signaler_nouveau_bo(
    utilisateur,
    numero,
    annee,
    langue="ar",
    domaine_slug="",
    date_bo=None,
):
    """Traite le signalement d'un BO : doublon, journal, telechargement, extraction, diff et brouillons."""
    _verifier_peut_signaler_bo(utilisateur)

    numero_propre = str(numero or "").strip()
    if not numero_propre:
        raise ValueError("Le numero du BO est obligatoire.")
    annee_int = int(annee)
    langue_propre = (langue or "ar").strip().lower()
    if langue_propre not in ("ar", "fr"):
        raise ValueError("La langue du BO doit etre 'ar' ou 'fr'.")

    date_source = date_bo or timezone.localdate()
    if isinstance(date_source, str):
        date_source = date.fromisoformat(date_source)

    domaine = None
    slug_propre = (domaine_slug or "").strip()
    if slug_propre:
        domaine = Domaine.objects.filter(slug=slug_propre).first()
        if domaine is None:
            raise ValueError(f"Domaine introuvable : {slug_propre}.")

    deja_connu = bo_deja_connu(numero_propre)

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_SIGNALEMENT_BO,
        acteur=utilisateur,
        details={
            "signale_par_id": utilisateur.id,
            "signale_par_email": utilisateur.email,
            "horodatage": timezone.now().isoformat(),
            "bo_numero": numero_propre,
            "annee": annee_int,
            "langue": langue_propre,
            "doublon_detecte": deja_connu,
            "publication_automatique": False,
        },
    )

    if deja_connu:
        return {
            "statut": "DOUBLON",
            "doublon": True,
            "bo_numero": numero_propre,
            "annee": annee_int,
            "langue": langue_propre,
            "brouillons_crees": 0,
            "publication_automatique": False,
        }

    resultat_dl = telecharger_bo_pdf(
        bo_numero=numero_propre,
        bo_annee=annee_int,
        langue=langue_propre,
    )
    if resultat_dl.get("statut") == "ECHEC":
        return {
            "statut": "ECHEC_TELECHARGEMENT",
            "doublon": False,
            "bo_numero": numero_propre,
            "annee": annee_int,
            "langue": langue_propre,
            "brouillons_crees": 0,
            "erreurs": resultat_dl.get("erreurs") or [],
            "publication_automatique": False,
        }

    articles_extraits = extraire_articles_bo_pdf(resultat_dl.get("chemin"))
    resume_diff = proposer_brouillons_bo(
        domaine=domaine,
        bo_numero=numero_propre,
        bo_date=date_source,
        articles_nouveaux=articles_extraits,
    )

    brouillons = resume_diff.get("brouillons") or []
    for brouillon in brouillons:
        if brouillon.statut != "detecte":
            brouillon.statut = "detecte"
            brouillon.save(update_fields=["statut"])

    return {
        "statut": "BROUILLONS_CREES",
        "doublon": False,
        "bo_numero": numero_propre,
        "annee": annee_int,
        "langue": langue_propre,
        "brouillons_crees": len(brouillons),
        "ajoutes": resume_diff.get("ajoutes", 0),
        "modifies": resume_diff.get("modifies", 0),
        "abroges": resume_diff.get("abroges", 0),
        "publication_automatique": False,
    }


def formater_resume_signalement(resultat):
    """Retourne un resume texte sans tiret cadratin ni demi-cadratin."""
    return json.dumps(resultat, ensure_ascii=False)
