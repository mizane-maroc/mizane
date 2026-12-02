"""Parcours guide F3, verificateur F10 et favoris (Lot 2).

- Parcours : progression d'un citoyen sur une question verifiee.
  Les etapes et les pieces cochees sont des numeros d'ordre dans
  les listes decoupees par parcours.services a partir des points
  4 et 5 du corpus, jamais du contenu recopie. Si le texte du
  corpus change, les numeros peuvent designer un autre element :
  limite connue, a revoir si le corpus est reimporte avec des
  textes modifies.
- Favori : une question verifiee marquee par un citoyen.
- VerificationF10 : reponses d'un utilisateur aux points de
  controle tires du corpus (points 4 et 5). Le resultat est une
  liste de points a controler, jamais une piece, jamais une
  conclusion sur le fond.
"""
from django.conf import settings
from django.db import models

from communs.constantes import LANGUE_FR, LANGUES
from communs.models import ModeleBase
from parcours.services import contenu_parcours, points_controle


class Parcours(ModeleBase):
    """Progression d'un citoyen sur une question verifiee (F3)."""

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="parcours",
        verbose_name="Citoyen",
    )
    question = models.ForeignKey(
        "corpus.QuestionVerifiee",
        on_delete=models.CASCADE,
        related_name="parcours",
        verbose_name="Question verifiee",
    )
    etapes_cochees = models.JSONField(
        "Etapes cochees (numeros d'ordre du point 4)",
        default=list,
        help_text="Numeros d'ordre des elements du point 4 coches.",
    )
    pieces_cochees = models.JSONField(
        "Pieces cochees (numeros d'ordre du point 5)",
        default=list,
        help_text="Numeros d'ordre des elements du point 5 coches.",
    )

    DONNEES_PERSONNELLES = [
        "utilisateur",
        "etapes_cochees",
        "pieces_cochees",
    ]

    class Meta:
        verbose_name = "Parcours"
        verbose_name_plural = "Parcours"
        ordering = ["-cree_le"]
        unique_together = ("utilisateur", "question")

    def __str__(self):
        return f"Parcours de {self.utilisateur.email} : {self.question}"

    def contenu(self, langue="fr"):
        """Contenu du parcours, lu dans le corpus."""
        return contenu_parcours(self.question, langue)

    def total_a_cocher(self, langue="fr"):
        """Nombre total d'elements cochables (etapes et pieces)."""
        contenu = self.contenu(langue)
        return len(contenu["etapes"]) + len(contenu["pieces"])

    def nombre_coches(self, langue="fr"):
        """Nombre d'elements coches, bornes aux listes actuelles."""
        contenu = self.contenu(langue)
        etapes_valides = [
            ordre
            for ordre in self.etapes_cochees
            if isinstance(ordre, int)
            and 0 <= ordre < len(contenu["etapes"])
        ]
        pieces_valides = [
            ordre
            for ordre in self.pieces_cochees
            if isinstance(ordre, int)
            and 0 <= ordre < len(contenu["pieces"])
        ]
        return len(etapes_valides) + len(pieces_valides)

    @property
    def termine(self):
        """Vrai quand chaque element cochable est coche."""
        total = self.total_a_cocher()
        return total > 0 and self.nombre_coches() >= total


class ArgumentMiroir(ModeleBase):
    """Argument du Miroir de l'Adversaire (F9, cahier des charges,
    section 4.14.4).

    Pour une question verifiee, un des 3 arguments juridiques que
    l'avocat adverse risque d'utiliser, avec la preuve a reunir
    des aujourd'hui pour le bloquer. Chaque argument cite un
    article BO qui existe dans le corpus (jamais un numero
    invente). Descriptif seulement : jamais de prediction de
    l'issue, jamais de probabilite, jamais de date. Le contenu est
    charge par la commande charger_miroir, a partir des articles
    BO verifies du corpus."""

    question = models.ForeignKey(
        "corpus.QuestionVerifiee",
        on_delete=models.CASCADE,
        related_name="arguments_miroir",
        verbose_name="Question verifiee",
    )
    ordre = models.PositiveSmallIntegerField(
        "Ordre (1, 2 ou 3)",
        help_text="Position de l'argument dans le miroir.",
    )
    argument = models.TextField(
        "Argument adverse",
        help_text="Ce que l'avocat adverse risque d'utiliser.",
    )
    preuve_a_reunir = models.TextField(
        "Preuve a reunir",
        help_text="Ce qu'il faut reunir des aujourd'hui pour "
        "bloquer cet argument.",
    )
    article = models.ForeignKey(
        "corpus.ArticleBO",
        on_delete=models.PROTECT,
        related_name="arguments_miroir",
        verbose_name="Article BO cite",
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Argument Miroir"
        verbose_name_plural = "Arguments Miroir"
        ordering = ["question", "ordre"]
        unique_together = ("question", "ordre")

    def __str__(self):
        return (
            f"Miroir {self.question} : argument {self.ordre} "
            f"(Loi {self.article.loi_numero}, "
            f"art. {self.article.article_numero})"
        )


class Favori(ModeleBase):
    """Question verifiee marquee en favori par un citoyen."""

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.CASCADE,
        related_name="favoris",
        verbose_name="Citoyen",
    )
    question = models.ForeignKey(
        "corpus.QuestionVerifiee",
        on_delete=models.CASCADE,
        related_name="favoris",
        verbose_name="Question verifiee",
    )

    DONNEES_PERSONNELLES = ["utilisateur"]

    class Meta:
        verbose_name = "Favori"
        verbose_name_plural = "Favoris"
        ordering = ["-cree_le"]
        unique_together = ("utilisateur", "question")

    def __str__(self):
        return f"Favori de {self.utilisateur.email} : {self.question}"


class VerificationF10(ModeleBase):
    """Reponses aux points de controle du verificateur F10.

    Les reponses sont un dictionnaire cle vers choix, ou la cle
    est celle de parcours.services.points_controle ("e0", "p1"...).
    Un point sans reponse compte comme a controler : le produit ne
    conclut jamais qu'un point est regle sans que l'utilisateur
    l'ait dit.
    """

    CHOIX_CONTROLE = "controle"
    CHOIX_A_CONTROLER = "a_controler"
    CHOIX_SANS_OBJET = "sans_objet"
    CHOIX = [
        (CHOIX_CONTROLE, "Controle"),
        (CHOIX_A_CONTROLER, "A controler"),
        (CHOIX_SANS_OBJET, "Sans objet"),
    ]

    utilisateur = models.ForeignKey(
        "comptes.Utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verifications_f10",
        verbose_name="Citoyen",
        help_text="Nul si la verification est faite sans compte.",
    )
    question = models.ForeignKey(
        "corpus.QuestionVerifiee",
        on_delete=models.CASCADE,
        related_name="verifications_f10",
        verbose_name="Question verifiee",
    )
    reponses = models.JSONField(
        "Reponses aux points de controle",
        default=dict,
        help_text='Cle du point de controle vers choix ("controle", '
        '"a_controler" ou "sans_objet").',
    )

    DONNEES_PERSONNELLES = ["utilisateur", "reponses"]

    class Meta:
        verbose_name = "Verification F10"
        verbose_name_plural = "Verifications F10"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Verification F10 : {self.question}"

    def points_a_controler(self, langue="fr"):
        """Liste des points a controler : tout point qui n'est ni
        marque controle, ni marque sans objet. Descriptif seulement,
        jamais une conclusion sur le fond."""
        controles = points_controle(self.question, langue)
        return [
            point
            for point in controles
            if self.reponses.get(point["cle"])
            not in (self.CHOIX_CONTROLE, self.CHOIX_SANS_OBJET)
        ]


class FilWhatsAppGuide(ModeleBase):
    """Fil de conversation du parcours guide WhatsApp (paquet 3).

    Mode simulation uniquement tant que le compte WhatsApp Business
    n'est pas active (activation apres la creation de la societe).
    Le fil est lie a une SessionDiagnostic (paquet 2) pour reprendre
    le meme parcours sur le web mobile. Donnees personnelles
    (loi 09-08) : utilisateur, reponses et contexte de bascule.
    """

    ETAPE_ACCUEIL_LANGUE = "accueil_langue"
    ETAPE_ORIENTATION_E1 = "orientation_e1"
    ETAPE_RAPPEL_DELAI = "rappel_delai"
    ETAPE_ALERTE_PUBLIEE = "alerte_publiee"
    ETAPE_PAIEMENT_ESPECES = "paiement_especes"
    ETAPE_BASCULE_WEB = "bascule_web"

    ETAPES = [
        (ETAPE_ACCUEIL_LANGUE, "Accueil et choix de la langue"),
        (ETAPE_ORIENTATION_E1, "Orientation par l'arbre E1"),
        (ETAPE_RAPPEL_DELAI, "Rappel de delai"),
        (ETAPE_ALERTE_PUBLIEE, "Alerte publiee"),
        (ETAPE_PAIEMENT_ESPECES, "Paiement en especes"),
        (ETAPE_BASCULE_WEB, "Bascule vers le web mobile"),
    ]

    STATUT_EN_COURS = "en_cours"
    STATUT_BASCULE_WEB = "bascule_web"
    STATUT_TERMINE = "termine"
    STATUT_ABANDONNE = "abandonne"

    STATUTS = [
        (STATUT_EN_COURS, "En cours"),
        (STATUT_BASCULE_WEB, "Bascule vers le web mobile"),
        (STATUT_TERMINE, "Termine"),
        (STATUT_ABANDONNE, "Abandonne"),
    ]

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="fils_whatsapp_guides",
        verbose_name="Utilisateur",
    )
    session_diagnostic = models.ForeignKey(
        "moteur.SessionDiagnostic",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fils_whatsapp",
        verbose_name="Session de diagnostic liee",
    )
    domaine = models.ForeignKey(
        "corpus.Domaine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fils_whatsapp",
        verbose_name="Domaine oriente",
    )
    langue = models.CharField(
        "Langue du fil",
        max_length=5,
        choices=LANGUES,
        default=LANGUE_FR,
    )
    etape_courante = models.CharField(
        "Etape courante",
        max_length=32,
        choices=ETAPES,
        default=ETAPE_ACCUEIL_LANGUE,
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_EN_COURS,
    )
    historique_etapes = models.JSONField(
        "Historique des etapes visitees", default=list, blank=True
    )
    reponses = models.JSONField(
        "Reponses collectees", default=dict, blank=True
    )
    contexte_bascule = models.JSONField(
        "Contexte de bascule web mobile", default=dict, blank=True
    )

    DONNEES_PERSONNELLES = [
        "utilisateur",
        "reponses",
        "contexte_bascule",
        "historique_etapes",
    ]

    class Meta:
        verbose_name = "Fil WhatsApp guide"
        verbose_name_plural = "Fils WhatsApp guides"
        ordering = ["-modifie_le"]

    def __str__(self):
        return (
            f"Fil WhatsApp #{self.pk} ({self.langue}) "
            f"etape {self.etape_courante}"
        )


class TraceEnvoiWhatsAppGuide(ModeleBase):
    """Trace d'un message du parcours guide WhatsApp.

    En mode simulation, aucun appel reseau n'est emis : la trace
    prouve ce qui aurait ete envoye. Donnee personnelle : le corps
    du message peut contenir des elements du parcours du citoyen.
    """

    MODE_SIMULATION = "simulation"
    MODES = [(MODE_SIMULATION, "Simulation (aucun envoi reel)")]

    STATUT_SIMULE = "simule"
    STATUT_ECHEC = "echec"
    STATUTS = [
        (STATUT_SIMULE, "Simule"),
        (STATUT_ECHEC, "Echec"),
    ]

    fil = models.ForeignKey(
        "parcours.FilWhatsAppGuide",
        on_delete=models.CASCADE,
        related_name="traces_envoi",
        verbose_name="Fil WhatsApp guide",
    )
    etape = models.CharField("Etape", max_length=32)
    destinataire = models.CharField("Destinataire", max_length=32)
    corps = models.TextField("Corps du message")
    mode = models.CharField(
        "Mode d'envoi",
        max_length=20,
        choices=MODES,
        default=MODE_SIMULATION,
    )
    statut = models.CharField(
        "Statut",
        max_length=20,
        choices=STATUTS,
        default=STATUT_SIMULE,
    )
    erreur = models.TextField("Erreur eventuelle", blank=True, default="")

    DONNEES_PERSONNELLES = ["destinataire", "corps"]

    class Meta:
        verbose_name = "Trace d'envoi WhatsApp guide"
        verbose_name_plural = "Traces d'envoi WhatsApp guide"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Trace WhatsApp #{self.pk} etape {self.etape} ({self.statut})"
