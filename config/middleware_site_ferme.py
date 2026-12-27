"""Fermeture temporaire du site public (decision de Moulay, 19 decembre 2026).

Quand MIZANE_SITE_PUBLIC_FERME est actif, un visiteur sans connexion
ne voit aucun contenu Mizane : page minimale de fermeture. Les
utilisateurs connectes gardent leur acces normal. Reversible par la
variable d'environnement, sans suppression de donnees.
"""
from django.conf import settings
from django.http import HttpResponse

CHEMINS_AUTORISES = (
    "/sante/",
    "/static/",
    "/favicon.ico",
    "/comptes/se-connecter/",
    "/comptes/connexion/",
    "/comptes/mot-de-passe-oublie/",
    # Temporaire, sauvegarde du 27 decembre 2026, protege par jeton,
    # a retirer apres export reussi.
    "/export-sauvegarde-2026-12-27/",
)

PAGE_FERMEE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Mizane</title>
<style>
body { font-family: system-ui, sans-serif; background: #0b1220;
       color: #e8ecf4; display: flex; min-height: 100vh; margin: 0;
       align-items: center; justify-content: center; }
main { text-align: center; padding: 2rem; }
h1 { font-size: 2rem; margin-bottom: 0.5rem; }
a { color: #d4af37; }
</style>
</head>
<body>
<main>
<h1>Mizane</h1>
<p>Site temporairement ferme au public.</p>
<p><a href="/comptes/se-connecter/">Se connecter</a></p>
</main>
</body>
</html>
"""


class SitePublicFermeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "MIZANE_SITE_PUBLIC_FERME", False):
            utilisateur = getattr(request, "user", None)
            connecte = bool(
                utilisateur is not None and utilisateur.is_authenticated
            )
            if not connecte and not request.path.startswith(
                CHEMINS_AUTORISES
            ):
                reponse = HttpResponse(
                    PAGE_FERMEE, status=503, content_type="text/html"
                )
                reponse["Retry-After"] = "86400"
                return reponse
        return self.get_response(request)
