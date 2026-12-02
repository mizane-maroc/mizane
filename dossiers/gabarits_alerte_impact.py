import re

from parcours.services import contenu_miroir_interdit

LANGUES_SUPPORTEES = ("fr", "ar", "dar", "en")

_GABARITS_TITRE = {
    "fr": (
        "Mise à jour BO publiée : {domaine} ({nature}), "
        "articles {articles}"
    ),
    "ar": (
        "نشر تحديث في الجريدة الرسمية : {domaine} ({nature})، "
        "الفصول {articles}"
    ),
    "dar": (
        "تحديث منشور فالجريدة الرسمية : {domaine} ({nature})، "
        "الفصول {articles}"
    ),
    "en": (
        "Official Gazette update published: {domaine} ({nature}), "
        "articles {articles}"
    ),
}

# Corps de base sans liens : valide par le garde-fou anti-motifs
# avant injection des URLs (qui peuvent contenir l'annee du BO).
_GABARITS_CORPS_BASE = {
    "fr": (
        "Constat factuel uniquement. Domaine : {domaine}. "
        "Nature du changement : {nature}. Articles concernés : "
        "{articles}."
    ),
    "ar": (
        "معطى وقائعي فقط. المجال: {domaine}. طبيعة التغيير: "
        "{nature}. الفصول المعنية: {articles}."
    ),
    "dar": (
        "معطى واقعي فقط. المجال: {domaine}. نوع التغيير: "
        "{nature}. الفصول اللي فيها التغيير: {articles}."
    ),
    "en": (
        "Factual notice only. Domain: {domaine}. Change type: "
        "{nature}. Affected articles: {articles}."
    ),
}

_GABARITS_LIENS = {
    "fr": (
        " Texte officiel : {url_officiel}. "
        "Comparatif avant / après publié : {url_avant_apres}."
    ),
    "ar": (
        " النص الرسمي: {url_officiel}. "
        "مقارنة قبل / بعد المنشورة: {url_avant_apres}."
    ),
    "dar": (
        " النص الرسمي: {url_officiel}. "
        "مقارنة قبل / بعد المنشورة: {url_avant_apres}."
    ),
    "en": (
        " Official text: {url_officiel}. "
        "Published before / after view: {url_avant_apres}."
    ),
}

_LABELS_NATURE = {
    "modifie": {
        "fr": "modifié",
        "ar": "معدّل",
        "dar": "مبدل",
        "en": "modified",
    },
    "ajoute": {
        "fr": "ajouté",
        "ar": "مضاف",
        "dar": "مضاف",
        "en": "added",
    },
    "abroge": {
        "fr": "abrogé",
        "ar": "منسوخ",
        "dar": "ملغى",
        "en": "repealed",
    },
}

_MOTIFS_CONSEIL_INTERDITS = [
    re.compile(r"\bvous devez\b", re.IGNORECASE),
    re.compile(r"\bil faut que vous\b", re.IGNORECASE),
    re.compile(r"\bconseil personnalis\w*", re.IGNORECASE),
    re.compile(r"\bje vous recommande\b", re.IGNORECASE),
    re.compile(r"\bvotre affaire va\b", re.IGNORECASE),
    re.compile(r"\bvotre dossier gagner\w*", re.IGNORECASE),
]


class ErreurLibelleAlerteInterdit(Exception):
    """Levee si un libelle contient un motif interdit."""


def valider_libelle_deterministe(texte):
    interdits_miroir = contenu_miroir_interdit(texte)
    if interdits_miroir:
        raise ErreurLibelleAlerteInterdit(
            f"Motif Miroir interdit detecte : {interdits_miroir}"
        )

    for motif in _MOTIFS_CONSEIL_INTERDITS:
        trouve = motif.search(texte or "")
        if trouve:
            raise ErreurLibelleAlerteInterdit(
                f"Formulation de conseil interdite : {trouve.group(0)}"
            )


def construire_libelles_4_langues(
    *,
    nom_domaine,
    nature_changement,
    articles_touches,
    url_texte_officiel,
    url_avant_apres,
):
    articles_str = (
        ", ".join(str(a) for a in articles_touches)
        if articles_touches
        else "-"
    )
    url_off = url_texte_officiel or "-"
    url_av_ap = url_avant_apres or "-"

    titres = {}
    corps = {}

    for langue in LANGUES_SUPPORTEES:
        nature_label = _LABELS_NATURE[nature_changement][langue]
        ctx_base = {
            "domaine": nom_domaine,
            "nature": nature_label,
            "articles": articles_str,
        }
        titre = _GABARITS_TITRE[langue].format(**ctx_base)
        corps_base = _GABARITS_CORPS_BASE[langue].format(**ctx_base)

        # Validation des libelles sans les URLs (evite les faux positifs
        # sur l'annee presente dans l'URL du BO).
        valider_libelle_deterministe(titre)
        valider_libelle_deterministe(corps_base)

        suffixe_liens = _GABARITS_LIENS[langue].format(
            url_officiel=url_off,
            url_avant_apres=url_av_ap,
        )
        titres[langue] = titre
        corps[langue] = f"{corps_base}{suffixe_liens}"

    return titres, corps
