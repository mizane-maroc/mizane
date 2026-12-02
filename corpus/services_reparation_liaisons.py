"""Reparation deterministe des liaisons corpus sans inventer de source BO.

Regles strictes :
- aucun ArticleBO n'est cree ;
- aucun numero BO, aucune page BO et aucune date BO ne sont inventes ;
- une liaison n'est ajoutee que si le point 2 de la question cite deja
  une loi et un article qui existent en base et qui sont proteges
  (bo_numero non vide et date_verification renseignee) ;
- la date de derniere verification d'une question n'est synchronisee
  que si elle est vide, si la question a au moins un article lie et si
  tous ses articles lies sont proteges. La date retenue est alors la
  plus recente des dates de verification deja presentes sur ces
  articles proteges.
"""

from django.db import transaction
from django.db.models import Count, Max, Q

from corpus.models import ArticleBO, QuestionVerifiee
from corpus.services_import_correctif import (
    normaliser_article_numero,
    normaliser_loi_numero,
)


def compter_etat_corpus():
    """Compte l'etat du corpus avant ou apres reparation."""
    questions = QuestionVerifiee.objects.all()
    articles = ArticleBO.objects.all()
    return {
        "questions": questions.count(),
        "questions_sans_date_verification": questions.filter(
            date_derniere_verification__isnull=True
        ).count(),
        "questions_sans_article": questions.filter(
            articles__isnull=True
        ).count(),
        "questions_avec_articles": questions.filter(
            articles__isnull=False
        ).distinct().count(),
        "liaisons_questions_articles": (
            QuestionVerifiee.articles.through.objects.count()
        ),
        "articles_bo": articles.count(),
        "articles_bo_sans_date_verification": articles.filter(
            date_verification__isnull=True
        ).count(),
        "articles_bo_sans_numero_bo": articles.filter(
            bo_numero=""
        ).count(),
        "articles_bo_sans_page_bo": articles.filter(bo_page="").count(),
        "articles_bo_proteges": articles.exclude(bo_numero="").filter(
            date_verification__isnull=False
        ).count(),
    }


def _texte_point2_fr(question):
    point2 = (question.points or {}).get("2") or {}
    if isinstance(point2, dict):
        return point2.get("fr", "") or ""
    return str(point2 or "")


def _index_articles_proteges():
    index = {}
    articles = ArticleBO.objects.exclude(bo_numero="").filter(
        date_verification__isnull=False
    )
    for article in articles.only(
        "id", "loi_numero", "article_numero", "bo_numero", "date_verification"
    ):
        cle = (
            normaliser_loi_numero(article.loi_numero),
            normaliser_article_numero(article.article_numero),
        )
        index[cle] = article
    return index


def trouver_liaisons_a_ajouter():
    """Trouve les liaisons recuperables depuis le point 2 existant.

    Seules les questions sans aucun article sont examinees. Une reference
    absente de la base ou non protegee est ignoree : elle reste un point
    de verification BO, pas une donnee a fabriquer.
    """
    from corpus.management.commands.importer_corpus import (
        charger_attributions_hors_plage,
        charger_cpc_decisions,
        extraire_references_point2,
    )

    index = _index_articles_proteges()
    decisions_cpc = charger_cpc_decisions()
    attributions = charger_attributions_hors_plage()
    liaisons = []
    references_total = 0
    references_protegees = 0
    references_ignorees = 0
    ecarts_total = 0

    questions = (
        QuestionVerifiee.objects.filter(articles__isnull=True)
        .select_related("domaine")
        .order_by("domaine__slug", "numero", "id")
    )
    for question in questions.iterator():
        references, ecarts = extraire_references_point2(
            _texte_point2_fr(question),
            domaine_slug=question.domaine.slug,
            numero_question=question.numero,
            cpc_decisions=decisions_cpc,
            attributions=attributions,
        )
        ecarts_total += len(ecarts)
        references_total += len(references)
        articles = []
        vus = set()
        for reference in references:
            cle = (
                normaliser_loi_numero(reference.get("loi_numero")),
                normaliser_article_numero(reference.get("article_numero")),
            )
            article = index.get(cle)
            if article is None:
                references_ignorees += 1
                continue
            references_protegees += 1
            if article.pk not in vus:
                vus.add(article.pk)
                articles.append(article)
        if articles:
            liaisons.append((question, articles))

    return {
        "liaisons": liaisons,
        "questions_concernees": len(liaisons),
        "liaisons_a_ajouter": sum(len(articles) for _q, articles in liaisons),
        "references_total": references_total,
        "references_protegees": references_protegees,
        "references_ignorees": references_ignorees,
        "ecarts_extraction": ecarts_total,
    }


def trouver_dates_a_synchroniser():
    """Trouve les questions dont la date peut etre synchronisee sans risque."""
    filtre_protege = Q(articles__bo_numero__gt="") & Q(
        articles__date_verification__isnull=False
    )
    questions = (
        QuestionVerifiee.objects.filter(
            date_derniere_verification__isnull=True
        )
        .annotate(
            nb_articles=Count("articles", distinct=True),
            nb_articles_proteges=Count(
                "articles", filter=filtre_protege, distinct=True
            ),
            date_max_articles=Max("articles__date_verification"),
        )
        .filter(nb_articles__gt=0, date_max_articles__isnull=False)
        .order_by("domaine__slug", "numero", "id")
    )
    synchronisations = []
    for question in questions:
        if question.nb_articles == question.nb_articles_proteges:
            synchronisations.append((question, question.date_max_articles))
    return synchronisations


@transaction.atomic
def reparer_liaisons_corpus(appliquer=False):
    """Repare les liaisons et dates recuperables, ou simule la reparation."""
    avant = compter_etat_corpus()
    resultat_liaisons = trouver_liaisons_a_ajouter()

    liaisons_ajoutees = 0
    if appliquer:
        for question, articles in resultat_liaisons["liaisons"]:
            question.articles.add(*articles)
            liaisons_ajoutees += len(articles)

    dates_a_synchroniser = trouver_dates_a_synchroniser()
    dates_synchronisees = 0
    if appliquer:
        for question, date_retenue in dates_a_synchroniser:
            question.date_derniere_verification = date_retenue
            question.save(
                update_fields=["date_derniere_verification", "modifie_le"]
            )
            dates_synchronisees += 1

    apres = compter_etat_corpus() if appliquer else avant
    return {
        "applique": bool(appliquer),
        "avant": avant,
        "apres": apres,
        "liaisons": {
            "questions_concernees": resultat_liaisons[
                "questions_concernees"
            ],
            "liaisons_a_ajouter": resultat_liaisons["liaisons_a_ajouter"],
            "liaisons_ajoutees": liaisons_ajoutees,
            "references_total": resultat_liaisons["references_total"],
            "references_protegees": resultat_liaisons[
                "references_protegees"
            ],
            "references_ignorees": resultat_liaisons[
                "references_ignorees"
            ],
            "ecarts_extraction": resultat_liaisons["ecarts_extraction"],
        },
        "dates": {
            "dates_a_synchroniser": len(dates_a_synchroniser),
            "dates_synchronisees": dates_synchronisees,
        },
    }
