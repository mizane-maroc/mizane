"""Tache planifiee du lot 4 : compteurs F8 et cycle pilote.

A lancer toutes les heures (par exemple par cron systeme) : la
partie F8 est horaire (rappels a 24h et 48h depuis la
transmission, liberation a l'expiration des 72h puis
re-proposition a un seul autre avocat), et le cycle pilote est
journalier mais idempotent, donc sans risque en horaire.

Les rappels creent de vraies notifications dans l'application ;
aucun envoi n'est simule.
"""
from django.core.management.base import BaseCommand

from comptes.services_pilote import traiter_cycle_pilotes
from dossiers.services_agenda import traiter_rappels_agenda_tous
from dossiers.services_f8 import traiter_compteurs_f8


class Command(BaseCommand):
    help = (
        "Traite les compteurs F8 72h (rappels 24h/48h, "
        "expiration puis re-proposition) et le cycle des "
        "pilotes avocats (rappels J23/J27/J29, expiration "
        "sans debit)."
    )

    def handle(self, *args, **options):
        bilan_f8 = traiter_compteurs_f8()
        bilan_pilotes = traiter_cycle_pilotes()
        rappels_agenda = traiter_rappels_agenda_tous()
        self.stdout.write(
            self.style.SUCCESS(
                "CRON F8 PILOTE OK | F8 liberes : "
                f"{bilan_f8['liberes']}, reproposes : "
                f"{bilan_f8['reproposes']}, rappels 24h : "
                f"{bilan_f8.get('rappels_24', 0)}, rappels 48h : "
                f"{bilan_f8.get('rappels_48', 0)} | "
                f"Rappels agenda : {rappels_agenda} | Pilotes : "
                f"{bilan_pilotes}"
            )
        )
