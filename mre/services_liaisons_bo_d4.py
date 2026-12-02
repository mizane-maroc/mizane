"""Service deterministe de priorisation des liaisons ArticleBO manquantes (lot D, D4)."""

from django.core.exceptions import ValidationError
from django.db import transaction

from communs.constantes import ARTICLE_ABROGE
from corpus.models import ArticleBO, QuestionVerifiee, VeilleBO

BLOCS_PRIORITAIRES_D4 = ("D", "E", "F", "B")
ORDRE_PRIORITE_BLOCS = {
    "D": 1,
    "E": 2,
    "F": 3,
    "B": 4,
}
NOMBRE_CIBLE_LIAISONS_MANQUANTES_D4 = 63


def _extraire_bloc_question(question):
    """Extrait la lettre de bloc (D, E, F, B...) si presente dans intitule_i18n ou points."""
    i18n = getattr(question, "intitule_i18n", None)
    if isinstance(i18n, dict):
        brut = i18n.get("bloc") or i18n.get("bloc_code")
        if brut:
            lettre = str(brut).strip().upper().replace("BLOC_", "").replace("BLOC", "").strip("_ ")
            if lettre:
                return lettre[0]

    points = getattr(question, "points", None)
    if isinstance(points, dict):
        brut = points.get("bloc") or points.get("bloc_code")
        if brut:
            lettre = str(brut).strip().upper().replace("BLOC_", "").replace("BLOC", "").strip("_ ")
            if lettre:
                return lettre[0]

    # Repli aligne sur C2 : le corpus MRE est organise en 10 blocs de 11
    # questions (bloc 1 = A, bloc 2 = B, ..., bloc 10 = J), sans marqueur
    # de bloc explicite dans les donnees.
    numero = getattr(question, "numero", None)
    if numero:
        index_bloc = ((int(numero) - 1) // 11) + 1
        if 1 <= index_bloc <= 10:
            return "ABCDEFGHIJ"[index_bloc - 1]

    return None


def _question_a_article_bo_valide(question):
    """Indique si la question possede au moins un ArticleBO actif (non abroge)."""
    articles_mgr = getattr(question, "articles", None)
    if articles_mgr is None:
        return False
    for article in articles_mgr.all():
        if getattr(article, "statut", None) != ARTICLE_ABROGE:
            return True
    return False


def lister_liaisons_bo_manquantes_priorisees(
    domaine_slug="mre",
    blocs_cibles=BLOCS_PRIORITAIRES_D4,
):
    """Retourne les questions sans liaison ArticleBO priorisees sur les blocs D, E, F et B."""
    blocs_autorises = [
        str(b).strip().upper() for b in (blocs_cibles or BLOCS_PRIORITAIRES_D4)
    ]
    qs = (
        QuestionVerifiee.objects.filter(domaine__slug=domaine_slug)
        .prefetch_related("articles")
        .order_by("numero")
    )

    elements_priorises = []
    for question in qs:
        bloc = _extraire_bloc_question(question)
        if bloc not in blocs_autorises:
            continue
        if _question_a_article_bo_valide(question):
            continue

        rang = ORDRE_PRIORITE_BLOCS.get(bloc, 99)
        elements_priorises.append(
            {
                "question_id": question.id,
                "numero": question.numero,
                "intitule": question.intitule,
                "bloc": bloc,
                "priorite_rang": rang,
                "liaison_bo_presente": False,
                "validation_humaine_requise": True,
                "avis_avocat_recu_requis": True,
                "publication_automatique": False,
            }
        )

    elements_priorises.sort(key=lambda item: (item["priorite_rang"], item["numero"]))

    return {
        "domaine": domaine_slug,
        "blocs_prioritaires": blocs_autorises,
        "reference_liaisons_manquantes": NOMBRE_CIBLE_LIAISONS_MANQUANTES_D4,
        "total_a_lier": len(elements_priorises),
        "publication_automatique": False,
        "validation_humaine_obligatoire": True,
        "avis_avocat_obligatoire": True,
        "questions": elements_priorises,
    }


@transaction.atomic
def enregistrer_proposition_liaison_bo_d4(
    question,
    article_bo,
    verificateur=None,
    avis_avocat_recu=False,
    confirmation_humaine=False,
):
    """Enregistre une proposition de liaison ArticleBO en brouillon de veille sans publier.

    N'ajoute jamais directement l'article sans validation humaine et avis ecrit de l'avocat,
    et ne publie jamais automatiquement.
    """
    if question is None or not isinstance(article_bo, ArticleBO):
        raise ValidationError("Une question et un ArticleBO existant sont requis.")

    bloc = _extraire_bloc_question(question) or "NON_SPECIFIE"
    statut_proposition = "verifie" if (avis_avocat_recu and confirmation_humaine) else "brouillon"

    veille = VeilleBO.objects.create(
        domaine=question.domaine,
        article=article_bo,
        bo_numero_detecte=article_bo.bo_numero or "",
        bo_date_source=article_bo.bo_date,
        loi_numero=article_bo.loi_numero,
        article_numero=article_bo.article_numero,
        nature_changement="LIAISON_ARTICLE_BO_D4",
        texte_arabe_nouveau=article_bo.texte_arabe or "",
        traduction_fr_nouvelle=article_bo.traduction_francaise or "",
        diff_details={
            "type": "liaison_article_bo",
            "bloc": bloc,
            "question_id": question.id,
            "question_numero": question.numero,
            "article_bo_id": article_bo.id,
            "confirmation_humaine": bool(confirmation_humaine),
            "publication_automatique": False,
        },
        avis_avocat_recu=bool(avis_avocat_recu),
        statut=statut_proposition,
        verificateur=verificateur,
    )

    return {
        "veille_id": veille.id,
        "statut_veille": veille.statut,
        "avis_avocat_recu": veille.avis_avocat_recu,
        "validation_humaine_confirmee": bool(confirmation_humaine),
        "publication_automatique": False,
        "article_lie_directement": False,
    }
