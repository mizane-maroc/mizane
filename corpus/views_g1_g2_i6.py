"""Vues des pages G1 (article texte en vigueur a date + diff) et G2 (graphe question, lot I, I6)."""

from datetime import date

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_GET

from communs.constantes import LANGUES, LANGUE_FR
from corpus.models import ArticleBO, QuestionVerifiee
from corpus.services_diff_version_g1 import (
    comparer_article_a_deux_dates,
    reconstruire_texte_en_vigueur_a_date,
)
from corpus.services_graphe_liens_g2 import construire_graphe_liens_question


def _texte_ui_i6(titre):
    """Libelles simples en francais pour les pages G1 et G2."""
    return {
        "titre": titre,
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


def _avertissement_langue(langue):
    """Retourne l'avertissement configure selon la langue."""
    return (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )


def _date_iso_ou_defaut(valeur, defaut):
    """Convertit une chaine ISO AAAA-MM-JJ en objet date ou renvoie defaut."""
    texte = str(valeur or "").strip()
    if not texte:
        return defaut, None
    try:
        return date.fromisoformat(texte), None
    except ValueError:
        return defaut, f"Format de date invalide : {texte} (attendu : AAAA-MM-JJ)."


@require_GET
def page_article_version_diff_g1(request, article_id):
    """Page G1 : affiche le texte d'un ArticleBO en vigueur a une date et le diff entre deux dates."""
    langue = (request.GET.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = _avertissement_langue(langue)
    article = (
        ArticleBO.objects.select_related("domaine")
        .filter(pk=article_id)
        .first()
    )
    if article is None:
        return render(
            request,
            "corpus/article_version_diff_g1.html",
            {
                "t": _texte_ui_i6("Version et diff d'article (G1)"),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_message": "Article introuvable.",
                "article": None,
                "date_cible_str": "",
                "date_avant_str": "",
                "date_apres_str": "",
                "etat_date": None,
                "comparaison": None,
            },
            status=404,
        )

    aujourd_hui = date.today()
    date_cible_str = (request.GET.get("date_cible") or "").strip()
    date_avant_str = (request.GET.get("date_avant") or "").strip()
    date_apres_str = (request.GET.get("date_apres") or "").strip()

    erreurs = []
    date_cible, err_cible = _date_iso_ou_defaut(date_cible_str, aujourd_hui)
    if err_cible:
        erreurs.append(err_cible)

    date_avant, err_avant = _date_iso_ou_defaut(date_avant_str, date_cible)
    if err_avant:
        erreurs.append(err_avant)

    date_apres, err_apres = _date_iso_ou_defaut(date_apres_str, aujourd_hui)
    if err_apres:
        erreurs.append(err_apres)

    etat_date = None
    comparaison = None
    if not erreurs:
        etat_date = reconstruire_texte_en_vigueur_a_date(article, date_cible)
        comparaison = comparer_article_a_deux_dates(
            article,
            date_avant=date_avant,
            date_apres=date_apres,
        )

    contexte = {
        "t": _texte_ui_i6("Version et diff d'article (G1)"),
        "langue": langue,
        "langues": LANGUES,
        "avertissement": avertissement,
        "erreur_message": " ".join(erreurs) if erreurs else None,
        "article": article,
        "date_cible_str": date_cible_str or date_cible.isoformat(),
        "date_avant_str": date_avant_str or date_avant.isoformat(),
        "date_apres_str": date_apres_str or date_apres.isoformat(),
        "etat_date": etat_date,
        "comparaison": comparaison,
    }
    return render(request, "corpus/article_version_diff_g1.html", contexte)


@require_GET
def page_graphe_question_g2(request, question_id):
    """Page G2 : affiche le graphe des liens juridiques d'une QuestionVerifiee (donnees du service)."""
    langue = (request.GET.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = _avertissement_langue(langue)
    question = (
        QuestionVerifiee.objects.select_related("domaine")
        .filter(pk=question_id)
        .first()
    )
    if question is None:
        return render(
            request,
            "corpus/graphe_question_g2.html",
            {
                "t": _texte_ui_i6("Graphe juridique de la question (G2)"),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_message": "Question introuvable.",
                "question": None,
                "graphe": None,
            },
            status=404,
        )

    graphe = construire_graphe_liens_question(question, langue=langue)

    contexte = {
        "t": _texte_ui_i6("Graphe juridique de la question (G2)"),
        "langue": langue,
        "langues": LANGUES,
        "avertissement": avertissement,
        "erreur_message": None,
        "question": question,
        "graphe": graphe,
    }
    return render(request, "corpus/graphe_question_g2.html", contexte)
