"""Charge les traductions des points des questions (format 8 points)
depuis traductions-points/lots/*.json dans la base.

Format d'un lot : {"<pk question>": {"<numero point>":
{"ar": "...", "dar": "...", "en": "..."}}}.
Seules les cles presentes dans le JSON sont ecrites ; le texte
francais n'est jamais touche. Idempotent : relancer le chargement
reecrit les memes valeurs.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand

from corpus.models import QuestionVerifiee

DOSSIER_LOTS = Path(__file__).resolve().parents[3] / "traductions-points" / "lots"


class Command(BaseCommand):
    help = "Charge les traductions des points (lots JSON) dans le corpus."

    def add_arguments(self, parser):
        parser.add_argument(
            "--lot",
            help="Nom d'un lot precis (ex. lot-q1-accidents-travail.json).",
        )

    def handle(self, *args, **options):
        if options["lot"]:
            fichiers = [DOSSIER_LOTS / options["lot"]]
        else:
            fichiers = sorted(DOSSIER_LOTS.glob("*.json"))
        total_questions = 0
        total_points = 0
        for chemin in fichiers:
            if not chemin.exists():
                self.stderr.write(f"Fichier introuvable : {chemin}")
                continue
            donnees = json.loads(chemin.read_text(encoding="utf-8"))
            for pk_texte, points in donnees.items():
                question = QuestionVerifiee.objects.filter(pk=int(pk_texte)).first()
                if question is None:
                    self.stderr.write(f"Question absente : {pk_texte}")
                    continue
                points_actuels = dict(question.points or {})
                for numero, traductions in points.items():
                    point = dict(points_actuels.get(str(numero), {}))
                    for langue in ("ar", "dar", "en"):
                        if traductions.get(langue):
                            point[langue] = traductions[langue]
                    points_actuels[str(numero)] = point
                    total_points += 1
                question.points = points_actuels
                question.save(update_fields=["points"])
                total_questions += 1
            self.stdout.write(f"{chemin.name} : charge.")
        self.stdout.write(
            f"Traductions de points chargees : "
            f"{total_points} points, {total_questions} questions."
        )
