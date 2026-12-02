"""Moteur deterministe : historique des recherches.

- HistoriqueRecherche : utilisateur (FK comptes.Utilisateur, nul si
  sans compte), question telle que posee (texte), langue, question
  verifiee selectionnee (FK corpus.QuestionVerifiee, nul si "je ne
  sais pas"), statut de la reponse (reponse, liste de proches, je ne
  sais pas), version du corpus utilisee, date et heure. Sert la
  tracabilite (architecture, section 6.2, etape 6). La question
  posee par un utilisateur connecte est une donnee personnelle
  (loi 09-08) : elle n'est jamais renvoyee a un autre utilisateur.
"""
from typing import Any

from django.conf import settings
from django.db import models

from communs.constantes import LANGUES, LANGUE_FR
from communs.models import ModeleBase


STATUT_REPONSE = "reponse"
STATUT_LISTE_PROCHES = "liste_proches"
STATUT_JE_NE_SAIS_PAS = "je_ne_sais_pas"
STATUTS_REPONSE = [
    (STATUT_REPONSE, "Reponse"),
    (STATUT_LISTE_PROCHES, "Liste de questions proches"),
    (STATUT_JE_NE_SAIS_PAS, "Je ne sais pas"),
]


class HistoriqueRecherche(ModeleBase):
    """Une recherche tracee : question posee, reponse rendue, version
    du corpus. Donnee personnelle quand l'utilisateur est connecte."""

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="historiques_recherche",
        verbose_name="Utilisateur",
        help_text="Nul si la recherche est faite sans compte.",
    )
    question_texte = models.TextField(
        "Question telle que posee",
        help_text="Texte brut, conserve tel quel, sans reformulation.",
    )
    langue = models.CharField(
        "Langue",
        max_length=5,
        choices=LANGUES,
        default=LANGUE_FR,
    )
    question_selectionnee = models.ForeignKey(
        "corpus.QuestionVerifiee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="historiques",
        verbose_name="Question verifiee selectionnee",
        help_text="Nul si le moteur a repondu je ne sais pas ou si "
        "plusieurs questions proches ont ete proposees.",
    )
    statut_reponse = models.CharField(
        "Statut de la reponse",
        max_length=20,
        choices=STATUTS_REPONSE,
        default=STATUT_JE_NE_SAIS_PAS,
    )
    version_corpus = models.PositiveIntegerField(
        "Version du corpus utilisee",
        default=1,
        help_text="Version de la question selectionnee, ou 1 quand "
        "aucune question n'a ete selectionnee.",
    )

    DONNEES_PERSONNELLES = ["question_texte"]

    class Meta:
        verbose_name = "Historique de recherche"
        verbose_name_plural = "Historiques de recherche"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Recherche ({self.statut_reponse}) : "
            f"{self.question_texte[:60]}"
        )


class SessionDiagnostic(ModeleBase):
    """Session de diagnostic unifie reprenable (paquet 2).

    Enregistre l'etat d'un diagnostic en cours : reponses au format
    {noeud_id: choix} de l'arbre E1, etape courante, statut, langue,
    rattachement optionnel au domaine, a la question resolue et au
    dossier F8. Les reponses appartiennent a l'utilisateur : donnee
    personnelle au sens de la loi 09-08.
    """

    STATUT_EN_COURS = "en_cours"
    STATUT_ORIENTE = "oriente"
    STATUT_TERMINE = "termine"

    STATUT_CHOICES = [
        (STATUT_EN_COURS, "En cours"),
        (STATUT_ORIENTE, "Orienté"),
        (STATUT_TERMINE, "Terminé"),
    ]

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sessions_diagnostic",
        verbose_name="Utilisateur",
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions_diagnostic",
        verbose_name="Domaine",
    )
    question = models.ForeignKey(
        "corpus.QuestionVerifiee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions_diagnostic",
        verbose_name="Question resolue",
    )
    dossier = models.ForeignKey(
        "dossiers.DossierF8",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions_diagnostic",
        verbose_name="Dossier F8",
    )
    langue = models.CharField("Langue", max_length=8, default="fr")
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUT_CHOICES,
        default=STATUT_EN_COURS,
    )
    etape_courante = models.CharField(
        "Etape courante", max_length=120, default="racine"
    )
    reponses = models.JSONField("Reponses", default=dict, blank=True)
    contexte = models.JSONField("Contexte", default=dict, blank=True)

    DONNEES_PERSONNELLES = ["utilisateur", "reponses", "contexte"]

    class Meta:
        verbose_name = "Session de diagnostic"
        verbose_name_plural = "Sessions de diagnostic"
        ordering = ["-modifie_le"]

    def __str__(self):
        return (
            f"Session diagnostic {self.pk} "
            f"({self.statut}, etape {self.etape_courante})"
        )

    def rattacher_orientation(self, *, question=None, domaine=None, statut=None):
        """Rattache la question resolue et son domaine a la session,
        des que l'orientation E1 aboutit."""
        champs_maj = []
        if question is not None and self.question_id != question.pk:
            self.question = question
            champs_maj.append("question")

        domaine_cible = domaine or (
            question.domaine if question is not None else None
        )
        if domaine_cible is not None and self.domaine_id != domaine_cible.pk:
            self.domaine = domaine_cible
            champs_maj.append("domaine")

        if statut is not None and self.statut != statut:
            self.statut = statut
            champs_maj.append("statut")

        if champs_maj:
            champs_maj.append("modifie_le")
            self.save(update_fields=champs_maj)

    def fusionner_reponses(
        self,
        nouvelles_reponses,
        *,
        etape_suivante=None,
        statut=None,
    ):
        """Fusionne de nouvelles reponses dans la session et sauve."""
        courantes = dict(self.reponses or {})
        courantes.update(nouvelles_reponses)
        self.reponses = courantes
        if etape_suivante:
            self.etape_courante = etape_suivante
        if statut:
            self.statut = statut
        self.save(
            update_fields=["reponses", "etape_courante", "statut", "modifie_le"]
        )
        return self.reponses


def obtenir_ou_reprendre_session(
    *,
    utilisateur: Any,
    session_id: int | None = None,
    domaine: Any = None,
    question: Any = None,
    dossier: Any = None,
    langue: str = "fr",
) -> SessionDiagnostic:
    """Retourne la session en cours de l'utilisateur pour ce contexte,
    ou en cree une nouvelle. Une session precise (session_id) est
    reprise telle quelle si elle appartient a l'utilisateur."""
    if session_id is not None:
        return SessionDiagnostic.objects.get(pk=session_id, utilisateur=utilisateur)

    filtres: dict[str, Any] = {
        "utilisateur": utilisateur,
        "statut": SessionDiagnostic.STATUT_EN_COURS,
    }
    if question is not None:
        filtres["question"] = question
    if domaine is not None:
        filtres["domaine"] = domaine
    if dossier is not None:
        filtres["dossier"] = dossier

    existante = SessionDiagnostic.objects.filter(**filtres).first()
    if existante is None and question is not None:
        existante = SessionDiagnostic.objects.filter(
            utilisateur=utilisateur,
            question=question,
        ).first()

    if existante is not None:
        maj: list[str] = []
        if langue and existante.langue != langue:
            existante.langue = langue
            maj.append("langue")
        if dossier is not None and existante.dossier_id != dossier.pk:
            existante.dossier = dossier
            maj.append("dossier")
        if domaine is not None and existante.domaine_id is None:
            existante.domaine = domaine
            maj.append("domaine")
        if maj:
            maj.append("modifie_le")
            existante.save(update_fields=maj)
        return existante

    return SessionDiagnostic.objects.create(
        utilisateur=utilisateur,
        domaine=domaine or (question.domaine if question is not None else None),
        question=question,
        dossier=dossier,
        langue=langue,
    )
