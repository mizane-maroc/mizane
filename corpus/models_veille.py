"""Modeles P1.7 : abonnements de veille, archivage des versions
d'articles BO et notifications aux abonnes.

Ces modeles vivent dans ce fichier separe pour garder models.py
lisible. Ils sont importes a la fin de corpus/models.py pour que
Django les decouvre (un fichier models_veille.py seul n'est pas
decouvert automatiquement).
"""
from django.db import models

from communs.models import ModeleBase


class SourceAbonnementVeille(models.TextChoices):
    MANUEL = "manuel", "Suivi manuel"
    DOSSIER = "dossier", "Issu d'un dossier"


class AbonnementDomaineVeille(ModeleBase):
    """Abonnement d'un utilisateur aux mises a jour BO d'un domaine.
    L'utilisateur est une donnee personnelle (loi 09-08)."""

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="abonnements_veille",
        verbose_name="Utilisateur",
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.CASCADE,
        related_name="abonnements_veille",
        verbose_name="Domaine",
    )
    actif = models.BooleanField("Actif", default=True)
    source = models.CharField(
        "Source",
        max_length=20,
        choices=SourceAbonnementVeille.choices,
        default=SourceAbonnementVeille.MANUEL,
    )
    dossier_origine = models.ForeignKey(
        "dossiers.DossierF8",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="abonnements_veille_generes",
        verbose_name="Dossier d'origine",
    )

    DONNEES_PERSONNELLES = ["utilisateur"]

    class Meta:
        app_label = "corpus"
        verbose_name = "Abonnement de veille"
        verbose_name_plural = "Abonnements de veille"
        unique_together = ("utilisateur", "domaine")

    def __str__(self):
        return f"{self.utilisateur.email} abonne a {self.domaine.slug}"


class ArchiveArticleBO(ModeleBase):
    """Version archivee d'un article BO, conservee a chaque
    publication d'une mise a jour. L'ancienne version n'est jamais
    supprimee, elle reste consultable ici. Donnees publiques."""

    article = models.ForeignKey(
        "corpus.ArticleBO",
        on_delete=models.CASCADE,
        related_name="archives",
        verbose_name="Article",
    )
    version_numero = models.PositiveIntegerField(
        "Numero de version archivee"
    )
    texte_arabe_archive = models.TextField(
        "Texte arabe archive", blank=True
    )
    traduction_francaise_archive = models.TextField(
        "Traduction francaise archivee", blank=True
    )
    bo_numero = models.CharField("BO numero", max_length=50, blank=True)
    bo_date = models.DateField("BO date", null=True, blank=True)
    bo_page = models.CharField("BO page", max_length=20, blank=True)
    archive_le = models.DateTimeField(
        "Archive le", auto_now_add=True
    )
    publie_le = models.DateTimeField(
        "Publie le", null=True, blank=True
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        app_label = "corpus"
        verbose_name = "Archive d'article BO"
        verbose_name_plural = "Archives d'articles BO"
        ordering = ["article", "version_numero"]

    def __str__(self):
        return (
            f"{self.article} version {self.version_numero} archivee"
        )


class NotificationVeilleBO(ModeleBase):
    """Notification de veille envoyee a un abonne apres publication
    seulement, jamais avant validation. Le destinataire est une
    donnee personnelle (loi 09-08)."""

    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.CASCADE,
        related_name="notifications_veille",
        verbose_name="Domaine",
    )
    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="notifications_veille",
        verbose_name="Utilisateur",
    )
    langue = models.CharField("Langue", max_length=10)
    titre = models.CharField("Titre", max_length=300)
    corps = models.TextField("Corps")

    DONNEES_PERSONNELLES = ["utilisateur"]

    class Meta:
        app_label = "corpus"
        verbose_name = "Notification de veille BO"
        verbose_name_plural = "Notifications de veille BO"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Notification {self.langue} a {self.utilisateur.email}"
