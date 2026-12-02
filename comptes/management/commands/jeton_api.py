"""Commande admin des jetons API (decision Lot 1 n. 9).

Emission :
  manage.py jeton_api emettre --email <courriel> [--nom <nom>]
  La cle brute est affichee une seule fois : elle n'est pas
  stockee, seule son empreinte SHA-256 l'est. A conserver
  aussitot, elle ne sera plus affichee.

Revocation :
  manage.py jeton_api revoquer --id <id> [--email <courriel>]
  manage.py jeton_api revoquer --prefixe <8 caracteres>

Liste :
  manage.py jeton_api lister [--email <courriel>]
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from comptes.models import JetonAPI

Utilisateur = get_user_model()


class Command(BaseCommand):
    help = "Emettre, revoquer ou lister les jetons API."

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            choices=["emettre", "revoquer", "lister"],
            help="Action a effectuer.",
        )
        parser.add_argument(
            "--email",
            help="Courriel du proprietaire du jeton.",
        )
        parser.add_argument(
            "--nom",
            default="",
            help="Nom libre du jeton (emission seulement).",
        )
        parser.add_argument(
            "--id",
            type=int,
            dest="jeton_id",
            help="Identifiant du jeton a revoquer.",
        )
        parser.add_argument(
            "--prefixe",
            help="Prefixe (8 premiers caracteres) du jeton a revoquer.",
        )

    def handle(self, *args, **options):
        action = options["action"]
        if action == "emettre":
            self._emettre(options)
        elif action == "revoquer":
            self._revoquer(options)
        else:
            self._lister(options)

    def _utilisateur(self, email):
        if not email:
            raise CommandError("Le courriel est obligatoire (--email).")
        try:
            return Utilisateur.objects.get(email__iexact=email)
        except Utilisateur.DoesNotExist:
            raise CommandError(
                f"Aucun compte avec le courriel {email}."
            )

    def _emettre(self, options):
        utilisateur = self._utilisateur(options["email"])
        jeton, cle_brute = JetonAPI.emettre(
            utilisateur, nom=options["nom"]
        )
        self.stdout.write(
            f"Jeton cree pour {utilisateur.email} "
            f"(id {jeton.id}, prefixe {jeton.prefixe})."
        )
        self.stdout.write(
            "Cle a conserver : elle ne sera plus affichee."
        )
        self.stdout.write(cle_brute)

    def _revoquer(self, options):
        jeton_id = options.get("jeton_id")
        prefixe = options.get("prefixe")
        if jeton_id is None and not prefixe:
            raise CommandError(
                "Indiquez --id ou --prefixe pour revoquer un jeton."
            )
        jetons = JetonAPI.objects.filter(revoque=False)
        if jeton_id is not None:
            jetons = jetons.filter(pk=jeton_id)
        if prefixe:
            jetons = jetons.filter(prefixe=prefixe)
        if options.get("email"):
            jetons = jetons.filter(
                utilisateur__email__iexact=options["email"]
            )
        jeton = jetons.first()
        if jeton is None:
            raise CommandError("Aucun jeton actif ne correspond.")
        jeton.revoquer()
        self.stdout.write(
            f"Jeton {jeton.prefixe}... (id {jeton.id}) revoque."
        )

    def _lister(self, options):
        jetons = JetonAPI.objects.select_related("utilisateur").all()
        if options.get("email"):
            jetons = jetons.filter(
                utilisateur__email__iexact=options["email"]
            )
        if not jetons.exists():
            self.stdout.write("Aucun jeton.")
            return
        for jeton in jetons:
            self.stdout.write(
                f"id {jeton.id} | {jeton.utilisateur.email} | "
                f"{jeton.nom or 'sans nom'} | prefixe {jeton.prefixe} | "
                f"cree le {jeton.cree_le:%Y-%m-%d} | "
                f"{'revoque' if jeton.revoque else 'actif'} | "
                "derniere utilisation "
                f"{jeton.derniere_utilisation or 'jamais'}"
            )
