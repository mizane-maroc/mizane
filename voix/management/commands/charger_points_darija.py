"""Charge les traductions darija des points 2 a 8 des 100
premieres questions dans le champ ``points_darija`` du modele
``voix.TraductionDarija``.

Meme pattern que le point 1 : les traductions vivent dans un
modele separe du corpus, parce que l'importeur du corpus
(``corpus/management/commands/importer_corpus.py``) fait
``update_or_create(defaults={"points": points, ...})`` et ECRASE
``QuestionVerifiee.points`` a chaque reimport. Le champ
``points_darija`` survit aux reimports. Cette commande est
idempotente (mise a jour du champ par question) et ne modifie
ni les fichiers corpus ni les points francais en base.

Fichier source : ``traductions-darija-100-points2-8.json``
(valide par Moulay le 18 novembre 2026). Une entree par
question : n, id, domaine, points (liste d'objets {point, fr,
darija, passages}, points 2 a 8). Le texte francais ``fr``
n'est pas recopie : il vient du corpus. Seuls la darija et
ses passages sont stockes.

Regle des passages : quand le JSON fournit des passages non
vides, leur concatenation (jointe par un seul espace) doit
reproduire la darija (espaces normalises) ; sinon les passages
sont recalcules avec ``voix.decoupage.decouper_passages`` et
l'ecart est signale. Le point 8 (libelles et liens) a une
traduction mais pas de texte vocal : ses passages restent
vides, par choix valide.

La ligne TraductionDarija (point 1) doit deja exister pour
chaque question : toute ligne manquante est une erreur listee,
on ne devine jamais une question.
"""
import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from corpus.models import Domaine, QuestionVerifiee
from voix.decoupage import decouper_passages
from voix.management.commands.charger_traductions_darija import (
    REGEX_NUMERO,
    normaliser_domaine,
)
from voix.models import TraductionDarija
from voix.tts import _contient_ecriture_arabe

FICHIER_DEFAUT = (
    "/home/hatch/workspace/mizane/"
    "traductions-darija-100-points2-8.json"
)

POINTS_ATTENDUS = (2, 3, 4, 5, 6, 7, 8)


def _joint(passages):
    return " ".join(" ".join(passages).split())


class Command(BaseCommand):
    """Charge les points 2 a 8 darija dans TraductionDarija."""

    help = (
        "Charge les traductions darija des points 2 a 8 des 100 "
        "premieres questions dans voix.TraductionDarija, sans "
        "toucher au corpus."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--fichier",
            default=FICHIER_DEFAUT,
            help="Chemin du fichier JSON des points 2 a 8.",
        )

    def handle(self, *args, **options):
        chemin = Path(options["fichier"])
        if not chemin.is_file():
            raise CommandError(f"Fichier introuvable : {chemin}")
        try:
            entrees = json.loads(
                chemin.read_text(encoding="utf-8")
            )
        except ValueError as exc:
            raise CommandError(
                f"JSON invalide dans {chemin} : {exc}"
            ) from exc
        if not isinstance(entrees, list):
            raise CommandError(
                f"Le fichier {chemin} doit contenir une liste."
            )
        domaines = {
            domaine.slug: domaine
            for domaine in Domaine.objects.all()
        }
        erreurs = []
        recalcules = []
        chargees = 0
        points_charges = 0
        passages_total = 0
        sans_vocal = 0
        for entree in entrees:
            numero_lot = entree.get("n")
            identifiant = entree.get("id", "")
            slug = normaliser_domaine(entree.get("domaine", ""))
            correspondance = REGEX_NUMERO.search(
                str(identifiant)
            )
            if correspondance is None:
                erreurs.append(
                    f"n={numero_lot} : identifiant sans numero : "
                    f"{identifiant!r}"
                )
                continue
            numero = int(correspondance.group(1))
            domaine = domaines.get(slug)
            if domaine is None:
                erreurs.append(
                    f"n={numero_lot} : domaine inconnu : "
                    f"{entree.get('domaine')!r} "
                    f"(normalise : {slug!r})"
                )
                continue
            try:
                question = QuestionVerifiee.objects.get(
                    domaine=domaine, numero=numero
                )
            except QuestionVerifiee.DoesNotExist:
                erreurs.append(
                    f"n={numero_lot} : question introuvable : "
                    f"{identifiant!r} (domaine {slug}, "
                    f"numero {numero})"
                )
                continue
            try:
                traduction = TraductionDarija.objects.get(
                    question=question
                )
            except TraductionDarija.DoesNotExist:
                erreurs.append(
                    f"n={numero_lot} : ligne TraductionDarija "
                    f"absente : chargez d'abord le point 1 "
                    f"({identifiant!r})"
                )
                continue
            points_json = entree.get("points") or []
            numeros = sorted(
                int(p.get("point", 0)) for p in points_json
            )
            if numeros != list(POINTS_ATTENDUS):
                erreurs.append(
                    f"n={numero_lot} : points attendus "
                    f"{list(POINTS_ATTENDUS)}, recus {numeros}"
                )
                continue
            points_stockes = []
            for point_json in sorted(
                points_json, key=lambda p: int(p["point"])
            ):
                numero_point = int(point_json["point"])
                darija = point_json.get("darija") or ""
                if not darija.strip():
                    erreurs.append(
                        f"n={numero_lot} point {numero_point} : "
                        "darija vide"
                    )
                    continue
                if not _contient_ecriture_arabe(darija):
                    erreurs.append(
                        f"n={numero_lot} point {numero_point} : "
                        "darija sans ecriture arabe"
                    )
                    continue
                passages = point_json.get("passages")
                if passages is None:
                    passages = decouper_passages(darija)
                    recalcules.append(
                        f"n={numero_lot} point {numero_point} : "
                        "passages absents, recalcules"
                    )
                elif len(passages) == 0:
                    # Point 8 : traduction sans texte vocal.
                    pass
                elif _joint(passages) != " ".join(darija.split()):
                    passages = decouper_passages(darija)
                    recalcules.append(
                        f"n={numero_lot} point {numero_point} : "
                        "passages JSON incoherents, recalcules"
                    )
                points_stockes.append(
                    {
                        "point": numero_point,
                        "darija": darija,
                        "passages": list(passages),
                    }
                )
                points_charges += 1
                passages_total += len(passages)
                if len(passages) == 0:
                    sans_vocal += 1
            if len(points_stockes) != len(POINTS_ATTENDUS):
                erreurs.append(
                    f"n={numero_lot} : "
                    f"{len(points_stockes)} points valides sur "
                    f"{len(POINTS_ATTENDUS)}"
                )
                continue
            traduction.points_darija = points_stockes
            traduction.save(update_fields=["points_darija"])
            chargees += 1
        if erreurs:
            for erreur in erreurs:
                self.stderr.write(self.style.ERROR(erreur))
            raise CommandError(
                f"{len(erreurs)} erreur(s) : chargement "
                "interrompu avant la fin du lot."
            )
        self.stdout.write(
            f"{chargees} lignes mises a jour, "
            f"{points_charges} points charges, "
            f"{passages_total} passages, "
            f"{sans_vocal} point(s) sans texte vocal."
        )
        for ligne in recalcules:
            self.stdout.write(ligne)
