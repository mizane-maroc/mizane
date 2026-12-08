"""Traduction des pages internes selon la langue choisie.

Les gabarits internes portent encore leurs libelles en francais. Ce
middleware applique le dictionnaire d'interface aux reponses HTML
quand la langue choisie est arabe, darija ou anglais. Il ne traduit
pas le contenu juridique du corpus : seules les chaines d'interface
connues sont remplacees, hors scripts et styles.
"""

import html
import re

LANGUES_TRADUITES = {"ar", "dar", "en"}
SEGMENTS_PROTEGES = re.compile(
    r"(<script\b.*?</script>|<style\b.*?</style>|<span\b[^>]*data-sans-traduction[^>]*>.*?</span>)",
    re.S | re.I,
)
BALISE = re.compile(r"(<[^>]+>)")
ATTRIBUT = re.compile(
    r"([A-Za-z_:][-A-Za-z0-9_:.]*\s*=\s*)(\"[^\"]*\"|'[^']*')"
)
ATTRIBUTS_TRADUISIBLES = {"alt", "aria-label", "placeholder", "title"}
PHRASE_EXACTE_HORS_LIGNE = (
    "Ce qui n'est pas téléchargé n'est pas disponible hors ligne."
)


def _dictionnaire():
    from communs.traductions_interface import TRADUCTIONS_INTERFACE

    traductions = {}

    def ajouter(francais, versions):
        if not isinstance(francais, str) or not isinstance(versions, dict):
            return
        cle = " ".join(francais.split())
        if len(cle) < 2:
            return
        cible = traductions.setdefault(cle, {})
        for langue in ("ar", "dar", "en"):
            valeur = versions.get(langue)
            if isinstance(valeur, str) and valeur.strip():
                cible[langue] = valeur

    from parcours.views import (
        TEXTES_ACCUEIL,
        TRADUCTIONS_ACCUEIL,
        TRADUCTIONS_DOMAINES,
    )

    for cle, francais in TEXTES_ACCUEIL["fr"].items():
        ajouter(
            francais,
            {
                "ar": TEXTES_ACCUEIL["ar"].get(cle),
                "dar": TEXTES_ACCUEIL["dar"].get(cle),
                "en": TEXTES_ACCUEIL["en"].get(cle),
            },
        )
    for francais, versions in TRADUCTIONS_ACCUEIL.items():
        ajouter(francais, versions)
    for francais, versions in TRADUCTIONS_DOMAINES.items():
        ajouter(francais, versions)

    from corpus.views_bibliotheque import TEXTES_BIBLIOTHEQUE

    for cle, francais in TEXTES_BIBLIOTHEQUE["fr"].items():
        ajouter(
            francais,
            {
                "ar": TEXTES_BIBLIOTHEQUE["ar"].get(cle),
                "dar": TEXTES_BIBLIOTHEQUE["dar"].get(cle),
                "en": TEXTES_BIBLIOTHEQUE["en"].get(cle),
            },
        )

    from recherche.textes import TEXTES

    for versions in TEXTES.values():
        ajouter(versions.get("fr"), versions)

    for francais, versions in TRADUCTIONS_INTERFACE.items():
        ajouter(francais, versions)
    traductions.pop(PHRASE_EXACTE_HORS_LIGNE, None)
    return traductions


def _remplacements(langue):
    paires = []
    for francais, versions in _dictionnaire_memoire().items():
        traduit = versions.get(langue)
        if not traduit or traduit == francais:
            continue
        variantes = {
            francais,
            html.escape(francais, quote=True),
            html.escape(francais, quote=False),
        }
        for variante in variantes:
            if variante:
                paires.append((variante, traduit))
    return sorted(paires, key=lambda paire: len(paire[0]), reverse=True)


# Lot 1 (2026-12-07), performance : l'ancienne version compilait
# l'expression reguliere geante (3 282 cles) a chaque appel de
# _appliquer, donc a chaque morceau de texte de chaque page, et
# reconstruisait le dictionnaire a chaque langue. Resultat : une
# page en arabe ou en anglais prenait 30 a 40 secondes en local.
# Le motif est desormais compile une seule fois par langue et mis
# en cache au niveau du module (pas de l'instance du middleware,
# qui peut etre recreee a chaque requete) : chaque rendu ne fait
# plus qu'un seul passage par morceau de texte. Les traductions
# produites sont identiques : meme dictionnaire, memes paires,
# meme ordre (plus longue cle d'abord).
_DICTIONNAIRE_CACHE = None
_MOTEURS = {}


def _dictionnaire_memoire():
    global _DICTIONNAIRE_CACHE
    if _DICTIONNAIRE_CACHE is None:
        _DICTIONNAIRE_CACHE = _dictionnaire()
    return _DICTIONNAIRE_CACHE


def _moteur(langue):
    """Motif compile et correspondances pour une langue, en cache.

    Renvoie (motif, correspondances) ou (None, {}) quand il n'y a
    rien a traduire. Le tri par longueur decroissante garde la
    correspondance la plus longue en priorite dans l'alternance.
    """
    moteur = _MOTEURS.get(langue)
    if moteur is not None:
        return moteur
    correspondances = {}
    for francais, traduit in _remplacements(langue):
        correspondances.setdefault(francais, traduit)
    if not correspondances:
        moteur = (None, {})
    else:
        motif = re.compile(
            r"(?<!\w)(?:"
            + "|".join(
                re.escape(francais) for francais in correspondances
            )
            + r")(?!\w)"
        )
        moteur = (motif, correspondances)
    _MOTEURS[langue] = moteur
    return moteur


_LIEN_OU_FICHIER = re.compile(
    r"[^\s<>\"']*(?:https?://|www\.|@)[^\s<>\"']*"
    r"|[^\s<>\"']+\.(?:pdf|html?|ar|fr|en|ma|com|gov|net|org|jpg|jpeg|png|gif|mp3|mp4|docx?|xlsx?|zip)"
    r"(?=[\s<>\"'.,;:!?)]|$)"
)


_TLD_DOMAINE = frozenset(
    {
        "ma",
        "com",
        "net",
        "org",
        "gov",
        "fr",
        "ar",
        "en",
        "eu",
        "info",
        "io",
        "co",
    }
)
_DOMAINE_ENTRE_PARENTHESES = re.compile(
    r"^\([\w-]+(?:\.[\w-]+)*\.([A-Za-z]{2,})\)?$"
)


def _proteger_liens(texte):
    """Remplace chaque lien ou nom de fichier visible par une
    marque neutre, pour que le dictionnaire ne traduise jamais un
    mot a l'interieur d'une URL (ex. loi-18-12-accidents-du-travail
    .ar.pdf ne doit pas devenir law-...-employment.ar.pdf).
    Renvoie (texte protege, {marque: original}).

    Exception : une mention de domaine entre parentheses, ex.
    (sgg.gov.ma), n'est pas un lien cliquable, c'est de la prose.
    La masquer casse les cles de phrase entiere qui la contiennent
    (ex. le badge « 100% sourcé au Bulletin officiel (sgg.gov.ma)
    | Zéro IA inventée » ne gardait que « Bulletin officiel »
    traduit en arabe). Les courriels et les fichiers entre
    parentheses restent proteges.
    """
    proteges = {}

    def proteger(match):
        token = match.group(0)
        if "://" not in token and "/" not in token:
            correspondance = _DOMAINE_ENTRE_PARENTHESES.match(token)
            if (
                correspondance
                and correspondance.group(1).lower() in _TLD_DOMAINE
            ):
                return token
        marque = "\x00" + chr(0xE000 + len(proteges)) + "\x01"
        proteges[marque] = match.group(0)
        return marque

    return _LIEN_OU_FICHIER.sub(proteger, texte), proteges


def _restaurer_liens(texte, proteges):
    for marque, original in proteges.items():
        texte = texte.replace(marque, original)
    return texte


def _appliquer(texte, langue):
    if not texte:
        return texte
    motif, correspondances = _moteur(langue)
    if motif is None:
        return texte
    texte, proteges = _proteger_liens(texte)
    traduit = motif.sub(
        lambda correspondance: correspondances[correspondance.group(0)],
        texte,
    )
    return _restaurer_liens(traduit, proteges)


_MARQUES_SCRIPT_DANGEREUSES = ("'", '"', "\\", "<", "\n", "\r")


def _appliquer_script(texte, langue):
    """Traduction d'un bloc <script> en un seul passage.

    Seules les traductions sans guillemet, sans barre oblique
    inversee, sans chevron ni retour a la ligne sont appliquees,
    comme avant : les autres sont laissees en francais pour ne
    pas casser le JavaScript.
    """
    if not texte:
        return texte
    motif, correspondances = _moteur(langue)
    if motif is None:
        return texte

    def remplacer(correspondance):
        traduit = correspondances[correspondance.group(0)]
        if any(marque in traduit for marque in _MARQUES_SCRIPT_DANGEREUSES):
            return correspondance.group(0)
        return traduit

    texte, proteges = _proteger_liens(texte)
    traduit = motif.sub(remplacer, texte)
    return _restaurer_liens(traduit, proteges)


def _traduire_balise(balise, langue):
    def remplacer(match):
        prefixe = match.group(1)
        nom = prefixe.split("=", 1)[0].strip().lower()
        valeur = match.group(2)
        if nom not in ATTRIBUTS_TRADUISIBLES:
            return match.group(0)
        guillemet = valeur[0]
        interieur = _appliquer(valeur[1:-1], langue)
        return prefixe + guillemet + interieur + guillemet

    return ATTRIBUT.sub(remplacer, balise)


NOMBRES_GROUPES = re.compile(r"\d{1,3}(?: \d{3})+")


def _isoler_nombres(texte):
    return NOMBRES_GROUPES.sub(lambda m: "\u2066" + m.group(0) + "\u2069", texte)


def _traduire_html(segment, langue, isoler_nombres=False):
    morceaux = BALISE.split(segment)
    for index, morceau in enumerate(morceaux):
        if index % 2 == 1:
            morceaux[index] = _traduire_balise(morceau, langue)
        else:
            traduit = _appliquer(morceau, langue)
            morceaux[index] = _isoler_nombres(traduit) if isoler_nombres else traduit
    return "".join(morceaux)


class TraductionInterfaceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        langue = request.GET.get("langue") or request.session.get("langue")
        if langue not in LANGUES_TRADUITES:
            return response
        if getattr(response, "streaming", False):
            return response
        type_contenu = response.get("Content-Type", "")
        if "text/html" not in type_contenu:
            return response
        try:
            contenu = response.content.decode(response.charset or "utf-8")
        except (UnicodeDecodeError, LookupError):
            return response
        segments = SEGMENTS_PROTEGES.split(contenu)
        for index, segment in enumerate(segments):
            if index % 2 == 1:
                if segment.lower().startswith("<script"):
                    segments[index] = _appliquer_script(segment, langue)
                continue
            segments[index] = _traduire_html(
                segment, langue, isoler_nombres=langue in {"ar", "dar"}
            )
        nouveau = "".join(segments)
        if nouveau != contenu:
            response.content = nouveau.encode(response.charset or "utf-8")
            if response.has_header("Content-Length"):
                response["Content-Length"] = str(len(response.content))
        return response
