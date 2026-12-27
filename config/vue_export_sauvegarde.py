"""Export temporaire de sauvegarde de la base (27 decembre 2026).

Decision de Moulay du 27 decembre 2026 : exporter la base Render
gratuite avant son expiration du 31 decembre 2026, tester la
restauration en isole, puis laisser la base expirer sans payer.
Endpoint temporaire, protege par jeton en en-tete compare en temps
constant a la variable MIZANE_EXPORT_TOKEN. A retirer apres export
reussi, avec la variable, puis redeployer.

Export par partie pour tenir dans la memoire du service gratuit :
partie=manifeste renvoie les comptes par modele en JSON, partie
egale a un libelle d'application renvoie le dumpdata de cette seule
application, compresse gzip, sans copie intermediaire complete.
"""
import gzip
import hmac
import io
import os

from django.apps import apps
from django.core import serializers
from django.core.management import call_command
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET

# Exclusions justifiees : sessions ephemeres, types de contenu et
# journal admin recrees par les migrations, sans valeur metier.
EXCLUSIONS = ("contenttypes", "sessions", "admin.logentry")


def _applications_exportables():
    libelles = []
    for config in apps.get_app_configs():
        if config.label in EXCLUSIONS:
            continue
        if any(
            modele._meta.label_lower not in EXCLUSIONS
            for modele in config.get_models()
        ):
            libelles.append(config.label)
    return libelles


@require_GET
def export_sauvegarde(request):
    attendu = os.environ.get("MIZANE_EXPORT_TOKEN", "")
    recu = request.headers.get("X-Mizane-Export-Token", "")
    if not attendu or not hmac.compare_digest(recu, attendu):
        raise Http404

    partie = request.GET.get("partie", "")
    if partie == "manifeste":
        manifeste = {}
        for modele in apps.get_models():
            etiquette = modele._meta.label_lower
            if etiquette.split(".")[0] in EXCLUSIONS or etiquette in EXCLUSIONS:
                continue
            manifeste[etiquette] = modele.objects.count()
        return JsonResponse(
            {
                "applications": _applications_exportables(),
                "manifeste": manifeste,
            }
        )

    if "." in partie:
        # Tranche d un seul modele, pour les gros modeles du corpus :
        # partie=corpus.articlebo, debut et limite en parametres.
        try:
            modele = apps.get_model(partie)
        except (LookupError, ValueError):
            raise Http404
        if modele is None or partie in EXCLUSIONS:
            raise Http404
        try:
            debut = max(0, int(request.GET.get("debut", "0")))
            limite = min(2000, max(1, int(request.GET.get("limite", "1000"))))
        except ValueError:
            raise Http404
        objets = modele.objects.order_by("pk")[debut : debut + limite]
        texte = serializers.serialize(
            "json",
            objets,
            use_natural_foreign_keys=True,
            use_natural_primary_keys=True,
        )
        reponse = HttpResponse(
            gzip.compress(texte.encode("utf-8")),
            content_type="application/gzip",
        )
        reponse["Content-Disposition"] = (
            'attachment; filename="mizane-sauvegarde-2026-12-27-%s-%d.json.gz"'
            % (partie, debut)
        )
        return reponse

    if partie not in _applications_exportables():
        raise Http404

    tampon = io.StringIO()
    call_command(
        "dumpdata",
        partie,
        exclude=list(EXCLUSIONS),
        natural_foreign=True,
        natural_primary=True,
        stdout=tampon,
    )
    reponse = HttpResponse(
        gzip.compress(tampon.getvalue().encode("utf-8")),
        content_type="application/gzip",
    )
    reponse["Content-Disposition"] = (
        'attachment; filename="mizane-sauvegarde-2026-12-27-%s.json.gz"'
        % partie
    )
    return reponse
