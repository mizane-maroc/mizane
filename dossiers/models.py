"""Dossiers et pieces : Dossier F8, Piece, Coffre, Passeport, Acte,
Calcul, Alerte delai.

Entites definies d'apres l'architecture, section 3.2. Chaque modele
declare DONNEES_PERSONNELLES (loi 09-08). Aucun contenu juridique en
dur : les delais et seuils viennent de settings.
"""
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from communs.constantes import DOSSIER_NOUVEAU, STATUTS_DOSSIER
from communs.models import ModeleBase


class DossierF8(ModeleBase):
    """Dossier transmis par un citoyen a un avocat (F8).

    L'identite du citoyen reste masquee tant que l'avocat n'a pas
    accepte le dossier. Le dossier est d'abord cree sans avocat
    (brouillon) : la date limite d'acceptation est fixee a la
    transmission, date d'envoi de la transmission plus
    settings.MIZANE_F8_COMPTEUR_HEURES. Si le dossier est cree
    deja transmis (avocat et consentement poses), la limite est
    fixee a la creation, pour garder le comportement historique.
    """

    citoyen = models.ForeignKey(
        "comptes.Citoyen",
        on_delete=models.CASCADE,
        related_name="dossiers_f8",
        verbose_name="Citoyen",
    )
    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="dossiers_f8_recus",
        verbose_name="Avocat destinataire",
        null=True,
        blank=True,
        help_text="Nul tant que le dossier n'est pas transmis, "
        "et apres liberation sans re-proposition.",
    )
    titre = models.CharField("Titre", max_length=200)
    specialite = models.ForeignKey(
        "comptes.Specialite",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dossiers_f8",
        verbose_name="Specialite",
    )
    ville = models.CharField("Ville", max_length=100, blank=True)
    faits_resumes = models.TextField("Faits resumes")
    textes_applicables = models.JSONField(
        "Textes applicables",
        default=list,
        help_text="References des textes cites, par exemple "
        "des identifiants d'articles BO.",
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS_DOSSIER,
        default=DOSSIER_NOUVEAU,
    )
    date_envoi = models.DateTimeField(
        "Date d'envoi", auto_now_add=True
    )
    date_limite_acceptation = models.DateTimeField(
        "Date limite d'acceptation",
        null=True,
        blank=True,
        help_text="Calculee a la creation : envoi plus le compteur "
        "F8 defini dans settings.",
    )
    rappels_envoyes = models.JSONField(
        "Rappels envoyes",
        default=list,
        help_text="Heures de rappel deja envoyees, par exemple 24 "
        "et 48 (settings MIZANE_F8_RAPPELS_HEURES).",
    )
    avocats_sollicites = models.JSONField(
        "Avocats deja sollicites",
        default=list,
        help_text="Cles primaires des avocats deja sollicites pour "
        "ce dossier, dans l'ordre. Un avocat sollicite n'est "
        "jamais sollicite une deuxieme fois (cahier, 4.7.5).",
    )
    consentement = models.BooleanField(
        "Consentement du citoyen",
        default=False,
        help_text="Consentement explicite du citoyen a la "
        "transmission du dossier.",
    )
    consentement_date = models.DateTimeField(
        "Date et heure du consentement", null=True, blank=True
    )
    budget_declare_mad = models.DecimalField(
        "Budget declare par le citoyen (DH)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Renseigne seulement si le citoyen le declare. "
        "Aucun score de solvabilite n'est calcule.",
    )
    accord_provision_explicite = models.BooleanField(
        "Accord explicite sur une provision",
        default=False,
        help_text="Vrai seulement apres accord explicite du citoyen. "
        "Mizane ne detient jamais la provision.",
    )
    date_accord_provision = models.DateTimeField(
        "Date de l'accord explicite sur la provision",
        null=True,
        blank=True,
    )

    DONNEES_PERSONNELLES = [
        "citoyen",
        "faits_resumes",
        "textes_applicables",
        "consentement",
        "consentement_date",
        "budget_declare_mad",
        "accord_provision_explicite",
        "date_accord_provision",
    ]

    class Meta:
        verbose_name = "Dossier F8"
        verbose_name_plural = "Dossiers F8"
        ordering = ["-date_envoi"]

    def __str__(self):
        return f"Dossier F8 : {self.titre} ({self.statut})"

    def save(self, *args, **kwargs):
        creation = self.pk is None
        super().save(*args, **kwargs)
        if creation and not self.date_limite_acceptation:
            # La limite ne demarre qu'a la transmission. Un dossier
            # cree deja transmis (avocat et consentement poses)
            # garde la limite a la creation, comme avant. Un
            # brouillon (sans avocat) n'a pas de limite : c'est
            # transmettre_dossier_f8 qui la fixe (voir
            # dossiers/services_f8.py).
            if self.avocat_id is not None and self.consentement:
                heures = getattr(
                    settings, "MIZANE_F8_COMPTEUR_HEURES", 72
                )
                self.date_limite_acceptation = (
                    self.date_envoi + timedelta(hours=heures)
                )
                super().save(
                    update_fields=["date_limite_acceptation"]
                )

    @property
    def compteur_expire(self):
        """Vrai si la date limite d'acceptation est depassee."""
        if not self.date_limite_acceptation:
            return False
        return timezone.now() > self.date_limite_acceptation


class Coffre(ModeleBase):
    """Coffre-fort d'un citoyen : organisation et date de depot des
    pieces. Le coffre n'est jamais une preuve legale ni un horodatage
    certifie. Donnees personnelles : contenu des pieces et existence
    meme du coffre."""

    citoyen = models.ForeignKey(
        "comptes.Citoyen",
        on_delete=models.CASCADE,
        related_name="coffres",
        verbose_name="Citoyen proprietaire",
    )
    nom = models.CharField(
        "Nom", max_length=200, default="Coffre-fort"
    )

    DONNEES_PERSONNELLES = ["citoyen", "nom"]

    class Meta:
        verbose_name = "Coffre"
        verbose_name_plural = "Coffres"

    def __str__(self):
        return f"Coffre de {self.citoyen.nom_complet} : {self.nom}"


class Piece(ModeleBase):
    """Piece deposee dans un dossier F8 ou dans un coffre.

    Une piece appartient a un dossier F8 ou a un coffre, jamais aux
    deux a la fois, jamais a aucun des deux. Fichier stocke en media/,
    sur le serveur au Maroc.
    """

    SOURCE_CHECK_LIST_F3 = "check_list_f3"
    SOURCE_COFFRE = "coffre"
    SOURCE_DOSSIER_F8 = "dossier_f8"
    SOURCES = [
        (SOURCE_CHECK_LIST_F3, "Check-list F3"),
        (SOURCE_COFFRE, "Coffre-fort"),
        (SOURCE_DOSSIER_F8, "Dossier F8"),
    ]

    dossier = models.ForeignKey(
        DossierF8,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="pieces",
        verbose_name="Dossier F8",
    )
    coffre = models.ForeignKey(
        Coffre,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="pieces",
        verbose_name="Coffre",
    )
    fichier = models.FileField(
        "Fichier", upload_to="pieces/"
    )
    nom_fichier = models.CharField("Nom exact du fichier", max_length=255)
    nature = models.CharField(
        "Nature de la piece", max_length=200, blank=True
    )
    source = models.CharField(
        "Source",
        max_length=20,
        choices=SOURCES,
        default=SOURCE_DOSSIER_F8,
    )
    date_depot = models.DateTimeField(
        "Date de depot", auto_now_add=True
    )
    numero_bordereau = models.PositiveIntegerField(
        "Numero dans le bordereau", null=True, blank=True
    )
    taille_octets = models.PositiveIntegerField(
        "Taille (octets)", null=True, blank=True
    )
    format_fichier = models.CharField(
        "Format du fichier", max_length=20, blank=True
    )

    DONNEES_PERSONNELLES = ["fichier", "nom_fichier"]

    class Meta:
        verbose_name = "Piece"
        verbose_name_plural = "Pieces"
        ordering = ["numero_bordereau", "date_depot"]

    def __str__(self):
        return self.nom_fichier

    def clean(self):
        super().clean()
        if bool(self.dossier) == bool(self.coffre):
            raise ValidationError(
                "Une piece appartient a un dossier F8 ou a un coffre, "
                "pas aux deux, pas a aucun."
            )

    def save(self, *args, **kwargs):
        if self.fichier:
            if not self.taille_octets:
                self.taille_octets = self.fichier.size
            if not self.format_fichier and self.fichier.name:
                nom = self.fichier.name
                if "." in nom:
                    self.format_fichier = nom.rsplit(".", 1)[-1].lower()
        super().save(*args, **kwargs)


class Passeport(ModeleBase):
    """Passeport juridique d'un citoyen (MRE ou chef de famille) :
    dossier prepare a l'ouverture de la succession, avocat
    destinataire du dossier prepare. Donnees personnelles : membres
    de la famille et dossier successoral."""

    STATUT_BROUILLON = "brouillon"
    STATUT_PRET = "pret"
    STATUT_TRANSMIS = "transmis"
    STATUTS = [
        (STATUT_BROUILLON, "Brouillon"),
        (STATUT_PRET, "Pret"),
        (STATUT_TRANSMIS, "Transmis"),
    ]

    citoyen = models.ForeignKey(
        "comptes.Citoyen",
        on_delete=models.CASCADE,
        related_name="passeports",
        verbose_name="Citoyen proprietaire",
    )
    membres_famille = models.JSONField(
        "Membres de la famille concernes",
        default=list,
        help_text="Liste des membres de la famille concernes par "
        "le dossier prepare.",
    )
    dossier_prepare = models.TextField(
        "Dossier prepare a l'ouverture de la succession", blank=True
    )
    personne_confiance_nom = models.CharField(
        "Personne de confiance (nom)", max_length=150, blank=True
    )
    personne_confiance_contact = models.CharField(
        "Personne de confiance (contact)", max_length=100, blank=True
    )
    inventaire_patrimoine = models.JSONField(
        "Inventaire du patrimoine", default=list
    )
    situation_familiale = models.JSONField(
        "Situation familiale", default=dict
    )
    coffre = models.ForeignKey(
        Coffre,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passeports",
        verbose_name="Coffre lie",
    )
    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passeports_recus",
        verbose_name="Avocat destinataire",
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_BROUILLON,
    )

    DONNEES_PERSONNELLES = [
        "citoyen",
        "membres_famille",
        "dossier_prepare",
        "personne_confiance_nom",
        "personne_confiance_contact",
        "inventaire_patrimoine",
        "situation_familiale",
        "avocat",
    ]

    class Meta:
        verbose_name = "Passeport"
        verbose_name_plural = "Passeports"

    def __str__(self):
        return f"Passeport de {self.citoyen.nom_complet} ({self.statut})"


class Acte(ModeleBase):
    """Acte genere par un avocat depuis un modele verifie (F5).
    L'avocat demeure seul auteur et responsable apres relecture.
    Donnees personnelles : donnees du client injectees."""

    FORMAT_DOCX = "docx"
    FORMAT_PDF = "pdf"
    FORMATS = [
        (FORMAT_DOCX, "DOCX"),
        (FORMAT_PDF, "PDF"),
    ]

    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="actes",
        verbose_name="Avocat",
    )
    modele = models.ForeignKey(
        "corpus.ModeleActe",
        on_delete=models.PROTECT,
        related_name="actes",
        verbose_name="Modele utilise",
    )
    dossier = models.ForeignKey(
        DossierF8,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="actes",
        verbose_name="Dossier lie",
    )
    donnees_injectees = models.JSONField(
        "Donnees injectees",
        default=dict,
        help_text="En-tete de cabinet et donnees du client "
        "injectees dans le modele.",
    )
    format_fichier = models.CharField(
        "Format",
        max_length=10,
        choices=FORMATS,
        default=FORMAT_DOCX,
    )
    date_generation = models.DateTimeField(
        "Date de generation", auto_now_add=True
    )
    mention_affichee = models.BooleanField(
        "Mention obligatoire affichee",
        default=False,
        help_text="Mention obligatoire affichee avant "
        "telechargement de l'acte.",
    )

    DONNEES_PERSONNELLES = ["donnees_injectees"]

    class Meta:
        verbose_name = "Acte"
        verbose_name_plural = "Actes"
        ordering = ["-date_generation"]

    def __str__(self):
        return f"Acte {self.get_format_fichier_display()} de {self.avocat.nom_complet}"


class Calcul(ModeleBase):
    """Calcul enregistre : delai, indemnite de licenciement, pension
    alimentaire ou part successorale. Sans compte, les entrees restent
    dans le navigateur et ne sont pas envoyees au serveur. Donnees
    personnelles si l'utilisateur est connecte et si les entrees
    l'identifient."""

    TYPE_DELAI = "delai"
    TYPE_INDEMNITE = "indemnite"
    TYPE_PENSION = "pension"
    TYPE_SUCCESSORAL = "successoral"
    TYPES = [
        (TYPE_DELAI, "Delai"),
        (TYPE_INDEMNITE, "Indemnite de licenciement"),
        (TYPE_PENSION, "Pension alimentaire"),
        (TYPE_SUCCESSORAL, "Successoral"),
    ]

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="calculs",
        verbose_name="Utilisateur (nul si sans compte)",
    )
    type_calcul = models.CharField(
        "Type", max_length=20, choices=TYPES
    )
    entrees = models.JSONField("Entrees saisies", default=dict)
    resultat = models.JSONField("Resultat", default=dict)
    articles = models.ManyToManyField(
        "corpus.ArticleBO",
        blank=True,
        related_name="calculs",
        verbose_name="References citees",
    )

    DONNEES_PERSONNELLES = ["utilisateur", "entrees", "resultat"]

    class Meta:
        verbose_name = "Calcul"
        verbose_name_plural = "Calculs"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Calcul {self.get_type_calcul_display()} ({self.cree_le})"


class AlerteDelai(ModeleBase):
    """Alerte delai d'un avocat (F4), liee a un dossier F8 ou a une
    affaire saisie par l'avocat. Le niveau est derive de la date
    limite : rouge a moins de 48h, orange de 48h a 7 jours, normal
    au-dela. Donnees personnelles : liee a un dossier identifie."""

    NIVEAU_ROUGE = "rouge"
    NIVEAU_ORANGE = "orange"
    NIVEAU_NORMAL = "normal"
    NIVEAUX = [
        (NIVEAU_ROUGE, "Rouge (moins de 48h)"),
        (NIVEAU_ORANGE, "Orange (48h a 7 jours)"),
        (NIVEAU_NORMAL, "Normal"),
    ]

    STATUT_ACTIVE = "active"
    STATUT_TRAITEE = "traitee"
    STATUT_DEPASSEE = "depassee"
    STATUTS = [
        (STATUT_ACTIVE, "Active"),
        (STATUT_TRAITEE, "Traitee"),
        (STATUT_DEPASSEE, "Depassee"),
    ]

    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="alertes_delai",
        verbose_name="Avocat",
        null=True,
        blank=True,
    )
    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="alertes_delai",
        verbose_name="Utilisateur",
        null=True,
        blank=True,
    )
    dossier = models.ForeignKey(
        DossierF8,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertes_delai",
        verbose_name="Dossier F8 lie",
    )
    affaire_libelle = models.CharField(
        "Affaire liee (saisie par l'avocat)",
        max_length=200,
        blank=True,
    )
    libelle = models.CharField("Libelle du delai", max_length=200)
    date_limite = models.DateTimeField("Date limite")
    niveau = models.CharField(
        "Niveau",
        max_length=10,
        choices=NIVEAUX,
        default=NIVEAU_NORMAL,
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_ACTIVE,
    )

    DONNEES_PERSONNELLES = ["dossier", "affaire_libelle", "libelle"]

    class Meta:
        verbose_name = "Alerte delai"
        verbose_name_plural = "Alertes delai"
        ordering = ["date_limite"]

    def __str__(self):
        return f"Alerte {self.niveau} : {self.libelle}"

    def calculer_niveau(self):
        """Niveau derive de la date limite : rouge a moins de 48h,
        orange de 48h a 7 jours, normal au-dela."""
        restant = self.date_limite - timezone.now()
        if restant < timedelta(hours=48):
            return self.NIVEAU_ROUGE
        if restant < timedelta(days=7):
            return self.NIVEAU_ORANGE
        return self.NIVEAU_NORMAL

    def save(self, *args, **kwargs):
        self.niveau = self.calculer_niveau()
        super().save(*args, **kwargs)


class DocumentHonoraires(ModeleBase):
    """Document d'honoraires prepare par Mizane pour relecture avocat.

    Mizane prepare le texte. L'avocat relit, signe et reste
    responsable. Mizane ne detient jamais l'argent du client.
    """

    TYPE_CONVENTION = "convention_honoraires"
    TYPE_RECU_PROVISION = "recu_provision"
    TYPES = [
        (TYPE_CONVENTION, "Convention d'honoraires"),
        (TYPE_RECU_PROVISION, "Recu de provision"),
    ]

    STATUT_A_RELIR = "a_relire"
    STATUT_SIGNE_AVOCAT = "signe_avocat"
    STATUT_ARCHIVE = "archive"
    STATUTS = [
        (STATUT_A_RELIR, "A relire par l'avocat"),
        (STATUT_SIGNE_AVOCAT, "Signe par l'avocat"),
        (STATUT_ARCHIVE, "Archive"),
    ]

    dossier = models.ForeignKey(
        DossierF8,
        on_delete=models.CASCADE,
        related_name="documents_honoraires",
        verbose_name="Dossier F8",
    )
    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="documents_honoraires",
        verbose_name="Avocat responsable",
    )
    type_document = models.CharField(
        "Type de document", max_length=30, choices=TYPES
    )
    montant_honoraires_mad = models.DecimalField(
        "Honoraires convenus (DH)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    montant_provision_mad = models.DecimalField(
        "Provision visee (DH)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    texte_prepare = models.TextField("Texte prepare pour relecture")
    statut = models.CharField(
        "Statut", max_length=20, choices=STATUTS, default=STATUT_A_RELIR
    )
    date_signature = models.DateTimeField(
        "Date de signature par l'avocat", null=True, blank=True
    )
    mizane_detient_argent = models.BooleanField(
        "Mizane detient l'argent", default=False
    )

    DONNEES_PERSONNELLES = [
        "dossier",
        "avocat",
        "montant_honoraires_mad",
        "montant_provision_mad",
        "texte_prepare",
    ]

    class Meta:
        verbose_name = "Document d'honoraires"
        verbose_name_plural = "Documents d'honoraires"
        ordering = ["-cree_le"]

    def clean(self):
        super().clean()
        if self.mizane_detient_argent:
            raise ValidationError(
                "Mizane ne detient jamais l'argent du client."
            )
        if self.dossier_id and self.avocat_id and self.dossier.avocat_id != self.avocat_id:
            raise ValidationError(
                "Le document doit rester rattache a l'avocat du dossier."
            )

    def __str__(self):
        return f"{self.get_type_document_display()} : {self.dossier.titre}"


class DateCandidateDelai(ModeleBase):
    """Date candidate extraite d'un document, a confirmer par l'avocat.

    Aucune alerte critique n'est creee avant confirmation explicite.
    """

    STATUT_A_CONFIRMER = "a_confirmer"
    STATUT_CONFIRMEE = "confirmee"
    STATUT_REJETEE = "rejetee"
    STATUTS = [
        (STATUT_A_CONFIRMER, "A confirmer par l'avocat"),
        (STATUT_CONFIRMEE, "Confirmee par l'avocat"),
        (STATUT_REJETEE, "Rejetee par l'avocat"),
    ]

    dossier = models.ForeignKey(
        DossierF8,
        on_delete=models.CASCADE,
        related_name="dates_candidates_delai",
        verbose_name="Dossier F8",
    )
    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="dates_candidates_delai",
        verbose_name="Avocat",
    )
    piece = models.ForeignKey(
        Piece,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dates_candidates_delai",
        verbose_name="Piece source",
    )
    date_candidate = models.DateField("Date candidate")
    texte_source = models.TextField("Texte source de l'extraction")
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_A_CONFIRMER,
    )
    date_confirmation = models.DateTimeField(
        "Date de confirmation", null=True, blank=True
    )
    alerte_delai = models.ForeignKey(
        AlerteDelai,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dates_candidates",
        verbose_name="Alerte creee apres confirmation",
    )

    DONNEES_PERSONNELLES = ["dossier", "texte_source"]

    class Meta:
        verbose_name = "Date candidate de delai"
        verbose_name_plural = "Dates candidates de delai"
        ordering = ["date_candidate", "id"]

    def __str__(self):
        return f"Date candidate {self.date_candidate} : {self.statut}"


class NoteVocaleIntake(ModeleBase):
    """Note vocale darija d intake citoyen. La transcription reste
    candidate jusqu a confirmation ou correction par le citoyen.
    Aucune analyse et aucune creation F8 avant confirmation."""

    STATUT_A_CONFIRMER = "a_confirmer"
    STATUT_CONFIRMEE = "confirmee"
    STATUTS = [
        (STATUT_A_CONFIRMER, "A confirmer par le citoyen"),
        (STATUT_CONFIRMEE, "Confirmee par le citoyen"),
    ]

    citoyen = models.ForeignKey(
        "comptes.Citoyen",
        on_delete=models.CASCADE,
        related_name="notes_vocales_intake",
        verbose_name="Citoyen",
    )
    transcription_candidate = models.TextField("Transcription candidate")
    transcription_confirmee = models.TextField(
        "Transcription confirmee", blank=True, default=""
    )
    statut = models.CharField(
        "Statut", max_length=20, choices=STATUTS, default=STATUT_A_CONFIRMER
    )
    date_confirmation = models.DateTimeField(
        "Date de confirmation", null=True, blank=True
    )

    DONNEES_PERSONNELLES = [
        "citoyen",
        "transcription_candidate",
        "transcription_confirmee",
    ]

    class Meta:
        verbose_name = "Note vocale intake"
        verbose_name_plural = "Notes vocales intake"
        ordering = ["-cree_le", "-id"]

    def __str__(self):
        return f"Note vocale intake {self.id} ({self.statut})"


class SuiviMahakimManuel(ModeleBase):
    """Suivi Mahakim saisi manuellement par l avocat. Mizane ne se
    connecte pas a Mahakim et ne depose rien. Les dates saisies
    peuvent creer des alertes cockpit."""

    dossier = models.ForeignKey(
        DossierF8,
        on_delete=models.CASCADE,
        related_name="suivis_mahakim_manuels",
        verbose_name="Dossier F8",
    )
    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="suivis_mahakim_manuels",
        verbose_name="Avocat",
    )
    statut_saisi = models.CharField("Statut saisi par l avocat", max_length=200)
    reference_mahakim = models.CharField(
        "Reference Mahakim saisie", max_length=100, blank=True, default=""
    )
    date_statut = models.DateField("Date du statut")
    prochaine_date = models.DateField(
        "Prochaine date saisie", null=True, blank=True
    )
    note = models.TextField("Note de l avocat", blank=True, default="")
    alerte_delai = models.ForeignKey(
        "dossiers.AlerteDelai",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suivis_mahakim_manuels",
        verbose_name="Alerte creee",
    )

    DONNEES_PERSONNELLES = ["dossier", "avocat", "reference_mahakim", "note"]

    class Meta:
        verbose_name = "Suivi Mahakim manuel"
        verbose_name_plural = "Suivis Mahakim manuels"
        ordering = ["-date_statut", "-id"]

    def clean(self):
        super().clean()
        if self.dossier_id and self.avocat_id and self.dossier.avocat_id != self.avocat_id:
            raise ValidationError(
                "Le suivi Mahakim manuel doit appartenir a l avocat du dossier."
            )

    def __str__(self):
        return f"Suivi Mahakim manuel {self.id} : {self.statut_saisi}"


class TraceGenerationPacte(ModeleBase):
    """Trace d'une generation reussie de la Fiche de Rappel Legal
    du Pacte (cahier des charges, point P1.8).

    La trace est creee uniquement apres la generation reussie du
    PDF, jamais avant et jamais en cas d'echec : aucune trace
    orpheline. L'URL enregistree est celle qui est reellement
    embarquee dans le PDF (infos["url_bo"] du generateur), apres
    validation comme URL officielle du Bulletin officiel. Le
    hachage SHA256 porte sur les octets du PDF final. Le parcours
    est optionnel : la trace est liee au parcours quand il existe
    pour l'utilisateur et la question, sinon elle est enregistree
    sans parcours."""

    parcours = models.ForeignKey(
        "parcours.Parcours",
        on_delete=models.CASCADE,
        related_name="traces_pacte",
        verbose_name="Parcours",
        null=True,
        blank=True,
    )
    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="traces_pacte",
        verbose_name="Utilisateur",
    )
    url_bo_cible = models.URLField(
        "URL du Bulletin officiel cible",
        max_length=500,
    )
    langue = models.CharField(
        "Langue", max_length=10, default="fr"
    )
    sha256_pdf = models.CharField(
        "SHA256 du PDF", max_length=64, db_index=True
    )
    genere_le = models.DateTimeField(
        "Date de generation", auto_now_add=True
    )

    DONNEES_PERSONNELLES = [
        "parcours",
        "utilisateur",
        "url_bo_cible",
    ]

    class Meta:
        verbose_name = "Trace de generation du Pacte"
        verbose_name_plural = "Traces de generation du Pacte"
        ordering = ["-genere_le"]

    def __str__(self):
        return (
            f"Trace Pacte de {self.utilisateur.email} "
            f"({self.genere_le})"
        )

# Modeles du lot alerte d impact (dev3, paquet 1) : importes a la
# fin pour la decouverte Django, comme corpus/models_veille.
from dossiers.models_alertes_impact import (  # noqa: E402,F401
    AlerteImpactDossier,
    NatureChangementBO,
)

# Modeles du Passeport de preuves (dev3, paquet 6) : importes a la
# fin pour la decouverte Django, comme les modeles d'alerte.
from dossiers.models_passeport_preuves import (  # noqa: E402,F401
    FaitChronologique,
    PasseportPreuves,
    PiecePasseport,
)

# Modeles agenda et messagerie interne (etape 1 du rattrapage des
# 47 items, 15 decembre 2026) : importes a la fin pour la
# decouverte Django, comme les modeles d alerte.
from dossiers.models_agenda_messagerie import (  # noqa: E402,F401
    Conversation,
    Message,
    RendezVous,
)
