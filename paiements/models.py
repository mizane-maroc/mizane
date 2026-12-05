"""Abonnements et paiements.

Entites definies d'apres l'architecture, sections 3.2 et 3.3. Les
montants viennent de settings.MIZANE_TARIFS, jamais en dur dans le
code. Aucun numero de carte n'est jamais stocke : le paiement passe
par redirection CMI et seule la reference de transaction est
conservee.
"""
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from communs.constantes import (
    ABONNEMENT_ACTIF,
    ABONNEMENT_EN_ATTENTE,
    MOYENS_PAIEMENT,
    PAIEMENT_CONFIRME,
    PAIEMENT_EN_ATTENTE,
    STATUTS_ABONNEMENT,
    STATUTS_PAIEMENT,
)
from communs.models import ModeleBase


class Abonnement(ModeleBase):
    """Abonnement d'un utilisateur : citoyen mensuel ou annuel, pro
    palier 1, 2 ou 3, mensuel, trimestriel ou annuel. Le montant
    affiche a l'utilisateur est celui enregistre dans la configuration
    au moment de l'achat, repris tel quel dans le Paiement et le recu.
    """

    TYPE_CITOYEN_MENSUEL = "citoyen_mensuel"
    TYPE_CITOYEN_ANNUEL = "citoyen_annuel"
    TYPE_PRO_PALIER_1_MENSUEL = "pro_palier_1_mensuel"
    TYPE_PRO_PALIER_1_TRIMESTRIEL = "pro_palier_1_trimestriel"
    TYPE_PRO_PALIER_1_ANNUEL = "pro_palier_1_annuel"
    TYPE_PRO_PALIER_2_MENSUEL = "pro_palier_2_mensuel"
    TYPE_PRO_PALIER_2_TRIMESTRIEL = "pro_palier_2_trimestriel"
    TYPE_PRO_PALIER_2_ANNUEL = "pro_palier_2_annuel"
    TYPE_PRO_PALIER_3_MENSUEL = "pro_palier_3_mensuel"
    TYPE_PRO_PALIER_3_TRIMESTRIEL = "pro_palier_3_trimestriel"
    TYPE_PRO_PALIER_3_ANNUEL = "pro_palier_3_annuel"
    TYPES = [
        (TYPE_CITOYEN_MENSUEL, "Citoyen mensuel"),
        (TYPE_CITOYEN_ANNUEL, "Citoyen annuel"),
        (TYPE_PRO_PALIER_1_MENSUEL, "Pro palier 1 mensuel"),
        (TYPE_PRO_PALIER_1_TRIMESTRIEL, "Pro palier 1 trimestriel"),
        (TYPE_PRO_PALIER_1_ANNUEL, "Pro palier 1 annuel"),
        (TYPE_PRO_PALIER_2_MENSUEL, "Pro palier 2 mensuel"),
        (TYPE_PRO_PALIER_2_TRIMESTRIEL, "Pro palier 2 trimestriel"),
        (TYPE_PRO_PALIER_2_ANNUEL, "Pro palier 2 annuel"),
        (TYPE_PRO_PALIER_3_MENSUEL, "Pro palier 3 mensuel"),
        (TYPE_PRO_PALIER_3_TRIMESTRIEL, "Pro palier 3 trimestriel"),
        (TYPE_PRO_PALIER_3_ANNUEL, "Pro palier 3 annuel"),
    ]

    # Cle de settings.MIZANE_TARIFS pour chaque type d'abonnement.
    CLES_TARIFS = {
        TYPE_CITOYEN_MENSUEL: "citoyen_mensuel_ttc_dh",
        TYPE_CITOYEN_ANNUEL: "citoyen_annuel_ttc_dh",
        TYPE_PRO_PALIER_1_MENSUEL: "pro_palier_1_mensuel_ttc_dh",
        TYPE_PRO_PALIER_1_TRIMESTRIEL: "pro_palier_1_trimestriel_ttc_dh",
        TYPE_PRO_PALIER_1_ANNUEL: "pro_palier_1_annuel_ttc_dh",
        TYPE_PRO_PALIER_2_MENSUEL: "pro_palier_2_mensuel_ttc_dh",
        TYPE_PRO_PALIER_2_TRIMESTRIEL: "pro_palier_2_trimestriel_ttc_dh",
        TYPE_PRO_PALIER_2_ANNUEL: "pro_palier_2_annuel_ttc_dh",
        TYPE_PRO_PALIER_3_MENSUEL: "pro_palier_3_mensuel_ttc_dh",
        TYPE_PRO_PALIER_3_TRIMESTRIEL: "pro_palier_3_trimestriel_ttc_dh",
        TYPE_PRO_PALIER_3_ANNUEL: "pro_palier_3_annuel_ttc_dh",
    }

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="abonnements",
        verbose_name="Utilisateur",
    )
    type_abonnement = models.CharField(
        "Type", max_length=30, choices=TYPES
    )
    date_debut = models.DateField(
        "Date de debut", default=date.today
    )
    date_fin = models.DateField(
        "Date de fin", null=True, blank=True
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS_ABONNEMENT,
        default=ABONNEMENT_ACTIF,
    )
    montant = models.DecimalField(
        "Montant (DH)",
        max_digits=10,
        decimal_places=2,
        help_text="Montant enregistre au moment de l'achat, repris "
        "tel quel dans le Paiement et le recu.",
    )
    frais_entree = models.DecimalField(
        "Frais d'entree (DH)",
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="999 DH pour un avocat nouveau, convertis en "
        "credit sur le premier trimestre. 0 DH sur l'annuel, "
        "pendant le pilote et pour un ex-pilote qui continue apres "
        "son mois gratuit.",
    )
    credit_frais_entree = models.DecimalField(
        "Credit de frais d'entree (DH)",
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Credit egal aux frais d'entree, applique au "
        "premier trimestre au lieu d'un surcout sec.",
    )
    credit_frais_entree_restant = models.DecimalField(
        "Credit de frais d'entree restant (DH)",
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Part du credit a appliquer aux mois restants "
        "du premier trimestre quand la formule est mensuelle.",
    )
    garantie_90j_evaluee_le = models.DateTimeField(
        "Garantie 90 jours evaluee le", null=True, blank=True
    )
    garantie_90j_mois_gratuit = models.BooleanField(
        "Mois gratuit de garantie 90 jours applique", default=False
    )
    garantie_90j_dossiers_recus = models.PositiveIntegerField(
        "Dossiers F8 recus pendant la garantie 90 jours",
        null=True,
        blank=True,
    )
    rappel_j3_especes_envoye = models.BooleanField(
        "Rappel J-3 especes envoye",
        default=False,
        help_text="Passe a vrai seulement apres la creation de "
        "la notification de rappel, 3 jours avant l'expiration "
        "d'un abonnement paye en especes (lot 5, critere 4.13.6).",
    )

    DONNEES_PERSONNELLES = ["utilisateur", "montant"]

    class Meta:
        verbose_name = "Abonnement"
        verbose_name_plural = "Abonnements"
        ordering = ["-date_debut"]

    def __str__(self):
        return (
            f"Abonnement {self.get_type_abonnement_display()} de "
            f"{self.utilisateur.email} ({self.statut})"
        )

    def montant_reference(self):
        """Montant de reference du type, lu dans
        settings.MIZANE_TARIFS. Renvoie None si le type n'a pas de
        tarif configure."""
        tarifs = getattr(settings, "MIZANE_TARIFS", {})
        cle = self.CLES_TARIFS.get(self.type_abonnement)
        valeur = tarifs.get(cle) if cle else None
        if valeur is None:
            return None
        return Decimal(str(valeur))

    @property
    def est_actif(self):
        """Vrai si le statut est actif et la date de fin non
        depassee (ou absente)."""
        if self.statut != ABONNEMENT_ACTIF:
            return False
        if self.date_fin and self.date_fin < timezone.now().date():
            return False
        return True

    def duree_jours(self):
        """Duree de la formule en jours (lot 5, grille tarifaire) :
        mensuel 30, trimestriel 90, annuel 365."""
        if self.type_abonnement.endswith("_annuel"):
            return 365
        if self.type_abonnement.endswith("_trimestriel"):
            return 90
        return 30

    def palier_formule(self):
        """Palier de la formule (1, 2 ou 3) pour une formule pro,
        None pour une formule citoyen."""
        if not self.type_abonnement.startswith("pro_palier_"):
            return None
        return int(self.type_abonnement.split("_")[2])

    @property
    def est_pro(self):
        """Vrai pour une formule avocat (palier 1, 2 ou 3)."""
        return self.type_abonnement.startswith("pro_palier_")


class Paiement(ModeleBase):
    """Paiement d'un abonnement : redirection CMI, Mobile Money,
    especes chez un agent (code MZN-) ou bon prepaye.

    Aucun numero de carte n'est jamais stocke. Seule la reference de
    transaction est conservee, avec le montant et le statut.
    """

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="paiements",
        verbose_name="Utilisateur",
    )
    abonnement = models.ForeignKey(
        Abonnement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paiements",
        verbose_name="Abonnement",
    )
    montant = models.DecimalField(
        "Montant (DH)", max_digits=10, decimal_places=2
    )
    devise = models.CharField(
        "Devise",
        max_length=10,
        default="MAD",
        help_text="Dirham marocain.",
    )
    moyen = models.CharField(
        "Moyen de paiement",
        max_length=20,
        choices=MOYENS_PAIEMENT,
        default="CMI",
        help_text="Centre Monetique Interbancaire, en redirection.",
    )
    reference_transaction = models.CharField(
        "Reference de transaction CMI",
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )
    code_reference_agent = models.CharField(
        "Code de reference pour paiement en especes",
        max_length=32,
        unique=True,
        null=True,
        blank=True,
        help_text="Code MZN- unique, a presenter chez un agent "
        "(Cash Plus, Wafacash, Barid Cash...). Valable 7 jours.",
    )
    date_expiration_code = models.DateTimeField(
        "Expiration du code especes", null=True, blank=True
    )
    confirme_le = models.DateTimeField(
        "Confirme le", null=True, blank=True
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS_PAIEMENT,
        default=PAIEMENT_EN_ATTENTE,
    )

    DONNEES_PERSONNELLES = [
        "utilisateur",
        "montant",
        "reference_transaction",
        "code_reference_agent",
    ]

    class Meta:
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Paiement {self.montant} {self.devise} "
            f"({self.statut})"
        )


class TraceRappelJ3(ModeleBase):
    """Trace d'une tentative de rappel J-3 (P1.6) : canal, succes
    ou echec, erreur, date de la tentative. Une trace par
    tentative, jamais de marquage mensonger : un echec est rejoue
    au passage suivant, un succes n'est jamais renvoye pour la
    meme echeance."""

    CANAL_WHATSAPP = "WHATSAPP"
    CANAL_SMS = "SMS"
    CANAL_PLATEFORME = "PLATEFORME"
    CANAUX = [
        (CANAL_WHATSAPP, "WhatsApp"),
        (CANAL_SMS, "SMS"),
        (CANAL_PLATEFORME, "Plateforme"),
    ]

    STATUT_SUCCESS = "SUCCESS"
    STATUT_FAILED = "FAILED"
    STATUTS = [
        (STATUT_SUCCESS, "Succes"),
        (STATUT_FAILED, "Echec"),
    ]

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="traces_rappels_j3",
        verbose_name="Utilisateur",
    )
    abonnement = models.ForeignKey(
        Abonnement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="traces_rappels_j3",
        verbose_name="Abonnement",
    )
    cle_echeance = models.CharField(
        "Cle d'echeance",
        max_length=128,
        db_index=True,
        help_text="Cle deterministe, par exemple "
        "J3-ESPECES-{abonnement.id}-{date_fin}.",
    )
    canal = models.CharField(
        "Canal", max_length=20, choices=CANAUX
    )
    statut = models.CharField(
        "Statut", max_length=10, choices=STATUTS
    )
    erreur = models.TextField(
        "Erreur", blank=True, default=""
    )
    date_tentative = models.DateTimeField(
        "Date de la tentative", auto_now_add=True
    )

    DONNEES_PERSONNELLES = ["utilisateur", "erreur"]

    class Meta:
        verbose_name = "Trace de rappel J-3"
        verbose_name_plural = "Traces de rappels J-3"
        ordering = ["-date_tentative"]

    def __str__(self):
        return (
            f"Rappel J-3 {self.canal} {self.statut} "
            f"({self.cle_echeance})"
        )


class BonPrepaye(ModeleBase):
    """Bon prepaye a usage unique (lot 5, critere 4.13.4) : un code
    secret achete ou offert, qui active une formule precise une
    seule fois. Aucun numero de carte n'est jamais associe."""

    code_secret = models.CharField(
        "Code secret", max_length=24, unique=True
    )
    formule_cible = models.CharField(
        "Formule cible",
        max_length=30,
        choices=Abonnement.TYPES,
    )
    est_utilise = models.BooleanField(
        "Utilise", default=False
    )
    utilise_par = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bons_prepayes_utilises",
        verbose_name="Utilise par",
    )
    date_utilisation = models.DateTimeField(
        "Date d'utilisation", null=True, blank=True
    )

    DONNEES_PERSONNELLES = ["utilise_par"]

    class Meta:
        verbose_name = "Bon prepaye"
        verbose_name_plural = "Bons prepayes"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Bon {self.code_secret} "
            f"({self.get_formule_cible_display()})"
        )


class StatutWebhook(models.TextChoices):
    """Issues possibles d'un appel webhook. Toute valeur
    journalisee dans JournalWebhook.issue vient de cette liste,
    jamais d'une chaine brute."""

    SECRET_NON_CONFIGURE = "SECRET_NON_CONFIGURE", "Secret non configure"
    SIGNATURE_INVALIDE = "SIGNATURE_INVALIDE", "Signature invalide"
    DEMANDE_INVALIDE = "DEMANDE_INVALIDE", "Demande invalide"
    REFERENCE_MANQUANTE = "REFERENCE_MANQUANTE", "Reference manquante"
    PAIEMENT_INTROUVABLE = "PAIEMENT_INTROUVABLE", "Paiement introuvable"
    DEJA_TRAITE = "DEJA_TRAITE", "Deja traite"
    REFUS_CONFIRME_BLOQUE = (
        "REFUS_CONFIRME_BLOQUE",
        "Confirmation bloquee apres refus",
    )
    MONTANT_INCORRECT = "MONTANT_INCORRECT", "Montant incorrect"
    PAIEMENT_CONFIRME = "PAIEMENT_CONFIRME", "Paiement confirme"
    CODE_EXPIRE = "CODE_EXPIRE", "Code expire"
    PAIEMENT_REFUSE = "PAIEMENT_REFUSE", "Paiement refuse"
    STATUT_INVALIDE = "STATUT_INVALIDE", "Statut invalide"


class JournalWebhook(ModeleBase):
    """Journal de chaque confirmation recue par webhook, acceptee
    ou refusee. La reference est conservee entiere, jamais
    tronquee, et le corps brut est identifie par son empreinte
    SHA256."""

    canal = models.CharField("Canal", max_length=20)
    reference = models.CharField(
        "Reference", max_length=200, blank=True
    )
    signature_valide = models.BooleanField("Signature valide")
    issue = models.CharField(
        "Issue", max_length=30, choices=StatutWebhook.choices
    )
    empreinte_corps_sha256 = models.CharField(
        "Empreinte SHA256 du corps", max_length=64
    )
    recu_le = models.DateTimeField(
        "Recu le", default=timezone.now
    )

    DONNEES_PERSONNELLES = ["reference"]

    class Meta:
        verbose_name = "Journal webhook"
        verbose_name_plural = "Journaux webhook"
        ordering = ["-recu_le"]

    def __str__(self):
        return (
            f"Webhook {self.canal} {self.issue} "
            f"({self.reference})"
        )


class RecuPaiement(ModeleBase):
    """Un recu par paiement : la relation OneToOne impose
    l'unicite en base. Le PDF est genere en francais seulement,
    police Helvetica integree, sans rendu arabe."""

    paiement = models.OneToOneField(
        Paiement,
        on_delete=models.PROTECT,
        related_name="recu",
        verbose_name="Paiement",
    )
    numero = models.CharField(
        "Numero", max_length=30, unique=True
    )
    pdf = models.FileField("PDF", upload_to="recus/")
    cree_le = models.DateTimeField(
        "Cree le", default=timezone.now
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Recu de paiement"
        verbose_name_plural = "Recus de paiement"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Recu {self.numero}"
