"""Comptes et roles : utilisateur, citoyen, avocat, session, convention.

Regles appliquees (architecture, section 5) :
- un utilisateur a un seul role a la fois (citoyen, avocat ou admin) ;
- un avocat ne peut pas etre aussi citoyen avec le meme compte ;
- le MRE est un profil de citoyen (Citoyen.est_mre), pas un role separe ;
- les donnees personnelles sont marquees par DONNEES_PERSONNELLES
  (loi 09-08) sur chaque modele.
"""
import re

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


def nettoyer_texte_simple(valeur):
    """Nettoie un champ texte court (nom, ville, barreau).

    Accepte une chaine ou une liste, deballe une representation
    de liste Python ("['hamza ']") et coupe les espaces. Ne
    renvoie jamais une liste : un nom ne s'affiche donc jamais
    avec crochets ni apostrophe, meme si la valeur stockee ou
    recue est une representation de liste.
    """
    if isinstance(valeur, (list, tuple)):
        valeur = valeur[0] if valeur else ""
    if not isinstance(valeur, str):
        return ""
    valeur = valeur.strip()
    correspondance = re.fullmatch(
        r"\[\s*(['\"])(.*?)\1\s*\]", valeur, flags=re.DOTALL
    )
    if correspondance:
        valeur = correspondance.group(2).strip()
    return valeur


from communs.constantes import (
    LANGUE_FR,
    LANGUES,
    PALIER_1,
    PALIERS,
    ROLE_CITOYEN,
    ROLES,
    SPECIALITES,
)
from communs.models import ModeleBase


class UtilisateurManager(BaseUserManager):
    """Manager sans champ username : l'identifiant est le courriel."""

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Le courriel est obligatoire.")
        email = self.normalize_email(email)
        utilisateur = self.model(email=email, **extra_fields)
        utilisateur.set_password(password)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "admin")
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Un superutilisateur doit avoir is_staff vrai.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(
                "Un superutilisateur doit avoir is_superuser vrai."
            )
        return self.create_user(email, password, **extra_fields)


class Utilisateur(AbstractUser):
    """Compte Mizane. Connexion par courriel (ou telephone, voir le
    backend EmailOrPhoneBackend). Le champ username de Django est
    retire : l'identifiant est le courriel."""

    username = None
    email = models.EmailField("Courriel", unique=True)
    telephone = models.CharField(
        "Telephone",
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        help_text="Numero de telephone, utilise aussi pour la connexion.",
    )
    role = models.CharField(
        "Role",
        max_length=10,
        choices=ROLES,
        default=ROLE_CITOYEN,
    )
    langue_preferee = models.CharField(
        "Langue preferee",
        max_length=5,
        choices=LANGUES,
        default=LANGUE_FR,
    )
    formule_gratuite = models.BooleanField(
        "Formule gratuite",
        default=False,
        help_text="Vrai quand le compte a choisi la formule gratuite "
        "temporaire (tests, avant la societe). Aucun paiement, "
        "aucun abonnement payant.",
    )
    secret_totp_chiffre = models.CharField(
        "Secret TOTP chiffre",
        max_length=255,
        blank=True,
        default="",
        help_text="Secret de double authentification, chiffre "
        "avec SECRET_KEY (voir comptes/totp.py). Jamais en clair.",
    )
    double_auth_activee = models.BooleanField(
        "Double authentification activee",
        default=False,
        help_text="Vrai quand le code TOTP a ete verifie une fois "
        "a l'activation. Obligatoire pour admin et avocats "
        "paliers 2 et 3, optionnelle pour les citoyens.",
    )
    echecs_connexion = models.PositiveIntegerField(
        "Echecs de connexion consecutifs",
        default=0,
        help_text="Compteur persistant en base : 5 echecs "
        "bloquent le compte 30 minutes.",
    )
    bloque_jusqu_a = models.DateTimeField(
        "Bloque jusqu a",
        null=True,
        blank=True,
        help_text="Fin du blocage apres 5 echecs de connexion.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UtilisateurManager()

    DONNEES_PERSONNELLES = ["email", "telephone", "langue_preferee"]

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"

    def __str__(self):
        return self.email

    @property
    def est_citoyen(self):
        return self.role == "citoyen"

    @property
    def est_avocat(self):
        return self.role == "avocat"

    @property
    def est_admin(self):
        return self.role == "admin"

    @property
    def double_auth_obligatoire(self):
        """2FA obligatoire pour admin et avocats paliers 2 et 3,
        optionnelle pour les citoyens et les avocats palier 1
        (decision Lot 1 n. 7 tranchee le 18 novembre 2026)."""
        if self.role == "admin":
            return True
        from django.conf import settings

        if getattr(settings, "MIZANE_ACCES_OUVERT", False):
            return False
        if self.role != "avocat":
            return False
        profil = getattr(self, "profil_avocat", None)
        if profil is None:
            return False
        return profil.palier in (2, 3)

    @property
    def double_auth_configuree(self):
        """Vrai quand un secret est enregistre et active."""
        return bool(self.secret_totp_chiffre) and bool(
            self.double_auth_activee
        )

    def secret_totp(self):
        """Secret TOTP en clair, dechiffre a la demande seulement.
        Renvoie None si aucun secret n'est enregistre."""
        if not self.secret_totp_chiffre:
            return None
        from .totp import dechiffrer_secret

        return dechiffrer_secret(self.secret_totp_chiffre)

    def definir_secret_totp(self, secret):
        """Enregistre un secret TOTP chiffre, sans l'activer :
        l'activation exige la verification d'un code."""
        from .totp import chiffrer_secret

        self.secret_totp_chiffre = chiffrer_secret(secret)

    @property
    def connexion_bloquee(self):
        """Vrai tant que le blocage apres 5 echecs court."""
        if self.bloque_jusqu_a is None:
            return False
        return timezone.now() < self.bloque_jusqu_a

    def minutes_blocage_restantes(self):
        """Minutes entieres restantes de blocage, 0 si non bloque."""
        if not self.connexion_bloquee:
            return 0
        secondes = (
            self.bloque_jusqu_a - timezone.now()
        ).total_seconds()
        return max(1, int(-(-secondes // 60)))


class Specialite(ModeleBase):
    """Specialite d'avocat (famille, travail, immobilier, MRE,
    commercial, circulation). Donnees publiques."""

    nom = models.CharField(
        "Nom",
        max_length=80,
        choices=SPECIALITES,
        unique=True,
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Specialite"
        verbose_name_plural = "Specialites"
        ordering = ["nom"]

    def __str__(self):
        return self.get_nom_display()


class Citoyen(ModeleBase):
    """Profil citoyen, lie a un compte de role citoyen."""

    utilisateur = models.OneToOneField(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="profil_citoyen",
        verbose_name="Compte",
    )
    nom_complet = models.CharField("Nom complet", max_length=200)
    telephone = models.CharField("Telephone", max_length=20, blank=True)
    ville = models.CharField("Ville", max_length=100, blank=True)
    pays_residence = models.CharField(
        "Pays de residence", max_length=100, default="Maroc"
    )
    est_mre = models.BooleanField(
        "MRE (Marocain resident a l'etranger)",
        default=False,
        help_text="Profil MRE : parcours special, coffre-fort familial "
        "et passeport juridique. Ce n'est pas un role separe.",
    )
    consentements = models.JSONField(
        "Consentements",
        default=dict,
        help_text="Consentements explicites (par exemple F8), avec date.",
    )

    DONNEES_PERSONNELLES = [
        "nom_complet",
        "telephone",
        "ville",
        "pays_residence",
        "est_mre",
    ]

    class Meta:
        verbose_name = "Citoyen"
        verbose_name_plural = "Citoyens"

    def save(self, *args, **kwargs):
        self.nom_complet = nettoyer_texte_simple(self.nom_complet)
        self.ville = nettoyer_texte_simple(self.ville)
        super().save(*args, **kwargs)

    def __str__(self):
        return nettoyer_texte_simple(self.nom_complet)


class Avocat(ModeleBase):
    """Profil avocat, lie a un compte de role avocat."""

    utilisateur = models.OneToOneField(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="profil_avocat",
        verbose_name="Compte",
    )
    nom_complet = models.CharField("Nom complet", max_length=200)
    ville = models.CharField("Ville", max_length=100)
    barreau = models.CharField("Barreau", max_length=100)
    annees_barreau = models.PositiveSmallIntegerField(
        "Annees au barreau", null=True, blank=True
    )
    taille_cabinet = models.PositiveSmallIntegerField(
        "Taille du cabinet (nombre d'avocats)", null=True, blank=True
    )
    specialites = models.ManyToManyField(
        Specialite,
        related_name="avocats",
        verbose_name="Specialites",
    )
    palier = models.PositiveSmallIntegerField(
        "Palier",
        choices=PALIERS,
        default=PALIER_1,
        help_text="Palier 1 : vitrine seulement, pas de dossier F8.",
    )
    est_pilote = models.BooleanField(
        "Avocat pilote",
        default=False,
    )
    en_tete_cabinet = models.FileField(
        "En-tete du cabinet",
        upload_to="en_tetes/",
        null=True,
        blank=True,
    )
    photo = models.ImageField(
        "Photo de profil",
        upload_to="avocats/photos/",
        null=True,
        blank=True,
        help_text="Photo affichee dans l'annuaire des avocats. "
        "Avocats seulement : aucun champ photo cote citoyen.",
    )
    convention_pilote_signee = models.BooleanField(
        "Convention pilote signee",
        default=False,
    )
    justificatif_barreau_verifie = models.BooleanField(
        "Justificatif d'inscription au barreau verifie",
        default=False,
        help_text="Verifie par le back-office avant toute "
        "activation du pilote (cahier, lot E).",
    )
    est_validateur_bo = models.BooleanField(
        "Avocat validateur BO",
        default=False,
    )
    habitue_dossiers_mre = models.BooleanField(
        "Habitué aux dossiers MRE",
        default=False,
        help_text="Fait declare par l'avocat pour un filtre factuel. "
        "Aucun classement ni mise en avant n'est lie a ce champ.",
    )

    DONNEES_PERSONNELLES = [
        "nom_complet",
        "ville",
        "barreau",
        "en_tete_cabinet",
        "photo",
    ]

    class Meta:
        verbose_name = "Avocat"
        verbose_name_plural = "Avocats"

    def save(self, *args, **kwargs):
        self.nom_complet = nettoyer_texte_simple(self.nom_complet)
        self.ville = nettoyer_texte_simple(self.ville)
        self.barreau = nettoyer_texte_simple(self.barreau)
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{nettoyer_texte_simple(self.nom_complet)} "
            f"({nettoyer_texte_simple(self.ville)}, "
            f"palier {self.palier})"
        )

    def fiche_complete(self):
        """Fiche remplie : nom, ville, barreau et au moins une
        specialite. Ne dit rien de la verification du barreau,
        qui reste une etape de back-office."""
        if not (self.nom_complet or "").strip():
            return False
        if not (self.ville or "").strip():
            return False
        if not (self.barreau or "").strip():
            return False
        return self.specialites.exists()

    def peut_recevoir_f8(self):
        """Seuls les paliers 2 et 3 recoivent des dossiers F8."""
        from django.conf import settings

        if getattr(settings, "MIZANE_ACCES_OUVERT", False):
            return True
        return self.palier in (2, 3)


class SessionUtilisateur(ModeleBase):
    """Session suivie d'un utilisateur, pour la revocation.

    La session Django elle-meme reste geree par Django ; ce modele
    enregistre chaque connexion (signal user_logged_in) et permet la
    deconnexion sur tous les appareils et la revocation par l'admin.
    """

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="sessions_suivies",
        verbose_name="Utilisateur",
    )
    cle_session = models.CharField(
        "Cle de session Django",
        max_length=64,
        unique=True,
    )
    appareil = models.CharField("Appareil", max_length=200, blank=True)
    date_expiration = models.DateTimeField("Date d'expiration")
    active = models.BooleanField("Active", default=True)

    DONNEES_PERSONNELLES = ["appareil"]

    class Meta:
        verbose_name = "Session utilisateur"
        verbose_name_plural = "Sessions utilisateur"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.utilisateur.email} ({self.cle_session[:8]}...)"

    def revoquer(self):
        """Revoque cette session. L'evenement est inscrit au journal."""
        self.active = False
        self.save(update_fields=["active", "modifie_le"])

    @classmethod
    def revoquer_toutes(cls, utilisateur):
        """Revoque toutes les sessions actives d'un utilisateur."""
        cls.objects.filter(utilisateur=utilisateur, active=True).update(
            active=False
        )


# Alphabet des codes de recuperation : sans 0, O, 1 et I, pour
# eviter les confusions a la saisie. Un code a 8 caracteres.
ALPHABET_CODES_RECUPERATION = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
NOMBRE_CODES_RECUPERATION = 10


class CodeRecuperation(ModeleBase):
    """Code de recuperation de la double authentification, a usage
    unique. A utiliser a la connexion quand le code TOTP est perdu
    (application d'authentification perdue ou telephone change).

    Seule l'empreinte du code est conservee en base (hachage
    PBKDF2 de Django, comme un mot de passe). Le code en clair
    n'est affiche qu'une seule fois, au moment de sa generation.
    Generer de nouveaux codes annule les anciens non utilises.
    """

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="codes_recuperation",
        verbose_name="Utilisateur",
    )
    code_hache = models.CharField(
        "Code hache",
        max_length=255,
    )
    utilise = models.BooleanField("Utilise", default=False)
    utilise_le = models.DateTimeField(
        "Utilise le", null=True, blank=True
    )

    DONNEES_PERSONNELLES = []

    class Meta:
        verbose_name = "Code de recuperation"
        verbose_name_plural = "Codes de recuperation"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Code de recuperation de {self.utilisateur.email} "
            f"({'utilise' if self.utilise else 'actif'})"
        )

    @classmethod
    def _normaliser(cls, code):
        """Code saisi : sans tirets ni espaces, en majuscules."""
        return (
            str(code or "")
            .strip()
            .replace("-", "")
            .replace(" ", "")
            .upper()
        )

    @classmethod
    def _generer_code_clair(cls):
        """Un code en clair, affiche sous la forme XXXX-XXXX."""
        import secrets

        brut = "".join(
            secrets.choice(ALPHABET_CODES_RECUPERATION)
            for _ in range(8)
        )
        return f"{brut[:4]}-{brut[4:]}"

    @classmethod
    def generer_pour(cls, utilisateur):
        """Cree 10 nouveaux codes pour l'utilisateur et annule les
        anciens non utilises. Renvoie la liste des codes en clair,
        a afficher une seule fois."""
        cls.objects.filter(utilisateur=utilisateur, utilise=False).delete()
        codes_clairs = []
        for _ in range(NOMBRE_CODES_RECUPERATION):
            code_clair = cls._generer_code_clair()
            cls.objects.create(
                utilisateur=utilisateur,
                code_hache=make_password(cls._normaliser(code_clair)),
            )
            codes_clairs.append(code_clair)
        return codes_clairs

    @classmethod
    def verifier(cls, code, utilisateur):
        """Vrai si le code correspond a un code non utilise de
        l'utilisateur. Le code est alors marque utilise et ne peut
        plus servir. Comparaison en temps constant (check_password).
        """
        normalise = cls._normaliser(code)
        if len(normalise) != 8:
            return False
        for enregistrement in cls.objects.filter(
            utilisateur=utilisateur, utilise=False
        ):
            if check_password(normalise, enregistrement.code_hache):
                enregistrement.utilise = True
                enregistrement.utilise_le = timezone.now()
                enregistrement.save(
                    update_fields=["utilise", "utilise_le"]
                )
                return True
        return False


class AlerteConnexion(ModeleBase):
    """Connexion reussie depuis un appareil ou une adresse IP
    nouvelle pour le compte. Affichee dans la page Securite, et
    envoyee par courriel quand la configuration SMTP le permet
    (voir comptes/services_securite.py)."""

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="alertes_connexion",
        verbose_name="Utilisateur",
    )
    adresse_ip = models.GenericIPAddressField(
        "Adresse IP", null=True, blank=True
    )
    appareil = models.CharField("Appareil", max_length=200, blank=True)
    nouvel_appareil = models.BooleanField(
        "Nouvel appareil", default=False
    )
    nouvelle_adresse_ip = models.BooleanField(
        "Nouvelle adresse IP", default=False
    )
    courriel_envoye = models.BooleanField(
        "Courriel envoye", default=False
    )

    DONNEES_PERSONNELLES = ["adresse_ip", "appareil"]

    class Meta:
        verbose_name = "Alerte de connexion"
        verbose_name_plural = "Alertes de connexion"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Connexion de {self.utilisateur.email} "
            f"({self.appareil or 'appareil inconnu'})"
        )


class ConventionPilote(ModeleBase):
    """Convention pilote signee par un avocat (1 mois gratuit, palier 2,
    frais d'entree 0 DH pendant le pilote)."""

    avocat = models.OneToOneField(
        Avocat,
        on_delete=models.CASCADE,
        related_name="convention_pilote",
        verbose_name="Avocat",
    )
    date_signature = models.DateField("Date de signature")
    palier_offert = models.PositiveSmallIntegerField(
        "Palier offert pendant le pilote",
        choices=PALIERS,
        default=2,
    )
    frais_entree_dh = models.DecimalField(
        "Frais d'entree (DH)",
        max_digits=10,
        decimal_places=2,
        default=0,
    )
    date_activation = models.DateTimeField(
        "Date d'activation du pilote",
        null=True,
        blank=True,
        help_text="Posee a l'activation. Tant qu'elle est vide, "
        "l'avocat n'a jamais eu de pilote.",
    )
    date_fin = models.DateTimeField(
        "Date de fin du pilote",
        null=True,
        blank=True,
        help_text="Activation plus la duree du pilote "
        "(MIZANE_TARIFS pilote_duree_jours).",
    )
    palier_avant_pilote = models.PositiveSmallIntegerField(
        "Palier avant le pilote",
        choices=PALIERS,
        null=True,
        blank=True,
        help_text="Palier de l'avocat avant l'activation, "
        "restaure a l'expiration. Un palier 3 reste palier 3.",
    )
    rappels_envoyes = models.JSONField(
        "Rappels pilote envoyes",
        default=list,
        help_text="Jours de rappel deja envoyes, par exemple "
        "j23, j27, j29 (cahier, 4.11.4).",
    )
    session_retour_prevue = models.BooleanField(
        "Session retour prevue", default=False
    )
    session_retour_realisee = models.BooleanField(
        "Session retour realisee", default=False
    )
    duree_session_retour_minutes = models.PositiveSmallIntegerField(
        "Duree de la session retour (minutes)", default=15
    )

    DONNEES_PERSONNELLES = ["avocat"]

    class Meta:
        verbose_name = "Convention pilote"
        verbose_name_plural = "Conventions pilotes"

    def __str__(self):
        return f"Convention pilote de {self.avocat.nom_complet}"


class JetonAPI(ModeleBase):
    """Jeton d'authentification des API JSON (decision Lot 1
    n. 9 tranchee le 18 novembre 2026).

    La cle brute n'est affichee qu'une seule fois, a l'emission
    (commande jeton_api). En base, seule son empreinte SHA-256
    est conservee, avec ses 8 premiers caracteres (prefixe) pour
    l'identifier dans l'administration. Un jeton revoque ne
    passe plus. L'en-tete attendu est :
    Authorization: Token <cle>.
    """

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name="jetons_api",
        verbose_name="Utilisateur",
    )
    nom = models.CharField(
        "Nom du jeton",
        max_length=100,
        blank=True,
        help_text="Nom libre, par exemple application cliente.",
    )
    prefixe = models.CharField(
        "Prefixe (8 premiers caracteres)",
        max_length=8,
    )
    cle_hachee = models.CharField(
        "Empreinte SHA-256 de la cle",
        max_length=64,
        unique=True,
    )
    revoque = models.BooleanField("Revoque", default=False)
    derniere_utilisation = models.DateTimeField(
        "Derniere utilisation",
        null=True,
        blank=True,
    )

    DONNEES_PERSONNELLES = ["utilisateur"]

    class Meta:
        verbose_name = "Jeton API"
        verbose_name_plural = "Jetons API"
        ordering = ["-cree_le"]

    def __str__(self):
        return (
            f"Jeton {self.prefixe}... de {self.utilisateur.email}"
            f" ({'revoque' if self.revoque else 'actif'})"
        )

    @classmethod
    def emettre(cls, utilisateur, nom=""):
        """Cree un jeton et renvoie (jeton, cle_brute). La cle
        brute n'existe plus apres cet appel : elle n'est pas
        stockee, seule son empreinte l'est."""
        import hashlib
        import secrets

        cle_brute = secrets.token_urlsafe(32)
        cle_hachee = hashlib.sha256(
            cle_brute.encode("utf-8")
        ).hexdigest()
        jeton = cls.objects.create(
            utilisateur=utilisateur,
            nom=nom,
            prefixe=cle_brute[:8],
            cle_hachee=cle_hachee,
        )
        return jeton, cle_brute

    @classmethod
    def par_cle(cls, cle_brute):
        """Jeton actif correspondant a la cle brute, ou None.
        La comparaison porte sur l'empreinte SHA-256."""
        import hashlib

        if not cle_brute:
            return None
        cle_hachee = hashlib.sha256(
            str(cle_brute).encode("utf-8")
        ).hexdigest()
        try:
            return cls.objects.select_related("utilisateur").get(
                cle_hachee=cle_hachee, revoque=False
            )
        except cls.DoesNotExist:
            return None

    def marquer_utilise(self):
        """Met a jour la date de derniere utilisation."""
        self.derniere_utilisation = timezone.now()
        self.save(update_fields=["derniere_utilisation", "modifie_le"])

    def revoquer(self):
        """Revoque le jeton : il ne passe plus."""
        self.revoque = True
        self.save(update_fields=["revoque", "modifie_le"])



class EvaluationAvocat(ModeleBase):
    """Evaluation d'un avocat par un citoyen apres rendez-vous confirme."""

    citoyen = models.ForeignKey(
        Citoyen, on_delete=models.CASCADE, related_name="evaluations_avocats"
    )
    avocat = models.ForeignKey(
        Avocat, on_delete=models.CASCADE, related_name="evaluations_recues"
    )
    note = models.PositiveSmallIntegerField("Note sur 5")
    commentaire = models.TextField("Commentaire", blank=True)
    rendez_vous_confirme = models.BooleanField(
        "Rendez-vous confirme", default=False
    )

    DONNEES_PERSONNELLES = ["citoyen", "commentaire"]

    class Meta:
        verbose_name = "Evaluation avocat"
        verbose_name_plural = "Evaluations avocats"
        unique_together = ("citoyen", "avocat")
