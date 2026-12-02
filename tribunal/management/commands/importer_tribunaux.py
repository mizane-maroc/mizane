"""Import admin des tribunaux, a partir d'un fichier CSV fourni.

Format du fichier (en-tete obligatoire) :
type_tribunal,ville,adresse,telephone,source_verification

- ``type_tribunal`` : un des codes du modele Tribunal (tpi, commerce,
  administratif, proximite, cour_appel, cour_appel_commerciale,
  cour_appel_administrative, cassation).
- ``source_verification`` : obligatoire. Une ligne sans source est
  refusee : aucune donnee non verifiee n'entre dans la base.
- ``adresse`` : peut etre vide. Dans ce cas, le tribunal est cree
  avec une adresse vide, affichee comme donnee manquante, jamais
  remplie par defaut.
- L'import est idempotent : un tribunal (type, ville) existant est
  mis a jour, jamais duplique.

Aucune donnee n'est fournie avec la plateforme : la base demarre
vide, et cette commande est le seul moyen d'y ajouter des tribunaux.
"""
import csv

from django.core.management.base import BaseCommand, CommandError

from tribunal.models import Tribunal

COLONNES = [
    "type_tribunal",
    "ville",
    "adresse",
    "telephone",
    "source_verification",
]


class Command(BaseCommand):
    help = "Importe les tribunaux depuis un fichier CSV fourni et verifie."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fichier",
            required=True,
            help="Chemin du fichier CSV a importer.",
        )

    def handle(self, *args, **options):
        chemin = options["fichier"]
        try:
            fichier = open(chemin, newline="", encoding="utf-8")
        except OSError as exc:
            raise CommandError(f"Impossible de lire {chemin} : {exc}")
        types_valides = dict(Tribunal.TYPES)
        crees = 0
        mis_a_jour = 0
        refuses = 0
        with fichier:
            lecteur = csv.DictReader(fichier)
            if lecteur.fieldnames != COLONNES:
                raise CommandError(
                    "En-tete attendu : " + ",".join(COLONNES)
                )
            for numero, ligne in enumerate(lecteur, start=2):
                type_tribunal = (ligne.get("type_tribunal") or "").strip()
                ville = (ligne.get("ville") or "").strip()
                adresse = (ligne.get("adresse") or "").strip()
                telephone = (ligne.get("telephone") or "").strip()
                source = (ligne.get("source_verification") or "").strip()
                if type_tribunal not in types_valides:
                    self.stderr.write(
                        f"Ligne {numero} refusee : type inconnu "
                        f"'{type_tribunal}'."
                    )
                    refuses += 1
                    continue
                if not ville:
                    self.stderr.write(
                        f"Ligne {numero} refusee : ville vide."
                    )
                    refuses += 1
                    continue
                if not source:
                    self.stderr.write(
                        f"Ligne {numero} refusee : source de "
                        "verification manquante. Aucune donnee non "
                        "verifiee n'entre dans la base."
                    )
                    refuses += 1
                    continue
                _tribunal, cree = Tribunal.objects.update_or_create(
                    type_tribunal=type_tribunal,
                    ville=ville,
                    defaults={
                        "adresse": adresse,
                        "telephone": telephone,
                        "source_verification": source,
                    },
                )
                if cree:
                    crees += 1
                else:
                    mis_a_jour += 1
        self.stdout.write(
            f"Import termine : {crees} tribunal(x) cree(s), "
            f"{mis_a_jour} mis a jour, {refuses} ligne(s) refusee(s)."
        )
