"""Boite a Idees et Bourse aux Jurisprudences.

Entites definies d'apres l'architecture, section 3.2. Une idee
publiee est anonymisee : titre et texte seulement, jamais le nom de
l'auteur. Un seul vote par compte et par idee.
"""
from django.conf import settings
from django.db import models

from communs.models import ModeleBase
from communaute.donnees_sos import LANGUES_CRISE


class Idee(ModeleBase):
    """Idee proposee par un citoyen ou un avocat (Boite a Idees).

    Privee par defaut, rien n'est publie sans validation par l'admin.
    Le titre court est ecrit par l'admin au moment de la moderation.
    Le nombre de votes est denormalise et tenu a jour par Vote.
    """

    MUR_CITOYENS = "citoyens"
    MUR_AVOCATS = "avocats"
    MURS = [
        (MUR_CITOYENS, "Citoyens"),
        (MUR_AVOCATS, "Avocats"),
    ]

    STATUT_PRIVEE = "privee"
    STATUT_PUBLIEE = "publiee"
    STATUT_REFUSEE = "refusee"
    STATUTS = [
        (STATUT_PRIVEE, "Privee"),
        (STATUT_PUBLIEE, "Publiee"),
        (STATUT_REFUSEE, "Refusee"),
    ]

    auteur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="idees",
        verbose_name="Auteur",
    )
    titre_court = models.CharField(
        "Titre court (ecrit par l'admin)",
        max_length=200,
        blank=True,
    )
    texte_original = models.TextField("Texte original", blank=True)
    mur = models.CharField(
        "Mur", max_length=20, choices=MURS, default=MUR_CITOYENS
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_PRIVEE,
    )
    date_validation = models.DateTimeField(
        "Date de validation", null=True, blank=True
    )
    nombre_votes = models.PositiveIntegerField(
        "Nombre de votes", default=0
    )

    # Champs ajoutes au Lot 6 (section 4.14.1 et 4.14.2).
    CATEGORIE_QUESTION_LOI = "question_loi"
    CATEGORIE_MODELE_ACTE = "modele_acte"
    CATEGORIE_OUTIL_CALCUL = "outil_calcul"
    CATEGORIE_AMELIORATION_APP = "amelioration_app"
    CATEGORIES = [
        (CATEGORIE_QUESTION_LOI, "Nouveau sujet de loi / Question manquante"),
        (CATEGORIE_MODELE_ACTE, "Nouveau modele de lettre ou d'acte"),
        (CATEGORIE_OUTIL_CALCUL, "Nouvel outil / Calculateur"),
        (CATEGORIE_AMELIORATION_APP, "Amelioration de l'application"),
    ]
    categorie = models.CharField(
        "Categorie",
        max_length=25,
        choices=CATEGORIES,
        default=CATEGORIE_AMELIORATION_APP,
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="idees",
        verbose_name="Domaine",
    )
    note_vocale = models.FileField(
        "Note vocale en darija",
        upload_to="boite_idees_audio/%Y/%m/",
        null=True,
        blank=True,
    )
    duree_audio_secondes = models.PositiveIntegerField(
        "Duree de la note vocale (secondes)", default=0
    )
    motif_refus = models.CharField(
        "Motif du refus", max_length=255, blank=True
    )

    DONNEES_PERSONNELLES = ["auteur", "texte_original", "note_vocale"]

    class Meta:
        verbose_name = "Idee"
        verbose_name_plural = "Idees"
        ordering = ["-cree_le"]

    def __str__(self):
        titre = self.titre_court or self.texte_original[:60]
        return f"Idee ({self.statut}) : {titre}"

    def mettre_a_jour_votes(self):
        """Recalcule le nombre de votes denormalise."""
        self.nombre_votes = self.votes.count()
        self.save(update_fields=["nombre_votes", "modifie_le"])


class Vote(ModeleBase):
    """Vote d'un utilisateur pour une idee publiee. Un seul vote par
    compte et par idee."""

    idee = models.ForeignKey(
        Idee,
        on_delete=models.CASCADE,
        related_name="votes",
        verbose_name="Idee",
    )
    votant = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="votes",
        verbose_name="Votant",
    )

    DONNEES_PERSONNELLES = ["idee", "votant"]

    class Meta:
        verbose_name = "Vote"
        verbose_name_plural = "Votes"
        unique_together = ("idee", "votant")

    def __str__(self):
        return f"Vote de {self.votant.email} pour l'idee {self.idee_id}"

    def _mettre_a_jour_compteur(self):
        Idee.objects.filter(pk=self.idee_id).update(
            nombre_votes=Vote.objects.filter(
                idee_id=self.idee_id
            ).count()
        )

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._mettre_a_jour_compteur()

    def delete(self, *args, **kwargs):
        idee_id = self.idee_id
        super().delete(*args, **kwargs)
        self.idee_id = idee_id
        self._mettre_a_jour_compteur()


class NoteBourse(ModeleBase):
    """Note de la Bourse aux Jurisprudences, reservee aux avocats :
    jurisprudence ou tactique. Visible par les avocats seulement."""

    STATUT_BROUILLON = "brouillon"
    STATUT_PUBLIE = "publie"
    STATUT_RETIRE = "retire"
    STATUTS = [
        (STATUT_BROUILLON, "Brouillon"),
        (STATUT_PUBLIE, "Publie"),
        (STATUT_RETIRE, "Retire"),
    ]

    RELECTURE_NON_RELUE = "non_relue"
    RELECTURE_EN_RELECTURE = "en_relecture"
    RELECTURE_RELUE = "relue"
    RELECTURE_A_CORRIGER = "a_corriger"
    STATUTS_RELECTURE = [
        (RELECTURE_NON_RELUE, "Non relue"),
        (RELECTURE_EN_RELECTURE, "En relecture"),
        (RELECTURE_RELUE, "Relue"),
        (RELECTURE_A_CORRIGER, "A corriger"),
    ]

    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="notes_bourse",
        verbose_name="Avocat auteur",
    )
    titre = models.CharField("Titre", max_length=200)
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notes_bourse",
        verbose_name="Domaine",
    )
    contenu = models.TextField("Contenu")
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_BROUILLON,
    )
    date_publication = models.DateTimeField(
        "Date de publication", null=True, blank=True
    )

    # Champs ajoutes au Lot 6 (section 4.14.6).
    article_bo = models.ForeignKey(
        "corpus.ArticleBO",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notes_bourse",
        verbose_name="Article BO lie",
    )
    juridiction = models.CharField(
        "Juridiction", max_length=150, blank=True
    )
    est_masquee_moderation = models.BooleanField(
        "Masquee par moderation", default=False
    )
    motif_moderation = models.CharField(
        "Motif de moderation", max_length=255, blank=True
    )
    date_moderation = models.DateTimeField(
        "Date de moderation", null=True, blank=True
    )
    statut_relecture = models.CharField(
        "Statut de relecture",
        max_length=20,
        choices=STATUTS_RELECTURE,
        default=RELECTURE_NON_RELUE,
    )
    date_relecture = models.DateTimeField(
        "Date de relecture", null=True, blank=True
    )
    date_mise_a_jour_contenu = models.DateTimeField(
        "Date de mise a jour du contenu", null=True, blank=True
    )
    date_retrait = models.DateTimeField(
        "Date de retrait", null=True, blank=True
    )
    motif_retrait = models.CharField(
        "Motif de retrait", max_length=255, blank=True
    )

    DONNEES_PERSONNELLES = ["avocat"]

    class Meta:
        verbose_name = "Note Bourse"
        verbose_name_plural = "Notes Bourse"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Note Bourse ({self.statut}) : {self.titre}"


class SignalementNoteBourse(ModeleBase):
    """Signalement de qualite sur une note Bourse.

    Le signalement ne met aucune note en avant. Il ouvre une
    relecture : correction par l'auteur, retrait ou classement
    apres controle.
    """

    MOTIF_INEXACT = "inexact"
    MOTIF_OBSOLETE = "obsolete"
    MOTIF_SECRET_CLIENT = "secret_client"
    MOTIF_HORS_SUJET = "hors_sujet"
    MOTIF_AUTRE = "autre"
    MOTIFS = [
        (MOTIF_INEXACT, "Information inexacte"),
        (MOTIF_OBSOLETE, "Information obsolete"),
        (MOTIF_SECRET_CLIENT, "Secret client ou donnee sensible"),
        (MOTIF_HORS_SUJET, "Hors sujet"),
        (MOTIF_AUTRE, "Autre motif"),
    ]

    STATUT_OUVERT = "ouvert"
    STATUT_TRAITE = "traite"
    STATUTS = [
        (STATUT_OUVERT, "Ouvert"),
        (STATUT_TRAITE, "Traite"),
    ]

    note = models.ForeignKey(
        NoteBourse,
        on_delete=models.CASCADE,
        related_name="signalements",
        verbose_name="Note signalee",
    )
    avocat_rapporteur = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="signalements_bourse",
        verbose_name="Avocat rapporteur",
    )
    motif = models.CharField(
        "Motif", max_length=30, choices=MOTIFS, default=MOTIF_AUTRE
    )
    detail = models.TextField("Detail", blank=True)
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_OUVERT,
    )
    date_traitement = models.DateTimeField(
        "Date de traitement", null=True, blank=True
    )

    DONNEES_PERSONNELLES = ["avocat_rapporteur", "detail"]

    class Meta:
        verbose_name = "Signalement note Bourse"
        verbose_name_plural = "Signalements notes Bourse"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Signalement {self.statut} : {self.note.titre}"


class CompteCreditsBourse(ModeleBase):
    """Compte de credits Bourse d'un avocat (point 15 fige le
    20 novembre 2026).

    Deux poches : les credits inclus du mois (quota du palier,
    remis a zero chaque mois, suivi par ``inclus_mois`` au
    format AAAA-MM et ``inclus_utilises``) et les credits
    achetes (packs), qui ne periment pas. La publication d'une
    note debite d'abord les inclus, puis les achetes.
    """

    avocat = models.OneToOneField(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="compte_credits_bourse",
        verbose_name="Avocat",
    )
    inclus_mois = models.CharField(
        "Mois des credits inclus", max_length=7, blank=True, default=""
    )
    inclus_utilises = models.PositiveIntegerField(
        "Credits inclus utilises ce mois", default=0
    )
    credits_achetes = models.PositiveIntegerField(
        "Credits achetes restants", default=0
    )

    class Meta:
        verbose_name = "Compte credits Bourse"
        verbose_name_plural = "Comptes credits Bourse"

    def __str__(self):
        return (
            f"Credits Bourse de {self.avocat} : "
            f"{self.inclus_utilises} inclus utilises "
            f"({self.inclus_mois}), {self.credits_achetes} achetes"
        )


class SessionCrise(ModeleBase):
    """Session reprenable du parcours Mode crise (paquet 4, MVP).

    Trois etapes deterministes : choix de la situation SOS dans la
    liste fixe, consultation de « Ce qu'il ne faut pas faire
    maintenant », puis preuves a conserver avec depot au coffre et
    passerelles. Aucune generation, aucun conseil personnalise.
    Donnees personnelles (loi 09-08).
    """

    ETAPE_1_SITUATION = 1
    ETAPE_2_INTERDITS = 2
    ETAPE_3_PREUVES = 3

    ETAPE_CHOICES = [
        (ETAPE_1_SITUATION, "Etape 1 - Situation"),
        (ETAPE_2_INTERDITS, "Etape 2 - Ce qu'il ne faut pas faire maintenant"),
        (ETAPE_3_PREUVES, "Etape 3 - Preuves et elements a conserver"),
    ]

    STATUT_EN_COURS = "en_cours"
    STATUT_TERMINE = "termine"

    STATUT_CHOICES = [
        (STATUT_EN_COURS, "En cours"),
        (STATUT_TERMINE, "Termine"),
    ]

    LANGUE_CHOICES = [
        ("fr", "Francais"),
        ("ar", "Arabe"),
        ("dar", "Darija"),
        ("en", "Anglais"),
    ]

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sessions_crise",
        verbose_name="Utilisateur",
    )
    code_situation = models.CharField(
        "Code situation SOS",
        max_length=64,
        blank=True,
        default="",
    )
    etape = models.PositiveSmallIntegerField(
        "Etape courante",
        choices=ETAPE_CHOICES,
        default=ETAPE_1_SITUATION,
    )
    langue = models.CharField(
        "Langue",
        max_length=8,
        choices=LANGUE_CHOICES,
        default="fr",
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUT_CHOICES,
        default=STATUT_EN_COURS,
    )
    dossier = models.ForeignKey(
        "dossiers.DossierF8",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions_crise",
        verbose_name="Dossier F8",
    )
    pieces_cochees = models.JSONField(
        "Pieces cochees",
        default=list,
        blank=True,
    )
    contexte = models.JSONField(
        "Contexte",
        default=dict,
        blank=True,
    )

    DONNEES_PERSONNELLES = [
        "utilisateur",
        "code_situation",
        "pieces_cochees",
        "contexte",
    ]

    class Meta:
        verbose_name = "Session de crise"
        verbose_name_plural = "Sessions de crise"
        ordering = ["-modifie_le"]

    def __str__(self) -> str:
        return (
            f"Session crise {self.pk} "
            f"(etape {self.etape}, situation {self.code_situation or 'aucune'})"
        )

    def choisir_situation(
        self,
        code_situation: str,
        *,
        langue: str | None = None,
        aller_etape_2: bool = True,
    ) -> None:
        champs_maj: list[str] = []
        if self.code_situation != code_situation:
            self.code_situation = code_situation
            champs_maj.append("code_situation")
        if langue and langue in LANGUES_CRISE and self.langue != langue:
            self.langue = langue
            champs_maj.append("langue")
        etape_cible = self.ETAPE_2_INTERDITS if aller_etape_2 else self.etape
        if self.etape != etape_cible:
            self.etape = etape_cible
            champs_maj.append("etape")
        if champs_maj:
            champs_maj.append("modifie_le")
            self.save(update_fields=champs_maj)

    def aller_a_etape(self, numero_etape: int) -> None:
        if numero_etape not in {
            self.ETAPE_1_SITUATION,
            self.ETAPE_2_INTERDITS,
            self.ETAPE_3_PREUVES,
        }:
            raise ValueError(f"Etape de crise invalide : {numero_etape}")
        if self.etape != numero_etape:
            self.etape = numero_etape
            self.save(update_fields=["etape", "modifie_le"])
