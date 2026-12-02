"""Point H6 (Lot H) : matrice croisee pieces et arguments adverses (paliers 2 et 3).

S'appuie exclusivement sur :
- `communaute.services_traducteur.analyser_clauses_avant_signature` ;
- le service Pacte d'extraction de references BO (avec repli deterministe
  sur les motifs d'articles et la table `corpus.models.ArticleBO`) ;
- `dossiers.pdf_bundle.obtenir_liste_pieces_ordonnee` ;
- `parcours.models.ArgumentMiroir` et `parcours.models.VerificationF10`.

Aucun module Controleur separe.
"""
import re

from django.core.exceptions import PermissionDenied, ValidationError

from communaute.services_traducteur import analyser_clauses_avant_signature
from communs.constantes import PALIER_2, PALIER_3
from corpus.models import ArticleBO
from dossiers.models import DossierF8
from dossiers.pdf_bundle import obtenir_liste_pieces_ordonnee
from parcours.models import ArgumentMiroir, VerificationF10

_MOTIF_ARTICLE = re.compile(
    r"\b(?:art\.?|article)\s*(\d+(?:\s*(?:bis|ter|quater))?)",
    re.IGNORECASE,
)


def _extraire_references_pacte_ou_repli(texte_requete):
    """Extrait les references d'articles via le service Pacte si disponible,
    sinon par motif deterministe d'article."""
    texte = str(texte_requete or "").strip()
    if not texte:
        return []

    try:
        from dossiers import services_pacte  # type: ignore

        for nom_fonction in (
            "extraire_references_bo",
            "extraire_references_articles_bo",
            "detecter_references_bo",
        ):
            fn = getattr(services_pacte, nom_fonction, None)
            if callable(fn):
                resultat = fn(texte)
                if isinstance(resultat, list) and resultat:
                    return [str(item) for item in resultat if item]
    except Exception:
        pass

    references = []
    for match in _MOTIF_ARTICLE.finditer(texte):
        numero_art = re.sub(r"\s+", " ", match.group(1)).strip()
        libelle = f"art. {numero_art}"
        if libelle not in references:
            references.append(libelle)
    return references


def _verifier_palier_avocat(avocat):
    """Verifie que l'avocat appartient au palier 2 ou 3."""
    from django.conf import settings

    if getattr(settings, "MIZANE_ACCES_OUVERT", False) and avocat is not None:
        return
    if avocat is None or getattr(avocat, "palier", None) not in (
        PALIER_2,
        PALIER_3,
    ):
        raise PermissionDenied(
            "La matrice croisee est reservee aux avocats des paliers 2 et 3."
        )


def construire_matrice_arguments_pieces_h6(
    dossier,
    avocat,
    texte_requete_adverse,
    verification_f10=None,
    langue="fr",
):
    """Construit la matrice croisee pieces / arguments adverses et alimente
    la fiche d'audience pour un `DossierF8` et un avocat de palier 2 ou 3.
    """
    _verifier_palier_avocat(avocat)

    if not isinstance(dossier, DossierF8):
        raise ValidationError("Un dossier F8 valide est requis.")

    texte_adverse = str(texte_requete_adverse or "").strip()
    if not texte_adverse:
        raise ValidationError(
            "Le texte de la requete adverse est requis pour construire la matrice."
        )

    analyse_traducteur = analyser_clauses_avant_signature(texte_adverse)
    references_articles = _extraire_references_pacte_ou_repli(texte_adverse)
    bordereau = obtenir_liste_pieces_ordonnee(dossier)

    points_f10_a_controler = []
    if isinstance(verification_f10, VerificationF10):
        points_f10_a_controler = verification_f10.points_a_controler(
            langue=langue
        )

    lignes_matrice = []
    for index, ref_article in enumerate(references_articles, start=1):
        num_match = re.search(r"(\d+)", ref_article)
        numero_seul = num_match.group(1) if num_match else ""

        article_bo_trouve = None
        if numero_seul:
            article_bo_trouve = ArticleBO.objects.filter(
                article_numero__iexact=numero_seul
            ).first()

        miroir_associe = None
        if article_bo_trouve is not None:
            miroir_associe = ArgumentMiroir.objects.filter(
                article=article_bo_trouve
            ).first()

        pieces_associees = [
            {
                "numero_bordereau": piece["numero"],
                "nom_fichier": piece["nom"],
                "source": piece["source"],
                "date_depot": piece["date_depot"],
            }
            for piece in bordereau
        ]

        checklist_recevabilite = [
            {
                "item": "Piece identifiee et numerotee au bordereau",
                "statut": "a_verifier" if pieces_associees else "piece_manquante",
            },
            {
                "item": "Article / reference repere verifie au texte en vigueur",
                "statut": (
                    "reference_bo_trouvee"
                    if article_bo_trouve is not None
                    else "a_verifier_bo"
                ),
            },
            {
                "item": "Preuve a reunir (Miroir de l'Adversaire) rassemblee",
                "statut": (
                    "preuve_identifiee"
                    if miroir_associe is not None
                    else "a_verifier"
                ),
            },
        ]
        for pt in points_f10_a_controler:
            checklist_recevabilite.append(
                {
                    "item": f"Point F10 a controler : {pt.get('libelle', pt.get('cle', ''))}",
                    "statut": "a_controler",
                }
            )

        lignes_matrice.append(
            {
                "rang": index,
                "article_repere": ref_article,
                "article_bo_id": (
                    article_bo_trouve.pk if article_bo_trouve else None
                ),
                "loi_numero": (
                    article_bo_trouve.loi_numero if article_bo_trouve else ""
                ),
                "argument_miroir": (
                    miroir_associe.argument if miroir_associe else ""
                ),
                "preuve_a_reunir": (
                    miroir_associe.preuve_a_reunir if miroir_associe else ""
                ),
                "pieces_bordereau": pieces_associees,
                "checklist_recevabilite": checklist_recevabilite,
                "feu_clauses": analyse_traducteur["feu"],
            }
        )

    fiche_audience = {
        "dossier_id": str(dossier.pk),
        "dossier_titre": dossier.titre,
        "avocat_id": str(avocat.pk),
        "palier": avocat.palier,
        "feu_traducteur": analyse_traducteur["feu"],
        "clauses_detectees": analyse_traducteur["clauses_detectees"],
        "articles_reperes": references_articles,
        "nombre_pieces_bordereau": len(bordereau),
        "points_f10_a_controler": points_f10_a_controler,
        "mention_obligatoire": analyse_traducteur["mention_obligatoire"],
        "lignes_matrice": lignes_matrice,
    }

    return {
        "dossier_id": str(dossier.pk),
        "avocat_id": str(avocat.pk),
        "palier": avocat.palier,
        "sources_reperage": [
            "communaute.services_traducteur.analyser_clauses_avant_signature",
            "service_pacte_references_bo",
        ],
        "analyse_traducteur": analyse_traducteur,
        "bordereau": bordereau,
        "matrice": lignes_matrice,
        "fiche_audience": fiche_audience,
    }
