"""Moteur de diagnostic unifie (paquet 2).

Orchestre le parcours citoyen unique : orientation par l'arbre E1,
questions fermees du corpus, contenu de parcours, calculateurs
branches quand ils s'appliquent (delais dates, frais B1, succession)
avec leur source affichee, jauge Pret a Plaider, resume des pieces
et passerelle F8. Aucune reponse generee, aucune prediction : tout
vient des services deterministes existants. La session de diagnostic
(SessionDiagnostic) rend le parcours reprenable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone as dt_timezone
from typing import Any

from alertes.services import calculer_date_limite, couleur_delai
from coffre.models import DepotCoffre
from comptes.models import Citoyen
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from corpus.services_frais_procedure import (
    _article_bo_verifie,
    simuler_frais_procedure,
)
from dossiers.models import DossierF8, Piece
from dossiers.services_e2 import calculer_jauge_pret_a_plaider_e2
from dossiers.services_succession import (
    ETIQUETTE_HYPOTHESE_SUCCESSION,
    calculer_succession_moudawana,
)
from moteur.arbre_domaines_e1 import domaine_couvert_e1
from moteur.models import SessionDiagnostic, obtenir_ou_reprendre_session
from moteur.services_e1 import qualifier_par_arbre_e1
from parcours.services import contenu_parcours


@dataclass
class DiagnosticUnifieResultat:
    statut_qualification: str
    session_id: int | None = None
    reponses: dict[str, Any] = field(default_factory=dict)
    questions_resolues: list[Any] = field(default_factory=list)
    question_active: QuestionVerifiee | None = None
    domaine_slug: str | None = None
    domaine_couvert: bool = False
    question_numero: int | str | None = None
    parcours: dict[str, Any] = field(default_factory=dict)
    echeances: list[dict[str, Any]] = field(default_factory=list)
    frais_procedure: dict[str, Any] = field(default_factory=dict)
    articles_bo_verifies: list[ArticleBO] = field(default_factory=list)
    jauge_e2: Any = None
    succession: dict[str, Any] | None = None
    pieces_resume: dict[str, Any] = field(default_factory=dict)
    passerelle_f8: dict[str, Any] = field(default_factory=dict)
    mentions_legales: list[str] = field(default_factory=list)
    brut_qualification: dict[str, Any] = field(default_factory=dict)


def _vers_datetime_utc(valeur: date | datetime) -> datetime:
    if isinstance(valeur, datetime):
        if valeur.tzinfo is None:
            return valeur.replace(tzinfo=dt_timezone.utc)
        return valeur.astimezone(dt_timezone.utc)
    return datetime.combine(valeur, time.min, tzinfo=dt_timezone.utc)


def _resoudre_question_active(
    question_entree: QuestionVerifiee | None,
    questions_resolues: list[Any],
) -> QuestionVerifiee | None:
    if question_entree is not None:
        return question_entree
    if not questions_resolues:
        return None
    premiere = questions_resolues[0]
    if isinstance(premiere, QuestionVerifiee):
        return premiere
    if isinstance(premiere, dict):
        if isinstance(premiere.get("question"), QuestionVerifiee):
            return premiere["question"]
        q_id = premiere.get("question_id") or premiere.get("id")
        if q_id is not None:
            return QuestionVerifiee.objects.filter(pk=q_id).first()
    return None


def _construire_echeances(
    date_depart: date | None,
    delais_jours: list[tuple[str, int]],
) -> list[dict[str, Any]]:
    if date_depart is None:
        return []

    maintenant_utc = datetime.now(dt_timezone.utc)
    echeances: list[dict[str, Any]] = []

    for libelle, duree_jours in delais_jours:
        calculee, retenue, reporte, mention = calculer_date_limite(
            date_depart, duree_jours
        )
        dt_retenue = _vers_datetime_utc(retenue)
        echeances.append(
            {
                "libelle": libelle,
                "calculee": calculee,
                "retenue": retenue,
                "reporte": reporte,
                "mention": mention,
                "couleur": couleur_delai(dt_retenue, maintenant_utc),
            }
        )

    return echeances


def _articles_bo_depuis_etapes(
    question: QuestionVerifiee | None,
    etapes_config: list[dict[str, Any]] | None,
) -> list[ArticleBO]:
    articles_par_pk: dict[Any, ArticleBO] = {}

    if question is not None and hasattr(question, "articles"):
        for art in question.articles.all():
            articles_par_pk[art.pk] = art

    for etape in etapes_config or []:
        ref_bo = etape.get("reference_bo") if isinstance(etape, dict) else None
        if isinstance(ref_bo, dict):
            art = _article_bo_verifie(ref_bo)
            if art is not None:
                articles_par_pk[art.pk] = art

    return list(articles_par_pk.values())


def _resume_pieces_et_coffre(
    dossier: DossierF8 | None,
    domaine: Domaine | None,
) -> dict[str, Any]:
    if dossier is None:
        depots_domaine = (
            DepotCoffre.objects.filter(domaine=domaine).count()
            if domaine is not None
            else 0
        )
        return {
            "total_dossier": 0,
            "par_coffre": {},
            "par_source": {},
            "depots_coffre_domaine": depots_domaine,
        }

    pieces_dossier = Piece.objects.filter(dossier=dossier)
    par_coffre: dict[str, int] = {}
    par_source: dict[str, int] = {}

    for piece in pieces_dossier:
        cle_coffre = (
            str(piece.coffre_id)
            if getattr(piece, "coffre_id", None) is not None
            else "sans_coffre"
        )
        par_coffre[cle_coffre] = par_coffre.get(cle_coffre, 0) + 1

        cle_source = getattr(piece, "source", None) or "non_precisee"
        par_source[cle_source] = par_source.get(cle_source, 0) + 1

    depots_coffre_count = (
        DepotCoffre.objects.filter(piece__dossier=dossier).distinct().count()
    )

    return {
        "total_dossier": pieces_dossier.count(),
        "par_coffre": par_coffre,
        "par_source": par_source,
        "depots_coffre_dossier": depots_coffre_count,
    }


def construire_passerelle_f8(
    *,
    dossier: DossierF8 | None,
    citoyen: Citoyen | None = None,
    avocat: Any = None,
    consentement_explicite: bool = False,
) -> dict[str, Any]:
    """Etat de la passerelle F8 : prerequis seulement. La transmission
    elle-meme reste un acte separe de l'utilisateur, via
    dossiers.services_f8.transmettre_dossier_f8, jamais un effet de
    bord du diagnostic."""
    pret = bool(
        dossier is not None
        and avocat is not None
        and isinstance(citoyen, Citoyen)
        and consentement_explicite
    )
    return {
        "disponible": dossier is not None,
        "pret_pour_transmission": pret,
        "prerequis": {
            "dossier_present": dossier is not None,
            "avocat_selectionne": avocat is not None,
            "citoyen_valide": isinstance(citoyen, Citoyen),
            "consentement_explicite": bool(consentement_explicite),
        },
    }


def executer_diagnostic_unifie(
    *,
    reponses: dict[str, Any] | None = None,
    nouvelles_reponses: dict[str, Any] | None = None,
    utilisateur: Any = None,
    citoyen: Citoyen | None = None,
    session_id: int | None = None,
    persister_session: bool = False,
    langue: str = "fr",
    texte_repli: str | None = None,
    question: QuestionVerifiee | None = None,
    domaine: Domaine | None = None,
    date_depart: date | None = None,
    delais_jours: list[tuple[str, int]] | None = None,
    etapes_config: list[dict[str, Any]] | None = None,
    dossier: DossierF8 | None = None,
    donnees_succession: dict[str, Any] | None = None,
    avocat_f8: Any = None,
    consentement_f8: bool = False,
) -> DiagnosticUnifieResultat:
    citoyen_valide: Citoyen | None = (
        citoyen if isinstance(citoyen, Citoyen) else None
    )
    utilisateur_session = (
        utilisateur
        if utilisateur is not None
        else (citoyen_valide.utilisateur if citoyen_valide is not None else None)
    )

    session: SessionDiagnostic | None = None
    reponses_actives: dict[str, Any] = dict(reponses or {})

    if persister_session and utilisateur_session is not None:
        session = obtenir_ou_reprendre_session(
            utilisateur=utilisateur_session,
            session_id=session_id,
            domaine=domaine or (question.domaine if question is not None else None),
            question=question,
            dossier=dossier,
            langue=langue,
        )
        base_session = dict(session.reponses or {})
        base_session.update(reponses_actives)
        if nouvelles_reponses:
            base_session.update(nouvelles_reponses)
        session.fusionner_reponses(base_session)
        reponses_actives = dict(session.reponses or {})
    elif nouvelles_reponses:
        reponses_actives.update(nouvelles_reponses)

    qualification = qualifier_par_arbre_e1(
        reponses_actives,
        langue=langue,
        texte_repli=texte_repli,
        utilisateur=utilisateur_session,
    )
    statut_qualif = qualification.get("statut", "en_cours")
    questions_resolues = list(qualification.get("questions") or [])

    question_active = _resoudre_question_active(question, questions_resolues)
    domaine_obj = domaine or (
        question_active.domaine if question_active is not None else None
    )

    if session is not None:
        nouveau_statut = (
            SessionDiagnostic.STATUT_ORIENTE
            if statut_qualif == "oriente"
            else SessionDiagnostic.STATUT_EN_COURS
        )
        session.rattacher_orientation(
            question=question_active,
            domaine=domaine_obj,
            statut=nouveau_statut,
        )

    slug = getattr(domaine_obj, "slug", None)
    couvert = domaine_couvert_e1(slug) if slug else False

    parcours_data = (
        contenu_parcours(question_active, langue=langue)
        if question_active is not None
        else {}
    )

    frais_data: dict[str, Any] = {}
    if etapes_config is not None:
        frais_data = simuler_frais_procedure(etapes_config, langue=langue)

    articles_bo_verifies = _articles_bo_depuis_etapes(question_active, etapes_config)

    echeances_data = _construire_echeances(
        date_depart=date_depart,
        delais_jours=delais_jours or [],
    )

    jauge_data = (
        calculer_jauge_pret_a_plaider_e2(
            citoyen_valide,
            question_active,
            dossier=dossier,
            langue=langue,
        )
        if citoyen_valide is not None and question_active is not None
        else None
    )

    pieces_data = _resume_pieces_et_coffre(dossier=dossier, domaine=domaine_obj)

    succession_data: dict[str, Any] | None = None
    mentions: list[str] = []
    if donnees_succession is not None:
        succession_data = calculer_succession_moudawana(**donnees_succession)
        mentions.append(ETIQUETTE_HYPOTHESE_SUCCESSION)

    passerelle_f8 = construire_passerelle_f8(
        dossier=dossier,
        citoyen=citoyen_valide,
        avocat=avocat_f8,
        consentement_explicite=consentement_f8,
    )

    return DiagnosticUnifieResultat(
        statut_qualification=statut_qualif,
        session_id=session.pk if session is not None else None,
        reponses=reponses_actives,
        questions_resolues=questions_resolues,
        question_active=question_active,
        domaine_slug=slug,
        domaine_couvert=couvert,
        question_numero=getattr(question_active, "numero", None),
        parcours=parcours_data,
        echeances=echeances_data,
        frais_procedure=frais_data,
        articles_bo_verifies=articles_bo_verifies,
        jauge_e2=jauge_data,
        succession=succession_data,
        pieces_resume=pieces_data,
        passerelle_f8=passerelle_f8,
        mentions_legales=mentions,
        brut_qualification=qualification,
    )
