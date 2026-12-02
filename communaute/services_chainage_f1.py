"""Service deterministe de chainage du Traducteur d'actes (lot F, F1)."""

from django.core.exceptions import ValidationError
from django.db import transaction

from alertes.models import DetailDelai
from alertes.services import (
    AVERTISSEMENT,
    NOTE_FETES_RELIGIEUSES,
    couleur_delai,
    fin_de_journee,
    resoudre_date_limite,
)
from communaute.services_traducteur import (
    MENTION_OBLIGATOIRE,
    analyser_clauses_avant_signature,
)
from dossiers.models import AlerteDelai, Coffre, Piece
from parcours.services import contenu_miroir_interdit, miroir_pour_question


def analyser_acte_f1(texte, question=None, maintenant=None):
    """Analyse le texte extrait via le Traducteur d'actes et prepare le chainage F1.

    Retourne toujours la mention obligatoire du Traducteur ainsi que les
    arguments Miroir associes a la question (si fournie), sans aucune date
    ni prediction interdite.
    """
    if not isinstance(texte, str) or not texte.strip():
        raise ValidationError("Le champ texte est obligatoire.")

    analyse = analyser_clauses_avant_signature(texte)

    arguments_miroir = []
    if question is not None:
        for arg in miroir_pour_question(question):
            motifs_arg = contenu_miroir_interdit(arg["argument"])
            motifs_preuve = contenu_miroir_interdit(arg["preuve"])
            arguments_miroir.append(
                {
                    "ordre": arg["ordre"],
                    "argument": arg["argument"],
                    "preuve_a_reunir": arg["preuve"],
                    "article_id": arg["article"].id,
                    "loi_numero": arg["article"].loi_numero,
                    "article_numero": arg["article"].article_numero,
                    "motifs_interdits": motifs_arg + motifs_preuve,
                }
            )

    return {
        "feu": analyse["feu"],
        "clauses_detectees": analyse["clauses_detectees"],
        "mention_obligatoire": MENTION_OBLIGATOIRE,
        "avertissement_f4": AVERTISSEMENT,
        "note_fetes_religieuses": NOTE_FETES_RELIGIEUSES,
        "miroir_f9": arguments_miroir,
    }


@transaction.atomic
def chainer_acte_vers_coffre_et_alerte_f4(
    texte,
    coffre,
    fichier_piece,
    nom_fichier,
    avocat_alerte=None,
    dossier_alerte=None,
    type_delai="",
    date_limite_saisie=None,
    libelle_alerte="",
    question=None,
    maintenant=None,
):
    """Enchaine l'analyse F1 avec l'ajout d'une Piece au Coffre et, optionnellement,
    la creation d'une AlerteDelai (F4) et de son DetailDelai.
    """
    if not isinstance(coffre, Coffre):
        raise ValidationError("Un Coffre existant est requis.")

    analyse = analyser_acte_f1(texte, question=question, maintenant=maintenant)

    piece = Piece(
        coffre=coffre,
        fichier=fichier_piece,
        nom_fichier=nom_fichier,
        nature="Acte analyse (F1)",
        source=Piece.SOURCE_COFFRE,
    )
    piece.full_clean()
    piece.save()

    alerte_info = None
    if avocat_alerte is not None and date_limite_saisie is not None:
        _, date_retenue, reporte, mention_report = resoudre_date_limite(
            date_limite_saisie
        )
        limite_dt = fin_de_journee(date_retenue)
        niveau_calcule = couleur_delai(limite_dt, maintenant=maintenant)
        libelle_effectif = (
            libelle_alerte.strip()
            or f"Echeance acte ({analyse['feu']}) : {piece.nom_fichier}"
        )
        alerte = AlerteDelai.objects.create(
            avocat=avocat_alerte,
            dossier=dossier_alerte,
            libelle=libelle_effectif,
            date_limite=limite_dt,
            niveau=niveau_calcule,
            statut=AlerteDelai.STATUT_ACTIVE,
        )
        detail = DetailDelai.objects.create(
            alerte=alerte,
            type_delai=(type_delai or "").strip(),
            date_limite_saisie=date_limite_saisie,
            reporte=reporte,
            mention_report=mention_report or "",
        )
        alerte_info = {
            "alerte_id": alerte.id,
            "detail_id": detail.id,
            "niveau": alerte.niveau,
            "date_limite": alerte.date_limite.isoformat(),
            "reporte": detail.reporte,
            "mention_report": detail.mention_report,
        }

    return {
        "analyse": analyse,
        "piece_id": piece.id,
        "coffre_id": coffre.id,
        "alerte_f4": alerte_info,
    }
