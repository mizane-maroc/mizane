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
    for francais, versions in _dictionnaire().items():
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


def _appliquer(texte, paires):
    if not texte or not paires:
        return texte
    correspondances = {}
    for francais, traduit in paires:
        correspondances.setdefault(francais, traduit)
    motif = re.compile(
        r"(?<!\w)(?:"
        + "|".join(re.escape(francais) for francais in correspondances)
        + r")(?!\w)"
    )
    return motif.sub(
        lambda correspondance: correspondances[correspondance.group(0)],
        texte,
    )


def _traduire_balise(balise, paires):
    def remplacer(match):
        prefixe = match.group(1)
        nom = prefixe.split("=", 1)[0].strip().lower()
        valeur = match.group(2)
        if nom not in ATTRIBUTS_TRADUISIBLES:
            return match.group(0)
        guillemet = valeur[0]
        interieur = _appliquer(valeur[1:-1], paires)
        return prefixe + guillemet + interieur + guillemet

    return ATTRIBUT.sub(remplacer, balise)


NOMBRES_GROUPES = re.compile(r"\d{1,3}(?: \d{3})+")


def _isoler_nombres(texte):
    return NOMBRES_GROUPES.sub(lambda m: "\u2066" + m.group(0) + "\u2069", texte)


def _traduire_html(segment, paires, isoler_nombres=False):
    morceaux = BALISE.split(segment)
    for index, morceau in enumerate(morceaux):
        if index % 2 == 1:
            morceaux[index] = _traduire_balise(morceau, paires)
        else:
            traduit = _appliquer(morceau, paires)
            morceaux[index] = _isoler_nombres(traduit) if isoler_nombres else traduit
    return "".join(morceaux)


class TraductionInterfaceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self._cache = {}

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
        if langue not in self._cache:
            self._cache[langue] = _remplacements(langue)
        segments = SEGMENTS_PROTEGES.split(contenu)
        for index, segment in enumerate(segments):
            if index % 2 == 1:
                if segment.lower().startswith("<script"):
                    for francais, traduit in self._cache[langue]:
                        if any(
                            marque in traduit
                            for marque in ("'", '"', "\\", "<", "\n", "\r")
                        ):
                            continue
                        if francais in segment:
                            segment = segment.replace(francais, traduit)
                    segments[index] = segment
                continue
            segments[index] = _traduire_html(
                segment, self._cache[langue], isoler_nombres=langue in {"ar", "dar"}
            )
        nouveau = "".join(segments)
        if nouveau != contenu:
            response.content = nouveau.encode(response.charset or "utf-8")
            if response.has_header("Content-Length"):
                response["Content-Length"] = str(len(response.content))
        return response
