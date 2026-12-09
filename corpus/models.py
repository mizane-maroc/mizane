"""Corpus juridique : domaines, questions verifiees, articles BO.

Regles appliquees (architecture, section 3) :
- seuls les contenus verifies au Bulletin officiel sont stockes ;
- le texte arabe du BO fait foi, les traductions sont signalees comme
  telles ;
- les textes officiels sont versionnes (la mise a jour archive
  l'ancienne version, elle ne la supprime jamais) ;
- aucun contenu juridique n'est invente : l'import vient des fichiers
  phase0-*.md fournis (commande importer_corpus).
"""
from django.db import models

from communs.constantes import (
    ARTICLE_EN_VIGUEUR,
    STATUTS_ARTICLE,
    STATUTS_VERIFICATION,
    STATUT_EN_VERIFICATION,
)
from communs.models import ModeleBase


class Domaine(ModeleBase):
    """Domaine juridique (100 domaines). Donnees publiques."""

    slug = models.SlugField("Identifiant URL", max_length=100, unique=True)
    nom = models.CharField("Nom (francais)", max_length=200)
    nom_i18n = models.JSONField(
        "Nom dans les autres langues",
        default=dict,
        help_text='Ex : {"ar": "...", "dar": "...", "en": "..."}',
    )
    nombre_questions = models.PositiveIntegerField(
        "Nombre de questions", default=0
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS_VERIFICATION,
        default=STATUT_EN_VERIFICATION,
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Domaine"
        verbose_name_plural = "Domaines"
        ordering = ["nom"]

    def __str__(self):
        return f"{self.nom} ({self.nombre_questions} questions)"


class ArticleBO(ModeleBase):
    """Article de loi cite, avec sa reference au Bulletin officiel.
    Donnees publiques. Seul le texte arabe fait foi."""

    loi_numero = models.CharField("Numero de la loi", max_length=50)
    loi_nom = models.CharField("Nom de la loi", max_length=300, blank=True)
    article_numero = models.CharField("Numero de l'article", max_length=50)
    texte_arabe = models.TextField("Texte arabe officiel", blank=True)
    traduction_francaise = models.TextField(
        "Traduction francaise (signalee comme traduction)",
        blank=True,
    )
    bo_numero = models.CharField("BO numero", max_length=50, blank=True)
    bo_date = models.DateField("BO date", null=True, blank=True)
    bo_page = models.CharField("BO page", max_length=20, blank=True)
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS_ARTICLE,
        default=ARTICLE_EN_VIGUEUR,
    )
    date_verification = models.DateField(
        "Date de derniere verification", null=True, blank=True
    )
    domaine = models.ForeignKey(
        Domaine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="articles",
        verbose_name="Domaine",
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Article BO"
        verbose_name_plural = "Articles BO"
        ordering = ["loi_numero", "article_numero"]
        unique_together = ("loi_numero", "article_numero")

    def __str__(self):
        return f"Loi {self.loi_numero}, art. {self.article_numero}"


class QuestionVerifiee(ModeleBase):
    """Question verifiee du corpus, avec sa reponse en 8 points.
    Donnees publiques. La reponse est stockee telle que verifiee, sans
    reformulation."""

    domaine = models.ForeignKey(
        Domaine,
        on_delete=models.CASCADE,
        related_name="questions",
        verbose_name="Domaine",
    )
    numero = models.PositiveIntegerField("Numero dans le domaine")
    intitule = models.TextField("Intitule (francais)")
    intitule_i18n = models.JSONField(
        "Intitule dans les autres langues",
        default=dict,
        help_text='Ex : {"ar": "...", "dar": "...", "en": "..."}',
    )
    points = models.JSONField(
        "Reponse en 8 points",
        default=dict,
        help_text='Cle "1" a "8", chaque valeur est un objet '
        '{"fr": "...", "ar": "...", "dar": "...", "en": "..."}. '
        "Une langue absente signifie : traduction pas encore fournie.",
    )
    articles = models.ManyToManyField(
        ArticleBO,
        related_name="questions",
        blank=True,
        verbose_name="Articles BO cites",
    )
    statut_verification = models.CharField(
        "Statut de verification",
        max_length=20,
        choices=STATUTS_VERIFICATION,
        default=STATUT_EN_VERIFICATION,
    )
    date_derniere_verification = models.DateField(
        "Date de derniere verification", null=True, blank=True
    )
    version = models.PositiveIntegerField("Version du contenu", default=1)

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Question verifiee"
        verbose_name_plural = "Questions verifiees"
        ordering = ["domaine", "numero"]
        unique_together = ("domaine", "numero")

    def __str__(self):
        return f"{self.domaine.slug} Q{self.numero} : {self.intitule[:80]}"

    def texte_point(self, numero_point, langue="fr"):
        """Texte d'un point (1 a 8) dans une langue, avec repli sur le
        francais si la traduction manque. Renvoie (texte, complet) ou
        complet indique si la langue demandee etait disponible."""
        point = (self.points or {}).get(str(numero_point), {})
        if not isinstance(point, dict):
            return "", False
        texte = point.get(langue)
        if texte:
            return texte, True
        if langue == "dar":
            texte_darija = self._texte_point_darija_voix(numero_point)
            if texte_darija:
                return texte_darija, True
        texte_fr = point.get("fr", "")
        return texte_fr, False

    def _texte_point_darija_voix(self, numero_point):
        """Traduction darija du modele separe voix, si disponible.

        Les traductions darija vivent hors de ``points`` pour survivre
        aux reimports du corpus. L'affichage en darija les utilise donc
        comme source quand ``points[n]["dar"]`` est absent.
        """
        cache = getattr(self, "_traduction_darija_cache", None)
        if cache is None:
            from django.apps import apps

            modele = apps.get_model("voix", "TraductionDarija")
            cache = (
                modele.objects.filter(question=self, disponible=True).first()
                if self.pk
                else None
            )
            self._traduction_darija_cache = cache or False
            cache = self._traduction_darija_cache
        if not cache:
            return ""
        numero = int(numero_point)
        if numero == 1:
            return (cache.texte_darija or "").strip()
        for entree in cache.points_darija or []:
            if isinstance(entree, dict) and int(entree.get("point", 0)) == numero:
                return (entree.get("darija") or "").strip()
        return ""


class VeilleBO(ModeleBase):
    """Suivi d'un changement detecte au Bulletin officiel. Le contenu
    du changement est public ; la liste des abonnes notifies est une
    donnee personnelle."""

    domaine = models.ForeignKey(
        Domaine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="veilles",
        verbose_name="Domaine",
    )
    article = models.ForeignKey(
        ArticleBO,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="veilles",
        verbose_name="Article",
    )
    bo_numero_detecte = models.CharField(
        "BO numero detecte", max_length=50, blank=True
    )
    bo_date_source = models.DateField(
        "Date du BO source", null=True, blank=True
    )
    loi_numero = models.CharField(
        "Numero de la loi concernee",
        max_length=50,
        blank=True,
        help_text="Renseigne pour un article nouveau (AJOUTE), "
        "sans article existant en base.",
    )
    article_numero = models.CharField(
        "Numero de l'article concerne",
        max_length=50,
        blank=True,
        help_text="Renseigne pour un article nouveau (AJOUTE).",
    )
    nature_changement = models.TextField("Nature du changement", blank=True)
    texte_arabe_nouveau = models.TextField(
        "Nouveau texte arabe", blank=True
    )
    traduction_fr_nouvelle = models.TextField(
        "Nouvelle traduction francaise", blank=True
    )
    diff_details = models.JSONField(
        "Diff structure",
        default=dict,
        help_text="Nature (AJOUTE, MODIFIE ou ABROGE), ancien "
        "texte arabe conserve pour l'archive, nouveau texte et "
        "lignes du diff.",
    )
    avis_avocat_recu = models.BooleanField(
        "Avis ecrit de l'avocat recu",
        default=False,
        help_text="Obligatoire avant toute publication, avec la "
        "confirmation humaine explicite.",
    )
    est_critique = models.BooleanField(
        "Changement critique",
        default=False,
        help_text="Coche par le validateur humain a la validation : "
        "declenche le SMS de l'alerte d'impact (lot dev3, paquet 1).",
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=[
            ("detecte", "Detecte"),
            ("brouillon", "Brouillon"),
            ("verifie", "Verifie"),
            ("publie", "Publie"),
            ("rejete", "Rejete"),
        ],
        default="detecte",
    )
    date_detection = models.DateTimeField(
        "Date de detection", auto_now_add=True
    )
    date_publication = models.DateTimeField(
        "Date de publication", null=True, blank=True
    )
    verificateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="veilles_verifiees",
        verbose_name="Verificateur",
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Veille BO"
        verbose_name_plural = "Veilles BO"
        ordering = ["-date_detection"]

    def __str__(self):
        return f"Veille {self.bo_numero_detecte} ({self.statut})"


class ModeleActe(ModeleBase):
    """Modele d'acte verifie au Bulletin officiel (redacteur F5).
    Texte du modele public ; actes generes personnels."""

    TYPE_MISE_EN_DEMEURE = "mise_en_demeure"
    TYPE_REQUETE = "requete"
    TYPE_CONCLUSIONS = "conclusions"
    TYPE_MEMOIRE_EN_DEFENSE = "memoire_en_defense"
    TYPES_ACTE = [
        (TYPE_MISE_EN_DEMEURE, "Mise en demeure"),
        (TYPE_REQUETE, "Requete"),
        (TYPE_CONCLUSIONS, "Conclusions"),
        (TYPE_MEMOIRE_EN_DEFENSE, "Memoire en defense"),
    ]

    DOMAINES_BILINGUES = [
        ("moudawana", "Moudawana"),
        ("travail", "Travail"),
        ("baux", "Baux"),
        ("societe", "Societe"),
        ("autre", "Autre"),
    ]

    # Libelle de domaine affiche sur les cartes de la page Modeles :
    # "autre" est le modele simple, dit "General", les autres sont
    # nommes par leur matiere pour que deux cartes du meme type
    # d'acte ne se ressemblent plus (ex. les trois mises en
    # demeure : General, Droit du travail, Baux).
    LIBELLES_DOMAINE_MODELE = {
        "autre": "Général",
        "travail": "Droit du travail",
        "baux": "Baux",
        "moudawana": "Moudawana",
        "societe": "Droit des sociétés",
    }

    type_acte = models.CharField(
        "Type d'acte", max_length=30, choices=TYPES_ACTE
    )
    domaine_modele = models.CharField(
        "Domaine du modele",
        max_length=20,
        choices=DOMAINES_BILINGUES,
        default="autre",
    )
    texte_modele = models.TextField("Texte du modele verifie")
    texte_modele_ar = models.TextField(
        "Texte du modele en arabe", blank=True, default=""
    )
    validation_avocat = models.BooleanField(
        "Validation avocat obtenue", default=False
    )
    date_validation_avocat = models.DateField(
        "Date de validation avocat", null=True, blank=True
    )
    avocat_validateur = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="modeles_bilingues_valides",
        verbose_name="Avocat validateur",
    )
    date_verification = models.DateField(
        "Date de verification", null=True, blank=True
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=[
            ("a_valider", "A valider par avocat"),
            ("actif", "Actif"),
            ("archive", "Archive"),
        ],
        default="actif",
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Modele d'acte"
        verbose_name_plural = "Modeles d'actes"

    @property
    def libelle_domaine_modele(self):
        """Libelle de domaine affiche sur la carte du modele."""
        return self.LIBELLES_DOMAINE_MODELE.get(
            self.domaine_modele, self.get_domaine_modele_display()
        )

    @property
    def libelle_complet(self):
        """Type d'acte et domaine, ex. "Mise en demeure - Baux".
        C'est le libelle affiche sur chaque carte de la page
        Modeles et dans la liste du redacteur : deux modeles du
        meme type ne portent plus jamais le meme libelle."""
        return f"{self.get_type_acte_display()} - {self.libelle_domaine_modele}"

    def __str__(self):
        return f"{self.get_type_acte_display()} ({self.statut})"


class ModelePersonnelAvocat(ModeleBase):
    """Modele personnel d'un avocat : ses propres modeles d'actes et
    documents de travail, enregistres dans son compte pour ne pas
    refaire le travail depuis zero a chaque fois. Visible uniquement
    par l'avocat proprietaire."""

    ACTIVATION_A_CONTROLER = "a_controler"
    ACTIVATION_ACTIF = "actif"
    ACTIVATION_ARCHIVE = "archive"
    STATUTS_ACTIVATION = [
        (ACTIVATION_A_CONTROLER, "A controler avant activation"),
        (ACTIVATION_ACTIF, "Actif dans le redacteur"),
        (ACTIVATION_ARCHIVE, "Archive"),
    ]

    SOURCE_SAISIE = "saisie"
    SOURCE_IMPORT_TEXTE = "import_texte"
    SOURCE_ASSISTANCE = "assistance"
    SOURCES_MIGRATION = [
        (SOURCE_SAISIE, "Saisie directe"),
        (SOURCE_IMPORT_TEXTE, "Import de texte"),
        (SOURCE_ASSISTANCE, "Configuration assistee"),
    ]

    avocat = models.ForeignKey(
        "comptes.Avocat",
        on_delete=models.CASCADE,
        related_name="modeles_personnels",
        verbose_name="Avocat proprietaire",
    )
    titre = models.CharField("Titre", max_length=200)
    type_acte = models.CharField(
        "Type d'acte",
        max_length=30,
        choices=ModeleActe.TYPES_ACTE + [("autre", "Autre document")],
        default="autre",
    )
    texte = models.TextField("Texte du modele")
    statut_activation = models.CharField(
        "Statut d'activation",
        max_length=20,
        choices=STATUTS_ACTIVATION,
        default=ACTIVATION_ACTIF,
    )
    source_migration = models.CharField(
        "Source de migration",
        max_length=20,
        choices=SOURCES_MIGRATION,
        default=SOURCE_SAISIE,
    )
    date_controle_activation = models.DateTimeField(
        "Date de controle avant activation", null=True, blank=True
    )
    note_controle = models.CharField(
        "Note de controle", max_length=255, blank=True
    )

    DONNEES_PERSONNELLES = ["titre", "texte", "note_controle"]

    class Meta:
        verbose_name = "Modele personnel d'avocat"
        verbose_name_plural = "Modeles personnels d'avocats"
        ordering = ["-modifie_le"]

    def __str__(self):
        return f"{self.titre} ({self.get_type_acte_display()})"


class JourFerie(ModeleBase):
    """Jour ferie marocain, utilise par le calculateur de delais et les
    alertes. Les fetes religieuses dependent du calendrier lunaire :
    leurs dates sont a confirmer chaque annee, jamais codees en dur
    au-dela de l'annee en cours."""

    date = models.DateField("Date", unique=True)
    libelle = models.CharField("Libelle", max_length=200)
    type_jour = models.CharField(
        "Type",
        max_length=20,
        choices=[("fixe", "Fixe"), ("religieux", "Religieux")],
        default="fixe",
    )
    annee = models.PositiveIntegerField("Annee")

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Jour ferie"
        verbose_name_plural = "Jours feries"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} : {self.libelle}"


# Modeles P1.7 (fichier separe, importe ici pour que Django les
# decouvre) : abonnements de veille, archives et notifications.
from corpus.models_veille import (  # noqa: E402,F401
    AbonnementDomaineVeille,
    ArchiveArticleBO,
    NotificationVeilleBO,
)
