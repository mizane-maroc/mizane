"""Modeles agenda et messagerie interne (etape 1 du rattrapage des
47 items, conception du 9 decembre 2026 validee par Moulay).

Agenda : un seul modele nouveau, RendezVous, rattache a un dossier
F8 transmis. Les autres echeances de l agenda sont des lectures de
sources existantes (voir dossiers/services_agenda.py), sans table
d evenements propre.

Messagerie : une Conversation par dossier F8 accepte, creee
automatiquement a l acceptation, et des Message en texte seul.
Aucune conversation avant acceptation, aucun paiement dans le fil,
Mizane ne lit pas le contenu.

Chaque modele declare DONNEES_PERSONNELLES (loi 09-08).
"""
from django.core.exceptions import ValidationError
from django.db import models

from communs.models import ModeleBase


class RendezVous(ModeleBase):
    """Rendez-vous entre le citoyen et l avocat d un dossier F8.

    Propose par l une des deux parties, confirme par l avocat (ou
    par l autre partie si l avocat a propose), annulable par les
    deux parties. Un seul rendez-vous confirme a la fois par
    dossier. Il n apparait dans l agenda de l avocat qu une fois
    confirme. Aucun rendez-vous sans dossier.
    """

    MODE_VISIO = "visio"
    MODE_TELEPHONE = "telephone"
    MODE_CABINET = "cabinet"
    MODES = [
        (MODE_VISIO, "Visio"),
        (MODE_TELEPHONE, "Telephone"),
        (MODE_CABINET, "Cabinet"),
    ]

    STATUT_PROPOSE = "propose"
    STATUT_CONFIRME = "confirme"
    STATUT_ANNULE = "annule"
    STATUT_TERMINE = "termine"
    STATUTS = [
        (STATUT_PROPOSE, "Propose"),
        (STATUT_CONFIRME, "Confirme"),
        (STATUT_ANNULE, "Annule"),
        (STATUT_TERMINE, "Termine"),
    ]

    dossier = models.ForeignKey(
        "dossiers.DossierF8",
        on_delete=models.CASCADE,
        related_name="rendez_vous",
        verbose_name="Dossier F8",
    )
    propose_par = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="rendez_vous_proposes",
        verbose_name="Propose par",
    )
    date_heure = models.DateTimeField("Date et heure du rendez-vous")
    mode = models.CharField(
        "Mode", max_length=20, choices=MODES, default=MODE_VISIO
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_PROPOSE,
    )
    note = models.TextField(
        "Note", blank=True, default=""
    )
    # Seuils de rappel deja notifies (heures avant l echeance :
    # 168 pour 7 jours, 48, 24), pour ne jamais notifier deux fois
    # le meme seuil.
    rappels_envoyes = models.JSONField(
        "Rappels envoyes", default=list
    )

    DONNEES_PERSONNELLES = ["dossier", "propose_par", "note"]

    class Meta:
        verbose_name = "Rendez-vous"
        verbose_name_plural = "Rendez-vous"
        ordering = ["date_heure", "id"]

    def __str__(self):
        return (
            f"Rendez-vous dossier {self.dossier_id} "
            f"le {self.date_heure} ({self.statut})"
        )


class Conversation(ModeleBase):
    """Conversation securisee entre le citoyen et l avocat d un
    dossier F8 accepte. Une seule par dossier, creee a
    l acceptation dans la meme transaction que la prise en charge.
    La cloture laisse le fil visible en lecture seule.
    """

    MOTIF_DOSSIER_CLOS = "dossier_clos"
    MOTIF_CONSENTEMENT_RETIRE = "consentement_retire"
    MOTIF_DOSSIER_LIBERE = "dossier_libere"
    MOTIFS_CLOTURE = [
        (MOTIF_DOSSIER_CLOS, "Dossier clos par l avocat"),
        (
            MOTIF_CONSENTEMENT_RETIRE,
            "Consentement retire par le citoyen",
        ),
        (
            MOTIF_DOSSIER_LIBERE,
            "Dossier libere (refus ou expiration)",
        ),
    ]

    dossier = models.OneToOneField(
        "dossiers.DossierF8",
        on_delete=models.CASCADE,
        related_name="conversation",
        verbose_name="Dossier F8",
    )
    citoyen = models.ForeignKey(
        "comptes.Citoyen",
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name="Citoyen",
    )
    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name="Avocat",
    )
    cloturee = models.BooleanField("Cloturee", default=False)
    date_cloture = models.DateTimeField(
        "Date de cloture", null=True, blank=True
    )
    motif_cloture = models.CharField(
        "Motif de cloture",
        max_length=30,
        choices=MOTIFS_CLOTURE,
        blank=True,
        default="",
    )

    DONNEES_PERSONNELLES = ["dossier", "citoyen", "avocat"]

    class Meta:
        verbose_name = "Conversation"
        verbose_name_plural = "Conversations"
        ordering = ["-cree_le"]

    def __str__(self):
        etat = "cloturee" if self.cloturee else "ouverte"
        return f"Conversation dossier {self.dossier_id} ({etat})"


class Message(ModeleBase):
    """Message texte seul d une conversation, 4 000 caracteres
    maximum. Pas d edition, pas de suppression : le fil est un
    historique. Les pieces voyagent par le dossier et le
    coffre-fort, jamais en piece jointe du chat.
    """

    LONGUEUR_MAX = 4000

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="Conversation",
    )
    auteur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="messages_conversation",
        verbose_name="Auteur",
    )
    texte = models.TextField("Texte", max_length=LONGUEUR_MAX)
    lu = models.BooleanField("Lu par le destinataire", default=False)
    lu_le = models.DateTimeField(
        "Lu le", null=True, blank=True
    )

    DONNEES_PERSONNELLES = ["conversation", "auteur", "texte"]

    class Meta:
        verbose_name = "Message"
        verbose_name_plural = "Messages"
        ordering = ["cree_le", "id"]

    def clean(self):
        super().clean()
        if self.texte and len(self.texte) > self.LONGUEUR_MAX:
            raise ValidationError(
                "Le message depasse 4 000 caracteres."
            )

    def __str__(self):
        return (
            f"Message {self.id} conversation "
            f"{self.conversation_id}"
        )
