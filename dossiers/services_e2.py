"""Jauge deterministe Pret a Plaider E2 (Lot E).

Calcule un score entier de 0 a 100 sur des criteres fermes lus
uniquement dans les objets existants :
- Parcours (etapes_cochees, pieces_cochees par rapport a contenu_parcours) ;
- Coffre et Piece (pieces deposees dans le coffre du citoyen ou le dossier) ;
- VerificationF10 (absence de points_a_controler restants) ;
- TraceGenerationPacte (si applicable, i.e. si la question dispose
  d'articles BO ou si un Pacte est attendu).

Deterministe : memes objets en base -> meme score et meme liste
d'elements manquants.
"""
from dossiers.models import Coffre, Piece, TraceGenerationPacte
from parcours.models import Parcours, VerificationF10
from parcours.services import contenu_parcours, points_controle


def calculer_jauge_pret_a_plaider_e2(
    citoyen,
    question,
    dossier=None,
    pacte_applicable=None,
    langue="fr",
):
    """Calcule la jauge Pret a Plaider (0 a 100) et les elements manquants.

    Ponderations fermees (somme = 100) :
    - Etapes du Parcours cochees : 25 points (proportionnel) ;
    - Pieces du Parcours cochees : 25 points (proportionnel) ;
    - Pieces deposees au Coffre (ou DossierF8) : 20 points ;
    - VerificationF10 sans point restant a controler : 20 points ;
    - TraceGenerationPacte presente (si applicable, sinon acquis) : 10 points.
    """
    utilisateur = citoyen.utilisateur
    manquants = []
    details = {}

    contenu = contenu_parcours(question, langue=langue)
    etapes_attendues = contenu["etapes"]
    pieces_attendues = contenu["pieces"]

    parcours = Parcours.objects.filter(
        utilisateur=utilisateur, question=question
    ).first()

    # 1. Etapes du parcours (25 pts)
    etapes_valides = []
    if parcours and etapes_attendues:
        etapes_valides = [
            idx
            for idx in set(parcours.etapes_cochees or [])
            if isinstance(idx, int) and 0 <= idx < len(etapes_attendues)
        ]
        score_etapes = round(25 * len(etapes_valides) / len(etapes_attendues))
        for idx, libelle in enumerate(etapes_attendues):
            if idx not in etapes_valides:
                manquants.append(
                    {"categorie": "etape_parcours", "index": idx, "libelle": libelle}
                )
    elif not etapes_attendues:
        score_etapes = 25
    else:
        score_etapes = 0
        for idx, libelle in enumerate(etapes_attendues):
            manquants.append(
                {"categorie": "etape_parcours", "index": idx, "libelle": libelle}
            )
    details["etapes"] = score_etapes

    # 2. Pieces cochees dans le parcours (25 pts)
    pieces_valides = []
    if parcours and pieces_attendues:
        pieces_valides = [
            idx
            for idx in set(parcours.pieces_cochees or [])
            if isinstance(idx, int) and 0 <= idx < len(pieces_attendues)
        ]
        score_pieces_parcours = round(
            25 * len(pieces_valides) / len(pieces_attendues)
        )
        for idx, libelle in enumerate(pieces_attendues):
            if idx not in pieces_valides:
                manquants.append(
                    {"categorie": "piece_parcours", "index": idx, "libelle": libelle}
                )
    elif not pieces_attendues:
        score_pieces_parcours = 25
    else:
        score_pieces_parcours = 0
        for idx, libelle in enumerate(pieces_attendues):
            manquants.append(
                {"categorie": "piece_parcours", "index": idx, "libelle": libelle}
            )
    details["pieces_parcours"] = score_pieces_parcours

    # 3. Pieces deposees au coffre (ou attachees au dossier) (20 pts)
    nb_pieces_coffre = Piece.objects.filter(
        coffre__citoyen=citoyen
    ).count()
    nb_pieces_dossier = (
        Piece.objects.filter(dossier=dossier).count() if dossier is not None else 0
    )
    total_pieces_deposees = nb_pieces_coffre + nb_pieces_dossier
    cible_pieces = len(pieces_attendues) if pieces_attendues else 1
    if total_pieces_deposees >= cible_pieces:
        score_coffre = 20
    elif total_pieces_deposees > 0:
        score_coffre = round(20 * total_pieces_deposees / cible_pieces)
        manquants.append(
            {
                "categorie": "coffre",
                "libelle": (
                    f"{cible_pieces - total_pieces_deposees} piece(s) "
                    "supplementaire(s) a deposer au coffre"
                ),
            }
        )
    else:
        score_coffre = 0
        manquants.append(
            {
                "categorie": "coffre",
                "libelle": "Aucune piece deposee au coffre",
            }
        )
    details["coffre"] = score_coffre

    # 4. Verification F10 (20 pts)
    verification = (
        VerificationF10.objects.filter(
            utilisateur=utilisateur, question=question
        )
        .order_by("-cree_le")
        .first()
    )
    tous_controles = points_controle(question, langue=langue)
    if verification is not None:
        restants = verification.points_a_controler(langue=langue)
        if not tous_controles:
            score_f10 = 20
        else:
            regles = len(tous_controles) - len(restants)
            score_f10 = round(20 * max(0, regles) / len(tous_controles))
        for point in restants:
            manquants.append(
                {
                    "categorie": "verification_f10",
                    "cle": point["cle"],
                    "libelle": point["texte"],
                }
            )
    else:
        score_f10 = 0
        manquants.append(
            {
                "categorie": "verification_f10",
                "libelle": "Verification F10 non effectuee",
            }
        )
    details["verification_f10"] = score_f10

    # 5. Pacte genere si applicable (10 pts)
    if pacte_applicable is None:
        pacte_applicable = question.articles.exists()

    if not pacte_applicable:
        score_pacte = 10
    else:
        qs_traces = TraceGenerationPacte.objects.filter(utilisateur=utilisateur)
        if parcours is not None:
            trace_existe = (
                qs_traces.filter(parcours=parcours).exists()
                or qs_traces.exists()
            )
        else:
            trace_existe = qs_traces.exists()

        if trace_existe:
            score_pacte = 10
        else:
            score_pacte = 0
            manquants.append(
                {
                    "categorie": "pacte",
                    "libelle": "Fiche de Rappel Legal du Pacte non generee",
                }
            )
    details["pacte"] = score_pacte

    score_total = min(100, max(0, sum(details.values())))
    return {
        "score": score_total,
        "pret": score_total == 100 and len(manquants) == 0,
        "details": details,
        "manquants": manquants,
    }
