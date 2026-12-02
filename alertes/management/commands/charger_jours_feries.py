"""Commande de chargement des jours feries fixes marocains.

Alimente corpus.JourFerie avec la liste fermee de la spec (cahier
des charges, lot 2, F4) : 1er janvier, 11 janvier, 1er mai,
30 juillet, 14 aout, 20 aout, 21 aout, 6 novembre, 18 novembre.
La commande est idempotente : un second passage ne cree rien de
nouveau. A lancer une fois par annee (l'annee en cours par
defaut), et apres chaque reconstruction de la base.

Les fetes religieuses ne sont jamais chargees ici : leurs dates
dependent du calendrier lunaire et sont a confirmer chaque annee.
"""
from datetime import date

from django.core.management.base import BaseCommand

from alertes.services import JOURS_FERIES_FIXES
from corpus.models import JourFerie


class Command(BaseCommand):
    help = (
        "Charge les jours feries fixes marocains dans JourFerie "
        "pour une annee donnee (defaut : annee en cours)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--annee",
            type=int,
            default=date.today().year,
            help="Annee a charger (defaut : annee en cours).",
        )

    def handle(self, *args, **options):
        annee = options["annee"]
        crees = 0
        existants = 0
        for mois, jour, libelle in JOURS_FERIES_FIXES:
            _, cree = JourFerie.objects.update_or_create(
                date=date(annee, mois, jour),
                defaults={
                    "libelle": libelle,
                    "type_jour": "fixe",
                    "annee": annee,
                },
            )
            if cree:
                crees += 1
            else:
                existants += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Jours feries fixes {annee} : {crees} crees, "
                f"{existants} deja presents, "
                f"{len(JOURS_FERIES_FIXES)} au total."
            )
        )
