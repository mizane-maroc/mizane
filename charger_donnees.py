import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_prod")
django.setup()

from corpus.models import QuestionVerifiee  # noqa: E402

if QuestionVerifiee.objects.count() == 0:
    from django.core.management import call_command

    call_command("loaddata", "fixtures/mizane-donnees.jsonl.gz")
    print("donnees chargees")
