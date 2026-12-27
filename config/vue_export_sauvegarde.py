"""Export temporaire de sauvegarde de la base (27 decembre 2026).

Decision de Moulay du 27 decembre 2026 : exporter la base Render
gratuite avant son expiration du 31 decembre 2026, tester la
restauration en isole, puis laisser la base expirer sans payer.
Endpoint temporaire, protege par jeton en en-tete compare en temps
constant a la variable MIZANE_EXPORT_TOKEN. A retirer apres export
reussi, avec la variable, puis redeployer.
"""
import gzip
import hmac
import io
import json
import os

from django.apps import apps
from django.core.management import call_command
from django.http import Http404, HttpResponse
from django.views.decorators.http import require_GET

# Exclusions justifiees : sessions ephemeres, types de contenu et
# journal admin recrees par les migrations, sans valeur metier.
EXCLUSIONS = ("contenttypes", "sessions", "admin.logentry")


@require_GET
def export_sauvegarde(request):
    attendu = os.environ.get("MIZANE_EXPORT_TOKEN", "")
    recu = request.headers.get("X-Mizane-Export-Token", "")
    if not attendu or not hmac.compare_digest(recu, attendu):
        raise Http404

    manifeste = {}
    for modele in apps.get_models():
        etiquette = modele._meta.label_lower
        if etiquette.split(".")[0] in EXCLUSIONS or etiquette in EXCLUSIONS:
            continue
        manifeste[etiquette] = modele.objects.count()

    tampon = io.StringIO()
    call_command(
        "dumpdata",
        exclude=list(EXCLUSIONS),
        natural_foreign=True,
        natural_primary=True,
        stdout=tampon,
    )
    charge = json.dumps(
        {"manifeste": manifeste, "donnees": json.loads(tampon.getvalue())}
    ).encode("utf-8")
    reponse = HttpResponse(
        gzip.compress(charge), content_type="application/gzip"
    )
    reponse["Content-Disposition"] = (
        'attachment; filename="mizane-sauvegarde-2026-12-27.json.gz"'
    )
    return reponse
