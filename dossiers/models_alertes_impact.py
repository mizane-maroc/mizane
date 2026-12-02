import datetime
from django.db import models
from django.utils import timezone

from communs.models import ModeleBase
from dossiers.gabarits_alerte_impact import LANGUES_SUPPORTEES


class NatureChangementBO(models.TextChoices):
    MODIFIE = "modifie", "Modifié"
    AJOUTE = "ajoute", "Ajouté"
    ABROGE = "abroge", "Abrogé"


class AlerteImpactDossier(ModeleBase):
    """Alerte factuelle et deterministe liee a une publication
    VeilleBO validee (statut == 'publie' ET avis_avocat_recu == True).
    Donnee personnelle (loi 09-08)."""

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="alertes_impact_dossier",
        verbose_name="Utilisateur",
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.CASCADE,
        related_name="alertes_impact_dossier",
        verbose_name="Domaine",
    )
    veille_bo = models.ForeignKey(
        "corpus.VeilleBO",
        on_delete=models.PROTECT,
        related_name="alertes_impact",
        verbose_name="Publication VeilleBO",
    )
    dossier = models.ForeignKey(
        "dossiers.DossierF8",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertes_impact",
        verbose_name="Dossier concerne",
    )
    declenchee_par_dossier = models.BooleanField(
        "Domaine lie a un dossier actif", default=False
    )
    declenchee_par_suivi = models.BooleanField(
        "Domaine suivi par l'utilisateur", default=False
    )
    est_critique = models.BooleanField("Alerte critique", default=False)

    articles_touches = models.JSONField(
        "Articles touches", default=list
    )
    nature_changement = models.CharField(
        "Nature du changement",
        max_length=16,
        choices=NatureChangementBO.choices,
    )
    url_texte_officiel = models.CharField(
        "Lien texte officiel", max_length=500, blank=True
    )
    url_avant_apres = models.CharField(
        "Lien avant / apres publie", max_length=500, blank=True
    )

    langue_affichage = models.CharField(
        "Langue d'affichage", max_length=16, default="fr"
    )
    titre_par_langue = models.JSONField(
        "Titres par langue", default=dict
    )
    corps_par_langue = models.JSONField(
        "Corps par langue", default=dict
    )

    horodatee_le = models.DateTimeField("Horodatée le")
    lue_le = models.DateTimeField("Lue le", null=True, blank=True)
    courriel_envoye_le = models.DateTimeField(
        "Courriel envoyé le", null=True, blank=True
    )
    sms_envoye_le = models.DateTimeField(
        "SMS envoyé le", null=True, blank=True
    )

    DONNEES_PERSONNELLES = ["utilisateur"]

    class Meta:
        app_label = "dossiers"
        verbose_name = "Alerte d'impact sur le dossier"
        verbose_name_plural = "Alertes d'impact sur les dossiers"
        ordering = ["-horodatee_le", "-cree_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["utilisateur", "veille_bo"],
                name="uq_alerte_impact_utilisateur_veille_bo",
            )
        ]

    def titre_actif(self):
        langue = (
            self.langue_affichage
            if self.langue_affichage in LANGUES_SUPPORTEES
            else "fr"
        )
        return self.titre_par_langue.get(langue) or self.titre_par_langue.get(
            "fr", ""
        )

    def corps_actif(self):
        langue = (
            self.langue_affichage
            if self.langue_affichage in LANGUES_SUPPORTEES
            else "fr"
        )
        return self.corps_par_langue.get(langue) or self.corps_par_langue.get(
            "fr", ""
        )

    def horodatage_utc_iso(self):
        dt = self.horodatee_le or timezone.now()
        return dt.astimezone(datetime.timezone.utc).isoformat()

    def __str__(self):
        return (
            f"Alerte #{self.pk} [{self.domaine.slug}] -> "
            f"{self.utilisateur.email}"
        )
