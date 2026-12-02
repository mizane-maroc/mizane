"""Contexte de langue pour toutes les pages.

Sans ce processeur, les pages qui ne passent pas elles-mêmes la
langue (bibliothèque, modèles, pages corpus) retombent en français
alors que l'utilisateur a choisi une autre langue. Ici, la langue
mémorisée en session par le middleware est injectée partout, avec
les textes d'interface de l'en-tête.
"""

LANGUES_VALIDES = {"fr", "ar", "dar", "en"}


def langue_globale(request):
    langue = request.GET.get("langue") or request.session.get("langue")
    if langue not in LANGUES_VALIDES:
        langue = "fr"
    from parcours.views import TEXTES_ACCUEIL

    return {"langue": langue, "textes": TEXTES_ACCUEIL[langue]}
