"""Tache planifiee du lot 5 : rappel J-3 especes (critere 4.13.6).

A lancer une fois par jour (par exemple par cron systeme) : 3 jours
avant l'expiration d'un abonnement paye en especes, une notification
est creee dans l'application. Le canal WhatsApp (d'abord) avec SMS
en secours sera branche quand le fournisseur sera choisi, apres la
creation de la societe. Aucun envoi n'est simule.
"""
from django.core.management.base import BaseCommand

from paiements.services import envoyer_rappels_j3_especes


class Command(BaseCommand):
    help = (
        "Envoie le rappel J-3 aux abonnements payes en especes qui "
        "expirent dans 3 jours (notification dans l'application)."
    )

    def handle(self, *args, **options):
        envoyes = envoyer_rappels_j3_especes()
        self.stdout.write(
            self.style.SUCCESS(
                f"RAPPELS J-3 ESPECES OK | Rappels envoyes : {envoyes}"
            )
        )
