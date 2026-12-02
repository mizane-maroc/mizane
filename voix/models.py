"""Modeles de l'application voix (F2).

TraductionDarija : traduction darija en ecriture arabe des
points 1 a 8 (l'explication simple et les points de detail)
d'une question verifiee, destinee a la lecture vocale. Elle
vit dans un modele separe du corpus, et non dans
``QuestionVerifiee.points["1"]["dar"]``, parce que
l'importeur du corpus (``corpus/management/commands/
importer_corpus.py``, ligne 1142) fait
``QuestionVerifiee.objects.update_or_create(defaults={"points":
points, ...})`` et ECRASE le champ ``points`` a chaque reimport :
toute traduction stockee dans ``points`` serait effacee au
prochain reimport. Le modele separe survit aux reimports, et
les commandes ``charger_traductions_darija`` (point 1) et
``charger_points_darija`` (points 2 a 8) sont idempotentes.
"""
from django.db import models

from communs.models import ModeleBase


class TraductionDarija(ModeleBase):
    """Traduction darija en ecriture arabe des points 1 a 8
    d'une question verifiee, pour la lecture vocale. Donnees
    publiques. Le texte est conserve tel que valide par Moulay
    le 18 novembre 2026, sans reformulation. Une traduction
    marquee indisponible (par exemple quand le point 1 ne donne
    aucune reponse de fond) est conservee en base mais jamais
    servie par la lecture. Les points 2 a 8 vivent dans le
    champ ``points_darija`` (liste d'objets {point, darija,
    passages}) ; le point 8 (libelles et liens) a une
    traduction mais pas de texte vocal (passages vides)."""

    question = models.OneToOneField(
        "corpus.QuestionVerifiee",
        on_delete=models.CASCADE,
        related_name="traduction_darija",
        verbose_name="Question verifiee",
    )
    texte_darija = models.TextField(
        "Texte darija en ecriture arabe (point 1)",
    )
    passages = models.JSONField(
        "Passages vocaux, dans l'ordre",
        default=list,
        help_text="Liste de chaines. Un seul passage pour la "
        "plupart des traductions ; plusieurs passages pour les "
        "textes longs, decoupes aux frontieres de phrases.",
    )
    numero_lot = models.PositiveIntegerField("Numero dans le lot")
    disponible = models.BooleanField(
        "Disponible pour la lecture vocale",
        default=True,
    )
    raison_indisponible = models.TextField(
        "Raison de l'indisponibilite",
        blank=True,
        default="",
    )
    note_traduction = models.TextField(
        "Note de traduction",
        blank=True,
        default="",
    )
    points_darija = models.JSONField(
        "Traductions darija des points 2 a 8",
        default=list,
        help_text="Liste d'objets {point, darija, passages}, "
        "dans l'ordre des points 2 a 8. Meme regle que le "
        "point 1 : modele separe du corpus, qui survit aux "
        "reimports (l'importeur ecrase QuestionVerifiee.points "
        "a chaque reimport). Le point 8 (libelles et liens) a "
        "une traduction mais pas de texte vocal : passages "
        "vides. Charge par la commande "
        "charger_points_darija, a partir du JSON valide par "
        "Moulay le 18 novembre 2026.",
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Traduction darija (points 1 a 8)"
        verbose_name_plural = "Traductions darija (points 1 a 8)"
        ordering = ["numero_lot"]

    def __str__(self):
        return (
            f"Traduction darija n. {self.numero_lot} : "
            f"{self.question.domaine.slug} Q{self.question.numero}"
        )
