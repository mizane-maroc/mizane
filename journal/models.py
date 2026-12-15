"""Journal horodate et notifications.

Entites definies d'apres l'architecture, sections 3.2 et 5.5. Le
journal est en lecture seule : aucune modification ni suppression,
sauf dans les conditions prevues par la declaration CNDP. L'admin
consulte le journal, il ne l'edite pas.
"""
from django.core.exceptions import ValidationError
from django.db import models

from communs.models import ModeleBase


class JournalHorodate(ModeleBase):
    """Ligne du journal horodate : preuve du consentement explicite
    du citoyen et de l'absence de toute commission (loi 66-23
    art. 143). Lecture seule : la creation est autorisee, toute
    modification ou suppression leve une erreur."""

    EVENEMENT_TRANSMISSION_F8 = "transmission_f8"
    EVENEMENT_ACCEPTATION_F8 = "acceptation_f8"
    EVENEMENT_REFUS_F8 = "refus_f8"
    EVENEMENT_LIBERATION_F8 = "liberation_f8"
    EVENEMENT_EXPIRATION_COMPTEUR = "expiration_compteur"
    EVENEMENT_ACTIVATION_PILOTE = "activation_pilote"
    EVENEMENT_EXPIRATION_PILOTE = "expiration_pilote"
    EVENEMENT_PAIEMENT = "paiement"
    EVENEMENT_VALIDATION_IDEE = "validation_idee"
    EVENEMENT_PUBLICATION_MAJ_BO = "publication_maj_bo"
    EVENEMENT_SIGNALEMENT_BO = "signalement_bo"
    EVENEMENT_GENERATION_BUNDLE = "generation_bundle"
    EVENEMENT_PUBLICATION_NOTE_BOURSE = "publication_note_bourse"
    EVENEMENT_MODERATION_NOTE_BOURSE = "moderation_note_bourse"
    EVENEMENT_TRANSMISSION_PASSEPORT = "transmission_passeport"
    EVENEMENT_SUPPRESSION_COMPTE = "suppression_compte"
    EVENEMENT_CONSULTATION_VUE_MRE = "consultation_vue_mre"
    EVENEMENT_EXPORT_ACTE_PRIVE_H7 = "export_acte_prive_h7"
    EVENEMENT_CREDITS_BOURSE = "credits_bourse"
    EVENEMENT_VALIDATION_BO_PLATEFORME = "validation_bo_plateforme"
    EVENEMENT_ALERTE_IMPACT_CREEE = "alerte_impact_creee"
    EVENEMENT_ALERTE_IMPACT_COURRIEL_ENVOYE = "alerte_impact_courriel"
    EVENEMENT_ALERTE_IMPACT_SMS_CRITIQUE_ENVOYE = (
        "alerte_impact_sms_critique"
    )
    EVENEMENT_WHATSAPP_GUIDE_SIMULE = "whatsapp_guide_simule"
    EVENEMENT_WHATSAPP_GUIDE_BASCULE = "whatsapp_guide_bascule"
    EVENEMENT_SESSION_CRISE_DOSSIER = "session_crise_dossier"
    EVENEMENT_PP_FAIT_AJOUTE = "pp_fait_ajoute"
    EVENEMENT_PP_FAIT_MODIFIE = "pp_fait_modifie"
    EVENEMENT_PP_PIECE_RATTACHEE = "pp_piece_rattachee"
    EVENEMENT_PP_PARTAGE_F8 = "pp_partage_f8"
    EVENEMENT_CONVERSATION_CREEE = "conversation_creee"
    EVENEMENT_CONVERSATION_CLOTUREE = "conversation_cloturee"
    EVENEMENT_CONVERSATION_SIGNALEE = "conversation_signalee"
    EVENEMENTS = [
        (EVENEMENT_TRANSMISSION_F8, "Transmission F8"),
        (EVENEMENT_ACCEPTATION_F8, "Acceptation F8"),
        (EVENEMENT_REFUS_F8, "Refus F8"),
        (EVENEMENT_LIBERATION_F8, "Liberation F8 sans penalite"),
        (EVENEMENT_EXPIRATION_COMPTEUR, "Expiration du compteur"),
        (EVENEMENT_ACTIVATION_PILOTE, "Activation du pilote"),
        (EVENEMENT_EXPIRATION_PILOTE, "Expiration du pilote"),
        (EVENEMENT_PAIEMENT, "Paiement"),
        (EVENEMENT_VALIDATION_IDEE, "Validation d'idee"),
        (EVENEMENT_PUBLICATION_MAJ_BO, "Publication de mise a jour BO"),
        (EVENEMENT_SIGNALEMENT_BO, "Signalement d un nouveau BO"),
        (
            EVENEMENT_GENERATION_BUNDLE,
            "Generation du bundle PDF (bordereau)",
        ),
        (
            EVENEMENT_PUBLICATION_NOTE_BOURSE,
            "Publication d'une note Bourse",
        ),
        (
            EVENEMENT_MODERATION_NOTE_BOURSE,
            "Moderation d'une note Bourse",
        ),
        (
            EVENEMENT_TRANSMISSION_PASSEPORT,
            "Transmission du passeport familial",
        ),
        (EVENEMENT_SUPPRESSION_COMPTE, "Suppression de compte"),
        (EVENEMENT_CONSULTATION_VUE_MRE, "Consultation de la vue avocat MRE"),
        (EVENEMENT_EXPORT_ACTE_PRIVE_H7, "Export d'un acte prive du cabinet"),
        (EVENEMENT_CREDITS_BOURSE, "Mouvement de credits Bourse"),
        (
            EVENEMENT_VALIDATION_BO_PLATEFORME,
            "Validation BO en plateforme",
        ),
        (EVENEMENT_ALERTE_IMPACT_CREEE, "Alerte d'impact creee"),
        (
            EVENEMENT_ALERTE_IMPACT_COURRIEL_ENVOYE,
            "Alerte d'impact envoyee par courriel",
        ),
        (
            EVENEMENT_ALERTE_IMPACT_SMS_CRITIQUE_ENVOYE,
            "Alerte d'impact critique envoyee par SMS",
        ),
        (
            EVENEMENT_WHATSAPP_GUIDE_SIMULE,
            "Parcours WhatsApp guide execute en simulation",
        ),
        (
            EVENEMENT_WHATSAPP_GUIDE_BASCULE,
            "Parcours WhatsApp guide bascule vers le web mobile",
        ),
        (
            EVENEMENT_SESSION_CRISE_DOSSIER,
            "Session Mode crise rattachee a un dossier F8",
        ),
        (EVENEMENT_PP_FAIT_AJOUTE, "Passeport de preuves : fait ajoute"),
        (
            EVENEMENT_PP_FAIT_MODIFIE,
            "Passeport de preuves : fait modifie",
        ),
        (
            EVENEMENT_PP_PIECE_RATTACHEE,
            "Passeport de preuves : piece rattachee",
        ),
        (
            EVENEMENT_PP_PARTAGE_F8,
            "Passeport de preuves transmis en F8",
        ),
        (
            EVENEMENT_CONVERSATION_CREEE,
            "Conversation creee a l acceptation",
        ),
        (
            EVENEMENT_CONVERSATION_CLOTUREE,
            "Conversation cloturee",
        ),
        (
            EVENEMENT_CONVERSATION_SIGNALEE,
            "Conversation signalee",
        ),
    ]

    evenement = models.CharField(
        "Evenement", max_length=30, choices=EVENEMENTS
    )
    acteur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evenements_journal",
        verbose_name="Acteur",
    )
    details = models.JSONField(
        "Details",
        default=dict,
        help_text="Consentement, absence de commission, et tout "
        "detail utile a la preuve.",
    )
    dossier = models.ForeignKey(
        "dossiers.DossierF8",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evenements_journal",
        verbose_name="Dossier F8 lie",
    )
    paiement = models.ForeignKey(
        "paiements.Paiement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evenements_journal",
        verbose_name="Paiement lie",
    )
    idee = models.ForeignKey(
        "communaute.Idee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evenements_journal",
        verbose_name="Idee liee",
    )
    article = models.ForeignKey(
        "corpus.ArticleBO",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evenements_journal",
        verbose_name="Article BO lie",
    )

    DONNEES_PERSONNELLES = ["acteur", "details"]

    class Meta:
        verbose_name = "Journal horodate"
        verbose_name_plural = "Journal horodate"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"{self.get_evenement_display()} "
            f"({self.cree_le})"
        )

    def save(self, *args, **kwargs):
        if self.pk is not None and type(self).objects.filter(
            pk=self.pk
        ).exists():
            raise ValidationError(
                "Le journal horodate est en lecture seule : une "
                "ligne existante ne peut pas etre modifiee."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Le journal horodate est en lecture seule : une ligne "
            "existante ne peut pas etre supprimee."
        )


class Notification(ModeleBase):
    """Notification a un utilisateur : delai, nouveau dossier F8,
    mise a jour BO ou idee publiee. Canal dans l'application, ou SMS
    pour le palier 3 seulement et pour les alertes critiques."""

    TYPE_DELAI = "delai"
    TYPE_NOUVEAU_DOSSIER_F8 = "nouveau_dossier_f8"
    TYPE_MAJ_BO = "maj_bo"
    TYPE_IDEE_PUBLIEE = "idee_publiee"
    TYPE_MESSAGE = "message"
    TYPES = [
        (TYPE_DELAI, "Delai"),
        (TYPE_NOUVEAU_DOSSIER_F8, "Nouveau dossier F8"),
        (TYPE_MAJ_BO, "Mise a jour BO"),
        (TYPE_IDEE_PUBLIEE, "Idee publiee"),
        (TYPE_MESSAGE, "Message"),
    ]

    CANAL_APPLICATION = "application"
    CANAL_SMS = "sms"
    CANAUX = [
        (CANAL_APPLICATION, "Dans l'application"),
        (CANAL_SMS, "SMS (palier 3 seulement)"),
    ]

    STATUT_ENVOYEE = "envoyee"
    STATUT_LUE = "lue"
    STATUTS = [
        (STATUT_ENVOYEE, "Envoyee"),
        (STATUT_LUE, "Lue"),
    ]

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Utilisateur",
    )
    type_notification = models.CharField(
        "Type", max_length=30, choices=TYPES
    )
    canal = models.CharField(
        "Canal",
        max_length=20,
        choices=CANAUX,
        default=CANAL_APPLICATION,
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_ENVOYEE,
    )
    contenu = models.TextField("Contenu", blank=True)

    DONNEES_PERSONNELLES = ["utilisateur", "contenu"]

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Notification {self.get_type_notification_display()} "
            f"pour {self.utilisateur.email} ({self.statut})"
        )

    def marquer_lue(self):
        """Marque la notification comme lue."""
        self.statut = self.STATUT_LUE
        self.save(update_fields=["statut", "modifie_le"])
