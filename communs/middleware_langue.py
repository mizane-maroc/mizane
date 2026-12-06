"""Persistance du choix de langue : le paramètre ?langue= est gardé en session.

Sans ce middleware, choisir une langue ne vaut que pour la page courante :
la navigation suivante retombe en français. Ici, dès qu'une langue valide
est choisie, elle est mémorisée en session et réinjectée dans les requêtes
suivantes qui ne portent pas de paramètre langue explicite.
"""

LANGUES_VALIDES = {"fr", "ar", "dar", "en"}


class LanguePersistanteMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        langue = (request.GET.get("langue") or "").strip()
        if langue not in LANGUES_VALIDES and request.method == "POST":
            langue = (request.POST.get("langue") or "").strip()
        if langue in LANGUES_VALIDES:
            request.session["langue"] = langue
        elif "langue" not in request.GET:
            memorisee = request.session.get("langue")
            if memorisee in LANGUES_VALIDES:
                get = request.GET.copy()
                get["langue"] = memorisee
                request.GET = get
        return self.get_response(request)
