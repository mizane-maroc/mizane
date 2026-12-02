"""Page citoyenne Bibliotheque des textes: articles BO du corpus.

Le contenu principal suit la langue choisie (fr, ar, dar, en) :
titre, description, recherche et liste des domaines sont traduits.
Les noms de domaines reutilisent les traductions de l'accueil
(TRADUCTIONS_DOMAINES), avec repli sur nom_i18n puis le francais.
"""
from django.db.models import Count, Q
from django.shortcuts import render

from corpus.models import ArticleBO, Domaine

LANGUES_VALIDES = {"fr", "ar", "dar", "en"}

TEXTES_BIBLIOTHEQUE = {
    "fr": {
        "titre_page": "Bibliothèque des textes : Mizane",
        "titre": "Bibliothèque des textes",
        "description": "Les articles de loi du corpus Mizane, avec leur référence au Bulletin officiel. Seul le texte arabe du Bulletin officiel fait foi.",
        "placeholder": "Loi, article ou numéro de BO",
        "tous_domaines": "Tous les domaines",
        "chercher": "Chercher",
        "articles": "articles",
        "loi": "Loi",
        "article": "art.",
        "page": "page",
        "voir_texte": "Voir le texte et ses versions",
        "aucun": "Aucun article ne correspond à cette recherche.",
    },
    "ar": {
        "titre_page": "مكتبة النصوص : ميزان",
        "titre": "مكتبة النصوص",
        "description": "مواد القانون في مجموعة ميزان، مع مرجعها في الجريدة الرسمية. النص العربي للجريدة الرسمية وحده هو المعتمد.",
        "placeholder": "القانون أو المادة أو رقم الجريدة الرسمية",
        "tous_domaines": "كل المجالات",
        "chercher": "ابحث",
        "articles": "مادة",
        "loi": "القانون",
        "article": "المادة",
        "page": "الصفحة",
        "voir_texte": "شاهد النص ونسخه",
        "aucun": "لا توجد مادة تطابق هذا البحث.",
    },
    "dar": {
        "titre_page": "مكتبة النصوص : ميزان",
        "titre": "مكتبة النصوص",
        "description": "مواد القانون في مجموعة ميزان، مع المرجع ديالهم في الجريدة الرسمية. غير النص العربي ديال الجريدة الرسمية هو المعتمد.",
        "placeholder": "القانون ولا المادة ولا رقم الجريدة الرسمية",
        "tous_domaines": "كل المجالات",
        "chercher": "قلّب",
        "articles": "مادة",
        "loi": "القانون",
        "article": "المادة",
        "page": "الصفحة",
        "voir_texte": "شوف النص والنسخ ديالو",
        "aucun": "حتى مادة ما كتطابق هاد البحث.",
    },
    "en": {
        "titre_page": "Text library: Mizane",
        "titre": "Text library",
        "description": "The law articles of the Mizane corpus, with their Official Bulletin reference. Only the Arabic text of the Official Bulletin is authoritative.",
        "placeholder": "Law, article or BO number",
        "tous_domaines": "All domains",
        "chercher": "Search",
        "articles": "articles",
        "loi": "Law",
        "article": "art.",
        "page": "page",
        "voir_texte": "See the text and its versions",
        "aucun": "No article matches this search.",
    },
}


def _langue(request):
    langue = request.GET.get("langue") or request.session.get("langue")
    return langue if langue in LANGUES_VALIDES else "fr"


def _nom_domaine(domaine, langue):
    if langue == "fr":
        return domaine.nom
    traduit = (domaine.nom_i18n or {}).get(langue)
    if traduit:
        return traduit
    from parcours.views import TRADUCTIONS_DOMAINES

    return TRADUCTIONS_DOMAINES.get(domaine.nom, {}).get(langue, domaine.nom)


def page_bibliotheque(request):
    langue = _langue(request)
    recherche = (request.GET.get("q") or "").strip()
    domaine_slug = (request.GET.get("domaine") or "").strip()
    articles = ArticleBO.objects.select_related("domaine").all()
    if domaine_slug:
        articles = articles.filter(domaine__slug=domaine_slug)
    if recherche:
        articles = articles.filter(
            Q(loi_numero__icontains=recherche)
            | Q(loi_nom__icontains=recherche)
            | Q(article_numero__icontains=recherche)
            | Q(bo_numero__icontains=recherche)
        )
    domaines = Domaine.objects.annotate(nombre_articles=Count("articles"))
    for domaine in domaines:
        domaine.nom_affiche = _nom_domaine(domaine, langue)
    articles_page = list(articles[:100])
    for article in articles_page:
        if article.domaine:
            article.domaine.nom_affiche = _nom_domaine(article.domaine, langue)
    return render(
        request,
        "corpus/bibliotheque.html",
        {
            "articles": articles_page,
            "total_articles": articles.count(),
            "domaines": domaines,
            "recherche": recherche,
            "domaine_slug": domaine_slug,
            "langue": langue,
            "biblio": TEXTES_BIBLIOTHEQUE[langue],
        },
    )
