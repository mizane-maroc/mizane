"""Premier pas avocat E3 (Lot E).

Assemble les donnees d'une page structuree destinee a preparer le
premier rendez-vous avec un avocat a partir des seules sources reelles :
- Parcours existant (question, etapes cochees/restantes, pieces cochees,
  contenu_parcours et points_controle) ;
- DossierF8 lie (faits_resumes, textes_applicables, pieces du dossier,
  ville, specialite, statut).

Aucune creation de contenu juridique ou factuel hors de ces sources.
"""
from dossiers.models import Piece
from parcours.models import VerificationF10
from parcours.services import contenu_parcours, points_controle


def construire_premier_pas_avocat_e3(parcours, dossier=None, langue="fr"):
    """Construit la structure de synthese pour un premier pas avocat."""
    if dossier is not None and dossier.citoyen.utilisateur_id != parcours.utilisateur_id:
        raise ValueError(
            "Le dossier F8 n'appartient pas a l'utilisateur du parcours."
        )

    contenu = contenu_parcours(parcours.question, langue=langue)
    etapes_cochees = set(parcours.etapes_cochees or [])
    pieces_cochees = set(parcours.pieces_cochees or [])

    pieces_corpus = [
        {
            "ordre": idx,
            "libelle": libelle,
            "cochee": idx in pieces_cochees,
        }
        for idx, libelle in enumerate(contenu["pieces"])
    ]

    pieces_dossier = []
    if dossier is not None:
        for piece in Piece.objects.filter(dossier=dossier).order_by(
            "numero_bordereau", "date_depot"
        ):
            pieces_dossier.append(
                {
                    "id": piece.id,
                    "nom_fichier": piece.nom_fichier,
                    "nature": piece.nature,
                    "source": piece.source,
                    "numero_bordereau": piece.numero_bordereau,
                }
            )

    verification = (
        VerificationF10.objects.filter(
            utilisateur=parcours.utilisateur,
            question=parcours.question,
        )
        .order_by("-cree_le")
        .first()
    )
    if verification is not None:
        questions_avocat = verification.points_a_controler(langue=langue)
    else:
        questions_avocat = points_controle(parcours.question, langue=langue)

    etapes_parcours = [
        {
            "ordre": idx,
            "libelle": libelle,
            "cochee": idx in etapes_cochees,
        }
        for idx, libelle in enumerate(contenu["etapes"])
    ]

    return {
        "question": {
            "id": parcours.question.id,
            "domaine": parcours.question.domaine.slug,
            "numero": parcours.question.numero,
            "intitule": contenu["reponse"]["intitule"],
        },
        "faits": {
            "faits_resumes_dossier": dossier.faits_resumes if dossier else "",
            "explication_corpus": contenu["faits"],
        },
        "delais_corpus": contenu["delais"],
        "etapes": etapes_parcours,
        "pieces": {
            "liste_corpus": pieces_corpus,
            "pieces_dossier": pieces_dossier,
        },
        "questions_avocat": questions_avocat,
        "dossier": (
            {
                "id": dossier.id,
                "titre": dossier.titre,
                "ville": dossier.ville,
                "statut": dossier.statut,
                "textes_applicables": list(dossier.textes_applicables or []),
            }
            if dossier is not None
            else None
        ),
        "sources_bo": contenu["reponse"]["sources"],
        "avertissement": contenu["reponse"]["avertissement"],
    }
