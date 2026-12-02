"""Alertes deterministes de coherence et de prescription.

Ces alertes assistent l'avocat. Elles ne produisent aucun avis
juridique nouveau et ne calculent aucune prescription absente des
donnees verifiees du dossier. Quand une date ou une regle n'est pas
dans les donnees, le message demande une verification par l'avocat.
"""

import re
from datetime import date, datetime

from django.utils import timezone

from alertes.services import (
    COULEUR_DEPASSEE,
    COULEUR_ORANGE,
    COULEUR_ROUGE,
    couleur_delai,
    delai_restant_texte,
)
from dossiers.models import AlerteDelai, Piece
from dossiers.pdf_bundle import obtenir_liste_pieces_ordonnee

MENTION_COHERENCE = (
    "Assistance de controle seulement : verifiez chaque alerte sur les "
    "pieces et les textes applicables. Aucune prescription n'est calculee "
    "sans date et regle verifiees dans le dossier."
)

_MOTIF_DATE_NUMERIQUE = re.compile(
    r"\b(?P<jour>\d{1,2})[/-](?P<mois>\d{1,2})[/-](?P<annee>\d{4})\b"
)
_MOTIF_DATE_ISO = re.compile(
    r"\b(?P<annee>\d{4})-(?P<mois>\d{2})-(?P<jour>\d{2})\b"
)
_MOIS_FR = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
}
_MOTIF_DATE_TEXTE = re.compile(
    r"\b(?P<jour>\d{1,2})\s+"
    r"(?P<mois>janvier|fevrier|février|mars|avril|mai|juin|juillet|"
    r"aout|août|septembre|octobre|novembre|decembre|décembre)\s+"
    r"(?P<annee>\d{4})\b",
    re.IGNORECASE,
)


def _date_valide(annee, mois, jour):
    try:
        return date(int(annee), int(mois), int(jour))
    except (TypeError, ValueError):
        return None


def _dates_citees(texte):
    dates = []
    for motif in (_MOTIF_DATE_NUMERIQUE, _MOTIF_DATE_ISO):
        for match in motif.finditer(texte or ""):
            valeur = _date_valide(
                match.group("annee"), match.group("mois"), match.group("jour")
            )
            if valeur:
                dates.append((match.start(), valeur))
    for match in _MOTIF_DATE_TEXTE.finditer(texte or ""):
        valeur = _date_valide(
            match.group("annee"),
            _MOIS_FR.get(match.group("mois").lower()),
            match.group("jour"),
        )
        if valeur:
            dates.append((match.start(), valeur))
    return [valeur for _, valeur in sorted(dates)]


def extraire_dates_citees(texte):
    """Dates lisibles dans un texte, sans aucune interpretation juridique."""
    return _dates_citees(texte)


def _alerte(categorie, niveau, libelle, detail, action):
    return {
        "categorie": categorie,
        "niveau": niveau,
        "libelle": libelle,
        "detail": detail,
        "action": action,
    }


def _passeport_lie(dossier):
    try:
        return dossier.passeport_preuves
    except Exception:
        return None


def analyser_coherence_dossier(dossier, maintenant=None):
    """Retourne les alertes de coherence d'un dossier F8.

    Regles fermees : dates citees dans les faits, faits du passeport
    de preuves quand il existe, pieces presentes, pieces attendues
    signalees par le passeport, textes applicables, limite F8 et
    alertes de delai deja saisies. Aucune regle de prescription
    n'est ajoutee.
    """
    reference = maintenant or timezone.now()
    alertes = []
    dates_citees = _dates_citees(dossier.faits_resumes)
    passeport = _passeport_lie(dossier)
    faits_passeport = []
    if passeport is not None:
        faits_passeport = list(
            passeport.faits.all().order_by("date_fait", "ordre_affichage", "pk")
        )

    if not dates_citees and not faits_passeport:
        alertes.append(
            _alerte(
                "date_cle_manquante",
                "a_verifier",
                "Date cle a verifier",
                "Aucune date de fait n'est lisible dans les faits resumes ni dans une chronologie liee.",
                "Demandez la date exacte du fait principal et la piece qui la prouve.",
            )
        )

    if len(dates_citees) >= 2 and dates_citees != sorted(dates_citees):
        alertes.append(
            _alerte(
                "contradiction_chronologique",
                "a_verifier",
                "Dates citees hors ordre chronologique",
                "Les dates lisibles dans les faits ne suivent pas l'ordre du temps.",
                "Reclassez les faits avec le client avant toute demarche.",
            )
        )

    date_envoi = dossier.date_envoi.date() if dossier.date_envoi else None
    for fait in faits_passeport:
        if date_envoi and fait.date_fait > date_envoi:
            alertes.append(
                _alerte(
                    "contradiction_chronologique",
                    "a_verifier",
                    "Fait posterieur a l'envoi du dossier",
                    f"{fait.date_fait.isoformat()} : {fait.intitule}",
                    "Verifiez si ce fait doit etre ajoute par une nouvelle version du dossier.",
                )
            )

    pieces = obtenir_liste_pieces_ordonnee(dossier)
    if not pieces:
        alertes.append(
            _alerte(
                "piece_manquante",
                "a_verifier",
                "Aucune piece au bordereau",
                "Le dossier ne contient aucune piece classee.",
                "Demandez les pieces de la liste de controle avant l'audience.",
            )
        )
    elif not any(
        item["piece_obj"].source == Piece.SOURCE_CHECK_LIST_F3
        for item in pieces
    ):
        alertes.append(
            _alerte(
                "piece_attendue_a_verifier",
                "a_verifier",
                "Pieces attendues a verifier",
                "Des pieces existent, mais aucune n'est rattachee a la liste de controle F3.",
                "Comparez chaque piece presente a la liste de controle du parcours.",
            )
        )

    if passeport is not None:
        rattachements = passeport.faits.prefetch_related("pieces_liees").all()
        for fait in rattachements:
            for lien in fait.pieces_liees.all():
                if lien.statut_documentaire == "Manquante":
                    alertes.append(
                        _alerte(
                            "piece_manquante",
                            "a_verifier",
                            "Piece signalee manquante",
                            lien.code_categorie or fait.intitule,
                            "Demandez cette piece ou notez pourquoi elle ne peut pas etre fournie.",
                        )
                    )
                elif lien.statut_documentaire == "A verifier ou A completer":
                    alertes.append(
                        _alerte(
                            "piece_a_verifier",
                            "a_verifier",
                            "Piece a verifier ou a completer",
                            lien.piece.nom_fichier,
                            "Controlez la lisibilite et la date de cette piece.",
                        )
                    )

    if not dossier.textes_applicables:
        alertes.append(
            _alerte(
                "texte_applicable_a_verifier",
                "a_verifier",
                "Articles a verifier",
                "Aucun texte applicable n'est rattache au dossier.",
                "Verifiez les articles au Bulletin officiel avant de conclure.",
            )
        )

    alertes_delai = list(
        AlerteDelai.objects.filter(
            dossier=dossier, statut=AlerteDelai.STATUT_ACTIVE
        ).order_by("date_limite", "id")
    )
    for alerte_delai in alertes_delai:
        couleur = couleur_delai(alerte_delai.date_limite, maintenant=reference)
        if couleur in (COULEUR_ROUGE, COULEUR_ORANGE, COULEUR_DEPASSEE):
            alertes.append(
                _alerte(
                    "echeance_critique",
                    couleur,
                    alerte_delai.libelle,
                    f"Echeance {alerte_delai.date_limite.date().isoformat()} : "
                    f"{delai_restant_texte(alerte_delai.date_limite, maintenant=reference)}.",
                    "Verifiez la regle de delai et la piece qui fixe le point de depart.",
                )
            )

    if dossier.date_limite_acceptation is not None:
        couleur = couleur_delai(
            dossier.date_limite_acceptation, maintenant=reference
        )
        if couleur in (COULEUR_ROUGE, COULEUR_ORANGE, COULEUR_DEPASSEE):
            alertes.append(
                _alerte(
                    "echeance_f8",
                    couleur,
                    "Limite d'acceptation F8 proche",
                    f"Limite {dossier.date_limite_acceptation.date().isoformat()} : "
                    f"{delai_restant_texte(dossier.date_limite_acceptation, maintenant=reference)}.",
                    "Acceptez, refusez ou demandez une precision avant la limite.",
                )
            )

    if not alertes_delai:
        alertes.append(
            _alerte(
                "prescription_a_verifier",
                "a_verifier",
                "Prescription a verifier par l'avocat",
                "Aucune echeance verifiee n'est saisie dans le dossier. Mizane ne calcule pas de prescription sans date et regle verifiees.",
                "Fixez le point de depart, la regle applicable et la piece de preuve.",
            )
        )

    ordre_niveau = {COULEUR_DEPASSEE: 0, COULEUR_ROUGE: 1, COULEUR_ORANGE: 2}
    alertes.sort(
        key=lambda item: (
            ordre_niveau.get(item["niveau"], 3),
            item["categorie"],
            item["libelle"],
        )
    )
    return {
        "mention": MENTION_COHERENCE,
        "alertes": alertes,
        "total": len(alertes),
        "critiques": sum(
            1
            for item in alertes
            if item["niveau"] in (COULEUR_DEPASSEE, COULEUR_ROUGE, COULEUR_ORANGE)
        ),
        "dates_citees": [item.isoformat() for item in dates_citees],
    }


def construire_fiche_preparation_audience(dossier, pack=None, maintenant=None):
    """Fiche de travail d'audience, sans plaidoirie generee."""
    coherence = analyser_coherence_dossier(dossier, maintenant=maintenant)
    pieces = obtenir_liste_pieces_ordonnee(dossier)
    pieces_presentes = [
        {
            "numero": item["numero"],
            "nom": item["nom"],
            "source": item["source"],
            "date_depot": item["date_depot"],
        }
        for item in pieces
    ]
    pieces_manquantes = [
        item["detail"]
        for item in coherence["alertes"]
        if item["categorie"]
        in ("piece_manquante", "piece_attendue_a_verifier", "piece_a_verifier")
    ]
    points_f10 = []
    if pack:
        points_f10 = pack.get("points_a_controler_f10", [])

    questions_client = []
    for item in coherence["alertes"]:
        if item["categorie"] == "date_cle_manquante":
            questions_client.append(
                "Quelle est la date exacte du fait principal, et quelle piece la prouve ?"
            )
        elif item["categorie"] == "contradiction_chronologique":
            questions_client.append(
                "Pouvez-vous confirmer l'ordre exact des dates et des faits ?"
            )
        elif item["categorie"].startswith("piece"):
            questions_client.append(
                "Quelles pieces pouvez-vous fournir avant l'audience ?"
            )
        elif item["categorie"] == "prescription_a_verifier":
            questions_client.append(
                "Quel document fixe la date de depart du delai ?"
            )
    questions_client = list(dict.fromkeys(questions_client))

    points_adverses = [
        {
            "cle": point.get("cle"),
            "libelle": point.get("libelle") or point.get("texte") or "",
            "action": "A verifier sur la piece adverse et le texte en vigueur.",
        }
        for point in points_f10
    ]

    return {
        "titre": "Fiche de preparation d'audience",
        "mention": (
            "Fiche de travail preparee par Mizane. L'avocat reste seul "
            "auteur et responsable apres relecture. Aucune plaidoirie "
            "n'est generee comme texte final."
        ),
        "faits_cles": dossier.faits_resumes,
        "dates_citees": coherence["dates_citees"],
        "pieces_presentes": pieces_presentes,
        "pieces_manquantes": pieces_manquantes,
        "delais": [
            item
            for item in coherence["alertes"]
            if item["categorie"] in ("echeance_critique", "echeance_f8", "prescription_a_verifier")
        ],
        "articles_cites": list(dossier.textes_applicables or []),
        "questions_client": questions_client,
        "points_adverses_a_verifier": points_adverses,
        "alertes_coherence": coherence,
    }
