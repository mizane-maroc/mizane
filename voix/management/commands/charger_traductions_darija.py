"""Charge les 100 premieres traductions darija (point 1) dans le
modele separe ``voix.TraductionDarija``.

Les traductions ne sont PAS stockees dans
``QuestionVerifiee.points["1"]["dar"]`` : l'importeur du corpus
(``corpus/management/commands/importer_corpus.py``, ligne 1142)
fait ``update_or_create(defaults={"points": points, ...})`` et
ECRASE ``points`` a chaque reimport. Le modele separe survit aux
reimports. Cette commande est idempotente (``update_or_create``
par question) et ne modifie ni les fichiers corpus ni le point 1
francais en base.

Correspondance des identifiants : le champ ``domaine`` du JSON,
normalise (minuscules, accents supprimes), doit correspondre
exactement a ``Domaine.slug`` ; le numero est extrait de ``id``
par la regex ``Q(\\d+)$``. Toute correspondance manquante est une
erreur listee : on ne devine jamais une question.

Cas particulier resolu : n=75 (MRE Q89) avait un point 1 sans
reponse de fond (il reformulait seulement la question) ; la
reponse de fond a ete ecrite et validee par Moulay le 18
novembre 2026 (Code de la nationalite, dahir 1-58-250, arts.
19 a 22), et la ligne est desormais disponible comme les
autres. Le fichier JSON porte la nouvelle traduction et le
champ ``reponse_fond_fr``.

Decoupage en passages : tout texte de plus de 800 caracteres
est decoupe par ``voix.decoupage.decouper_passages`` (26 textes
dans ce lot : les 4 longues deja decoupes a l'integration, n=4,
n=10, n=54, n=55, et les 22 autres textes de plus de 800
caracteres). Les 74 textes de 800 caracteres ou moins restent
en un seul passage, egal au texte entier.
"""
import json
import re
import unicodedata
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from corpus.models import Domaine, QuestionVerifiee
from voix.decoupage import LONGUEUR_MAX_PASSAGE, decouper_passages
from voix.models import TraductionDarija

FICHIER_DEFAUT = (
    "/home/hatch/workspace/mizane/"
    "traductions-darija-100-premieres.json"
)

# Decoupage generalise (decision de Moulay le 18 novembre 2026,
# apres l'etude Mayer, principe de segmentation) : tout texte de
# plus de LONGUEUR_MAX_PASSAGE caracteres est decoupe en
# plusieurs passages, aux frontieres de phrases. Les textes
# courts restent en un seul passage, egal au texte entier.
# Les 4 longues deja decoupes a l'integration (n=4, n=10, n=54,
# n=55) restent decoupes, par la meme regle.

REGEX_NUMERO = re.compile(r"Q(\d+)$")


def normaliser_domaine(nom):
    """Minuscules, accents supprimes : 'Copropriete' devient
    'copropriete', qui correspond a Domaine.slug."""
    sans_accents = "".join(
        signe
        for signe in unicodedata.normalize("NFD", str(nom))
        if unicodedata.category(signe) != "Mn"
    )
    return sans_accents.lower().strip()


class Command(BaseCommand):
    """Charge les traductions darija du fichier JSON."""

    help = (
        "Charge les 100 premieres traductions darija (point 1) "
        "dans voix.TraductionDarija, sans toucher au corpus."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--fichier",
            default=FICHIER_DEFAUT,
            help="Chemin du fichier JSON des traductions.",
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
        chargees = 0
        disponibles = 0
        passages_longs = {}
        for entree in entrees:
            numero_lot = entree.get("n")
            identifiant = entree.get("id", "")
            slug = normaliser_domaine(entree.get("domaine", ""))
            correspondance = REGEX_NUMERO.search(str(identifiant))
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
            texte = entree.get("traduction_darija") or ""
            if not texte.strip():
                erreurs.append(
                    f"n={numero_lot} : traduction vide : "
                    f"{identifiant!r}"
                )
                continue
            if len(texte) > LONGUEUR_MAX_PASSAGE:
                passages = decouper_passages(texte)
                passages_longs[numero_lot] = len(passages)
            else:
                passages = [texte]
            TraductionDarija.objects.update_or_create(
                question=question,
                defaults={
                    "texte_darija": texte,
                    "passages": passages,
                    "numero_lot": numero_lot,
                    "disponible": True,
                    "raison_indisponible": "",
                    "note_traduction": (
                        entree.get("note_traduction") or ""
                    ),
                },
            )
            chargees += 1
            disponibles += 1
        if erreurs:
            for erreur in erreurs:
                self.stderr.write(self.style.ERROR(erreur))
            raise CommandError(
                f"{len(erreurs)} correspondance(s) manquante(s) : "
                "aucune question devine, chargement interrompu "
                "avant la fin du lot."
            )
        self.stdout.write(
            f"{chargees} traductions chargees, "
            f"{disponibles} disponibles."
        )
        for numero_lot in sorted(passages_longs):
            self.stdout.write(
                f"Texte long n={numero_lot} : "
                f"{passages_longs[numero_lot]} passages."
            )
