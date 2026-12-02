"""Service de filtrage par bloc et theme sur /mre/ depuis le corpus (lot C, C2)."""

from corpus.models import QuestionVerifiee
from mre.services_statuts_c1 import construire_badges_question_mre

LIBELLE_NON_DEPOT_MRE = "Mizane ne dépose rien pour l'utilisateur."


def _extraire_bloc(question):
    """Extrait l'identifiant de bloc depuis intitule_i18n ou points si present."""
    i18n = getattr(question, "intitule_i18n", None)
    if isinstance(i18n, dict) and i18n.get("bloc"):
        return str(i18n.get("bloc")).strip()

    points = getattr(question, "points", None)
    if isinstance(points, dict) and points.get("bloc"):
        return str(points.get("bloc")).strip()

    numero = getattr(question, "numero", 1) or 1
    bloc_index = ((int(numero) - 1) // 11) + 1
    return f"bloc_{min(bloc_index, 10)}"


def _extraire_theme(question):
    """Extrait le theme depuis intitule_i18n ou points si present."""
    i18n = getattr(question, "intitule_i18n", None)
    if isinstance(i18n, dict) and i18n.get("theme"):
        return str(i18n.get("theme")).strip().lower()

    points = getattr(question, "points", None)
    if isinstance(points, dict) and points.get("theme"):
        return str(points.get("theme")).strip().lower()

    return "general"


def filtrer_questions_mre(
    bloc=None,
    theme=None,
    langue="fr",
    domaine_slug="mre",
):
    """Filtre les questions du corpus MRE par bloc et theme sans aucune donnee hors corpus."""
    qs = (
        QuestionVerifiee.objects.filter(domaine__slug=domaine_slug)
        .prefetch_related("articles")
        .order_by("numero")
    )

    bloc_filtre = (bloc or "").strip().lower()
    theme_filtre = (theme or "").strip().lower()

    blocs_disponibles = set()
    themes_disponibles = set()
    resultats = []

    for question in qs:
        bloc_q = _extraire_bloc(question)
        theme_q = _extraire_theme(question)
        blocs_disponibles.add(bloc_q)
        themes_disponibles.add(theme_q)

        if bloc_filtre and bloc_q.lower() != bloc_filtre:
            continue
        if theme_filtre and theme_q.lower() != theme_filtre:
            continue

        resultats.append(
            {
                "id": question.id,
                "numero": question.numero,
                "intitule": question.intitule,
                "bloc": bloc_q,
                "theme": theme_q,
                "badges": construire_badges_question_mre(question, langue=langue),
            }
        )

    return {
        "libelle_non_depot": LIBELLE_NON_DEPOT_MRE,
        "source_corpus_unique": True,
        "blocs_disponibles": sorted(blocs_disponibles),
        "themes_disponibles": sorted(themes_disponibles),
        "total": len(resultats),
        "questions": resultats,
    }
