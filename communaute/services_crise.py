"""Service deterministe du Mode crise (paquet 4, MVP).

Trois etapes fixes a partir des fiches SOS verifiees
(communaute.donnees_sos) : choix de la situation dans la liste
fermee, « Ce qu'il ne faut pas faire maintenant » ancre sur le
texte officiel, preuves a conserver avec depot direct au coffre
et passerelles vers le dossier structure ou F8. Zero IA
generative, zero conseil personnalise, zero promesse : les mots
« garanti » et « remboursé » sont absents des libelles (test a
l'appui). La transmission F8 reste un acte separe, avec avocat
choisi et consentement explicite.

Integration du 21 novembre 2026 : livraison de dev3 corrigee
contre le code reel (persistance du code_situation choisi,
evenement de journal dedie au lieu de l'evenement de generation
de bundle).
"""
from typing import Any

from django.core.exceptions import ValidationError
from django.utils.text import get_valid_filename

from coffre.constantes import (
    NOMBRE_MAX_PIECES,
    chemin_prive,
    formats_acceptes,
    taille_max_octets,
)
from coffre.models import DepotCoffre
from communaute.donnees_sos import (
    AVERTISSEMENT_SOS,
    BANDEAU_NUMEROS_URGENCE,
    LANGUES_CRISE,
    lister_situations_crise,
    obtenir_situation_crise,
)
from communaute.models import SessionCrise
from comptes.models import Citoyen
from corpus.models import Domaine
from dossiers.models import Coffre, DossierF8, Piece
from journal.models import JournalHorodate


class ErreurSituationCrise(ValueError):
    """Levee lorsqu'une situation demandee n'existe pas dans la liste fixe."""


def obtenir_ou_reprendre_session_crise(
    *,
    utilisateur: Any,
    session_id: int | None = None,
    langue: str = "fr",
) -> SessionCrise:
    lang = langue if langue in LANGUES_CRISE else "fr"
    if session_id is not None:
        return SessionCrise.objects.get(pk=session_id, utilisateur=utilisateur)

    existante = (
        SessionCrise.objects.filter(
            utilisateur=utilisateur,
            statut=SessionCrise.STATUT_EN_COURS,
        )
        .order_by("-modifie_le")
        .first()
    )
    if existante is not None:
        if existante.langue != lang:
            existante.langue = lang
            existante.save(update_fields=["langue", "modifie_le"])
        return existante

    return SessionCrise.objects.create(
        utilisateur=utilisateur,
        langue=lang,
        etape=SessionCrise.ETAPE_1_SITUATION,
        statut=SessionCrise.STATUT_EN_COURS,
    )


def executer_etape_crise(
    *,
    utilisateur: Any,
    etape: int = SessionCrise.ETAPE_1_SITUATION,
    code_situation: str | None = None,
    langue: str = "fr",
    session_id: int | None = None,
    pieces_cochees: list[str] | None = None,
    dossier: DossierF8 | None = None,
) -> dict[str, Any]:
    """Execute l'une des 3 etapes deterministes du Mode crise."""
    lang = langue if langue in LANGUES_CRISE else "fr"
    session = obtenir_ou_reprendre_session_crise(
        utilisateur=utilisateur,
        session_id=session_id,
        langue=lang,
    )

    if pieces_cochees is not None:
        session.pieces_cochees = list(dict.fromkeys(pieces_cochees))
    if dossier is not None and session.dossier_id != dossier.pk:
        session.dossier = dossier

    situation_active: dict[str, Any] | None = None
    if code_situation:
        situation_active = obtenir_situation_crise(code_situation, langue=lang)
        if situation_active is None:
            raise ErreurSituationCrise(f"Situation SOS inconnue : {code_situation}")
        session.code_situation = code_situation
    elif session.code_situation:
        situation_active = obtenir_situation_crise(session.code_situation, langue=lang)

    if etape in {SessionCrise.ETAPE_2_INTERDITS, SessionCrise.ETAPE_3_PREUVES} and situation_active is None:
        raise ErreurSituationCrise(
            "Une situation fixe doit etre choisie avant d'acceder aux etapes 2 ou 3."
        )

    session.aller_a_etape(etape)
    session.save(update_fields=["pieces_cochees", "dossier", "code_situation", "modifie_le"])

    citoyen = Citoyen.objects.filter(utilisateur=utilisateur).first()
    coffre = (
        Coffre.objects.filter(citoyen=citoyen).first()
        if citoyen is not None
        else None
    )
    pieces_coffre = (
        list(
            Piece.objects.filter(coffre=coffre)
            .select_related("depot_coffre__domaine")
            .order_by("-date_depot")
            .values("id", "nom_fichier", "nature", "date_depot", "depot_coffre__domaine__slug")
        )
        if coffre is not None
        else []
    )

    return {
        "session_id": session.pk,
        "etape": session.etape,
        "langue": session.langue,
        "statut": session.statut,
        "bandeau_urgence": list(BANDEAU_NUMEROS_URGENCE),
        "avertissement": AVERTISSEMENT_SOS,
        "situations_disponibles": lister_situations_crise(langue=lang),
        "situation": situation_active,
        "interdits_maintenant": (
            list(situation_active["interdits"]) if situation_active else []
        ),
        "ancrage_officiel": (
            dict(situation_active["ancrage_officiel"]) if situation_active else {}
        ),
        "audio_darija": dict(situation_active["audio"]) if situation_active else {},
        "pieces_a_conserver": (
            list(situation_active["pieces_a_conserver"]) if situation_active else []
        ),
        "pieces_cochees": list(session.pieces_cochees or []),
        "coffre": {
            "disponible": coffre is not None,
            "coffre_id": coffre.pk if coffre is not None else None,
            "nombre_pieces": len(pieces_coffre),
            "pieces": pieces_coffre,
        },
        "passerelles": {
            "dossier_structure": {
                "disponible": True,
                "dossier_id": session.dossier_id,
            },
            "transmission_f8": {
                "disponible": session.dossier_id is not None,
                "acte_separe_requis": True,
                "commission_zero": True,
                "depot_mahakim": False,
            },
        },
    }


def deposer_preuve_crise_au_coffre(
    *,
    utilisateur: Any,
    fichier: Any,
    domaine: Domaine,
    nature: str = "",
    session_id: int | None = None,
) -> Piece:
    """Depose directement une preuve de l'etape 3 dans le coffre du citoyen.

    Meme discipline que la vue de depot du coffre : limites,
    formats acceptes, chemin prive, Piece source coffre et
    DepotCoffre pour le domaine choisi.
    """
    citoyen = Citoyen.objects.get(utilisateur=utilisateur)
    coffre, _ = Coffre.objects.get_or_create(
        citoyen=citoyen,
        defaults={"nom": "Coffre-fort"},
    )

    if coffre.pieces.count() >= NOMBRE_MAX_PIECES:
        raise ValidationError("Nombre maximal de pieces atteint dans le coffre.")

    if fichier.size > taille_max_octets():
        raise ValidationError("Fichier trop volumineux pour le coffre.")

    extension = (
        fichier.name.rsplit(".", 1)[-1].lower()
        if "." in (fichier.name or "")
        else ""
    )
    if extension not in formats_acceptes():
        raise ValidationError(f"Format de fichier non accepte : {extension}")

    nom_sain = get_valid_filename(fichier.name)
    piece = Piece(
        coffre=coffre,
        nom_fichier=fichier.name,
        nature=nature,
        source=Piece.SOURCE_COFFRE,
    )
    piece.fichier.save(chemin_prive(utilisateur.pk, nom_sain), fichier, save=False)
    piece.full_clean()
    piece.save()
    DepotCoffre.objects.create(piece=piece, domaine=domaine)

    if session_id is not None:
        session = SessionCrise.objects.filter(pk=session_id, utilisateur=utilisateur).first()
        if session is not None and session.etape < SessionCrise.ETAPE_3_PREUVES:
            session.aller_a_etape(SessionCrise.ETAPE_3_PREUVES)

    return piece


def rattacher_session_crise_a_dossier_f8(
    *,
    utilisateur: Any,
    session: SessionCrise,
    titre: str,
    faits_resumes: str,
    journaliser: bool = True,
) -> DossierF8:
    """Cree ou rattache un DossierF8 (sans transmettre automatiquement vers F8)."""
    citoyen = Citoyen.objects.get(utilisateur=utilisateur)
    if session.dossier is None:
        dossier = DossierF8.objects.create(
            citoyen=citoyen,
            titre=titre,
            faits_resumes=faits_resumes,
        )
        session.dossier = dossier
        session.save(update_fields=["dossier", "modifie_le"])
    else:
        dossier = session.dossier

    if journaliser:
        JournalHorodate.objects.create(
            evenement=JournalHorodate.EVENEMENT_SESSION_CRISE_DOSSIER,
            acteur=utilisateur,
            dossier=dossier,
            details={
                "source": "mode_crise_mvp",
                "code_situation": session.code_situation,
                "commission_zero": True,
            },
        )

    return dossier
