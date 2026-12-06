import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_prod")
django.setup()

from django.core.management import call_command  # noqa: E402

# Le corpus est une donnee de reference : la fixture remplace les lignes
# de meme cle primaire et insere les nouvelles, a chaque demarrage.
call_command("loaddata", "fixtures/mizane-donnees.jsonl.gz")
print("donnees chargees")
