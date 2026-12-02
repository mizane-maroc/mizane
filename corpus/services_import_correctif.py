"""Correctifs deterministes de l'importateur du corpus (resolution par segment, plages/exclusions, protection BO)."""

from dataclasses import dataclass
import re

from django.db import transaction

from corpus.models import ArticleBO, QuestionVerifiee


_RE_LOI = re.compile(
    r"\b(?:loi|dahir(?:\s+portant\s+loi)?)\s*(?:n[°o]\s*)?([0-9]{1,3}(?:\s*[-–—/]\s*[0-9]{1,3})?)\b",
    re.IGNORECASE,
)

_RE_MARQUEUR_ART_POINT = re.compile(
    r"\b(art(?:icles?)?)\.(?=\s*(?:[0-9]|$))",
    re.IGNORECASE,
)

_JETON_ART_POINT = "XARTPOINTX"
_RE_RESTAURER_ART_POINT = re.compile(
    r"XARTPOINTX",
    re.IGNORECASE,
)

_RE_EXCLUSION_SEGMENT = re.compile(
    r"\b(?:hors\s+champ|non\s+applicable|ne\s+s['’]applique\s+pas|ecart[ée]e?|exclu[es]?|sauf\s+l['’]?article|a\s+l['’]?exclusion\s+d[eu]|ne\s+vise\s+pas|sans\s+lien\s+avec)\b",
    re.IGNORECASE,
)

_RE_ARTICLE_EXCLUS_LOCALE = re.compile(
    r"\b(?:hors\s+champ|non\s+applicable|ne\s+s['’]applique\s+pas|ecart[ée]e?|exclu[es]?|ne\s+vise\s+pas)\s+(?:l['’]?\s*)?(?:art(?:icle)?\.?\s*)([0-9]+(?:\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?(?:\s*(?:[-–—]|au|a|à)\s*(?:art(?:icle)?\.?\s*)?[0-9]+(?:\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?)?)",
    re.IGNORECASE,
)

_RE_PLAGE_ARTICLES = re.compile(
    r"\b(?:art(?:icles?)?\.?\s*)([0-9]+(?:\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?)\s*(?:[-–—]|au|a|à)\s*(?:art(?:icle)?\.?\s*)?([0-9]+(?:\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?)\b",
    re.IGNORECASE,
)

_RE_ARTICLE_ISOLE = re.compile(
    r"\b(?:art(?:icles?)?\.?\s*)([0-9]+(?:\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?)\b",
    re.IGNORECASE,
)

_RE_SUFFIXE_NUM = re.compile(r"^([0-9]+)(?:\s+([a-z]+))?$", re.IGNORECASE)


@dataclass(frozen=True)
class ReferenceArticleResolu:
    """Reference d'article resolue pour un segment de texte."""

    loi_numero: str
    article_numero: str
    exclue: bool = False
    issue_de_plage: bool = False


def normaliser_loi_numero(valeur):
    """Normalise un numero de loi (ex. '07-03' -> '7-3', ' 18 - 12 ' -> '18-12')."""
    texte = str(valeur or "").strip()
    if not texte:
        return ""
    texte = re.sub(r"\s*[-–—/]\s*", "-", texte)
    segments = [s.strip() for s in re.split(r"[-.]", texte) if s != ""]
    try:
        return "-".join(str(int(s)) for s in segments)
    except ValueError:
        return "-".join(segments)


def normaliser_article_numero(valeur):
    """Normalise un numero d'article (ex. '61' ou '59 bis 11')."""
    texte = str(valeur or "").strip().lower()
    if not texte:
        return ""
    texte = re.sub(r"\s*[-–—]\s*", "-", texte)
    texte = re.sub(r"\s+", " ", texte)
    return texte


def _decomposer_borne(borne_str):
    """Extrait (entier, suffixe_optionnel) d'une borne d'article."""
    nettoye = normaliser_article_numero(borne_str)
    match = _RE_SUFFIXE_NUM.match(nettoye)
    if not match:
        return None, ""
    return int(match.group(1)), (match.group(2) or "")


def expanser_plage_articles(debut_str, fin_str, max_etendue=200):
    """Decompose une plage d'articles (ex. '61' et '62') en numeros individuels."""
    num_debut, suf_debut = _decomposer_borne(debut_str)
    num_fin, suf_fin = _decomposer_borne(fin_str)
    if num_debut is None or num_fin is None:
        return [normaliser_article_numero(debut_str), normaliser_article_numero(fin_str)]
    if num_fin < num_debut or (num_fin - num_debut) > max_etendue:
        return [normaliser_article_numero(debut_str), normaliser_article_numero(fin_str)]
    if num_debut == num_fin:
        candidats = [normaliser_article_numero(debut_str), normaliser_article_numero(fin_str)]
        return list(dict.fromkeys([c for c in candidats if c]))

    resultats = []
    for n in range(num_debut, num_fin + 1):
        if n == num_debut and suf_debut:
            resultats.append(f"{n} {suf_debut}")
        elif n == num_fin and suf_fin:
            resultats.append(f"{n} {suf_fin}")
        else:
            resultats.append(str(n))
    return resultats


def _extraire_articles_exclus_segment(segment):
    """Retourne l'ensemble des numeros d'articles explicitement exclus dans un segment."""
    exclus = set()
    for match in _RE_ARTICLE_EXCLUS_LOCALE.finditer(segment):
        cible = match.group(1)
        plage_match = _RE_PLAGE_ARTICLES.search(cible)
        if plage_match:
            for art in expanser_plage_articles(plage_match.group(1), plage_match.group(2)):
                exclus.add(normaliser_article_numero(art))
        else:
            exclus.add(normaliser_article_numero(cible))
    return exclus


def _decouper_segments_proteges(texte):
    """Protege 'art.' avant decoupage sur [.;] puis restaure 'art.' dans chaque segment."""
    texte_protege = _RE_MARQUEUR_ART_POINT.sub(
        lambda m: f"{m.group(1)}{_JETON_ART_POINT}",
        str(texte),
    )
    bruts = [seg.strip() for seg in re.split(r"(?:[\r\n]+|[.;]+)", texte_protege) if seg and seg.strip()]
    return [
        _RE_RESTAURER_ART_POINT.sub(".", seg).strip()
        for seg in bruts
    ]


def resoudre_references_par_segment(texte, loi_par_defaut=""):
    """Resout les references d'articles segment par segment sans propage aveugle d'une loi secondaire.

    Protege l'abreviation 'art.' avant le decoupage en segments, decompose les
    plages d'articles et marque les articles explicitement exclus dans le segment.
    """
    if not texte:
        return []

    loi_base = normaliser_loi_numero(loi_par_defaut)
    segments = _decouper_segments_proteges(texte)

    references = []
    vus = set()

    for segment in segments:
        lois_segment = [
            normaliser_loi_numero(m.group(1))
            for m in _RE_LOI.finditer(segment)
            if normaliser_loi_numero(m.group(1))
        ]
        # Rattachement local au segment : premiere loi du segment si presente,
        # sinon loi par defaut fournie.
        loi_segment = lois_segment[0] if lois_segment else loi_base

        exclus_segment = _extraire_articles_exclus_segment(segment)
        segment_a_negation = bool(_RE_EXCLUSION_SEGMENT.search(segment))

        positions_couvertes = []
        for match in _RE_PLAGE_ARTICLES.finditer(segment):
            positions_couvertes.append((match.start(), match.end()))
            for art_num in expanser_plage_articles(match.group(1), match.group(2)):
                art_norm = normaliser_article_numero(art_num)
                if not art_norm:
                    continue
                est_exclu = art_norm in exclus_segment or segment_a_negation
                cle = (loi_segment, art_norm, est_exclu, True)
                if cle not in vus:
                    vus.add(cle)
                    references.append(
                        ReferenceArticleResolu(
                            loi_numero=loi_segment,
                            article_numero=art_norm,
                            exclue=est_exclu,
                            issue_de_plage=True,
                        )
                    )

        for match in _RE_ARTICLE_ISOLE.finditer(segment):
            debut, fin = match.start(), match.end()
            if any(d <= debut and fin <= f for d, f in positions_couvertes):
                continue
            art_norm = normaliser_article_numero(match.group(1))
            if not art_norm:
                continue
            est_exclu = art_norm in exclus_segment or segment_a_negation
            cle = (loi_segment, art_norm, est_exclu, False)
            if cle not in vus:
                vus.add(cle)
                references.append(
                    ReferenceArticleResolu(
                        loi_numero=loi_segment,
                        article_numero=art_norm,
                        exclue=est_exclu,
                        issue_de_plage=False,
                    )
                )

    return references


def article_est_verifie_bo(article):
    """Critere strict : un ArticleBO est protege si et seulement s'il porte
    un bo_numero non vide ET une date_verification renseignee."""
    if article is None:
        return False
    bo_num = str(getattr(article, "bo_numero", "") or "").strip()
    date_verif = getattr(article, "date_verification", None)
    return bool(bo_num and date_verif is not None)


def _resoudre_articles_cibles(articles_extraits):
    """Normalise une liste d'instances ArticleBO ou d'identifiants (int / ArticleBO)
    en liste ordonnee et deduplicee d'instances ArticleBO."""
    if not articles_extraits:
        return []

    objets = []
    ids_a_charger = []
    for item in articles_extraits:
        if isinstance(item, ArticleBO):
            objets.append(item)
        elif item is not None:
            try:
                ids_a_charger.append(int(item))
            except (TypeError, ValueError):
                continue

    par_id = {art.id: art for art in objets if art.pk is not None}
    if ids_a_charger:
        manquants = [i for i in ids_a_charger if i not in par_id]
        if manquants:
            for art in ArticleBO.objects.filter(pk__in=manquants):
                par_id[art.id] = art

    resultat = []
    vus_ids = set()
    for item in articles_extraits:
        if isinstance(item, ArticleBO):
            art = item
        elif item is not None:
            try:
                art = par_id.get(int(item))
            except (TypeError, ValueError):
                art = None
        else:
            art = None
        if art is not None and art.pk is not None and art.pk not in vus_ids:
            vus_ids.add(art.pk)
            resultat.append(art)

    return resultat


@transaction.atomic
def synchroniser_liaisons_question_protegees(question, articles_extraits):
    """Met a jour question.articles sans re-resoudre le texte brut :
    liaisons finales = articles_extraits U (liaisons_actuelles n articles_proteges_bo).
    """
    if not isinstance(question, QuestionVerifiee):
        raise ValueError("Une QuestionVerifiee existante est requise.")

    cibles = _resoudre_articles_cibles(articles_extraits)
    ids_extraits = {art.pk for art in cibles}

    actuels = list(question.articles.all())
    proteges_actuels = [art for art in actuels if article_est_verifie_bo(art)]
    ids_proteges = {art.pk for art in proteges_actuels}

    ids_finaux = ids_extraits | ids_proteges

    for art in actuels:
        if art.pk not in ids_finaux:
            question.articles.remove(art)

    ids_deja_lies = {art.pk for art in actuels}
    for art in cibles:
        if art.pk not in ids_deja_lies:
            question.articles.add(art)

    return list(question.articles.order_by("loi_numero", "article_numero", "id"))
