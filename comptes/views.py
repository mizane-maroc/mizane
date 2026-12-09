"""Vues des comptes (inscription, connexion, deconnexion, profils,
reinitialisation du mot de passe).

Endpoints JSON, sauf la reinitialisation du mot de passe, qui utilise
les vues integrees de Django (voir urls.py) avec des gabarits
minimaux dans comptes/templates/comptes/.

Regles appliquees (architecture, section 5) :
- connexion par courriel ou par telephone, via le backend existant ;
- mot de passe valide par les validateurs Django, jamais stocke
  en clair, jamais renvoye dans une reponse ;
- un utilisateur a un seul role a la fois ; l'inscription ne cree
  jamais un compte admin (role refuse a l'inscription) ;
- l'avocat s'inscrit au palier 1 par defaut ; seuls les paliers 2
  et 3 recoivent des dossiers F8 (voir permissions.py).
"""
import json
import math

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from communs.constantes import (
    LANGUE_FR,
    LANGUES,
    PALIER_1,
    PALIERS,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
    SPECIALITES,
)
from .models import Avocat, Citoyen, SessionUtilisateur, Specialite, nettoyer_texte_simple
from .permissions import connexion_requise
from .totp import (
    formater_secret,
    generer_secret,
    qr_code_base64,
    url_otpauth,
    verifier_code,
)

Utilisateur = get_user_model()

LANGUES_VALIDES = {code for code, _nom in LANGUES}
PALIERS_VALIDES = {numero for numero, _nom in PALIERS}
SPECIALITES_VALIDES = {nom for nom, _nom in SPECIALITES}
ROLES_INSCRIPTION = (ROLE_CITOYEN, ROLE_AVOCAT)

# Duree de session par role, en secondes (decision Lot 1 n. 8
# tranchee le 18 novembre 2026) : citoyen 2 semaines, avocat
# 1 semaine, admin 8 heures. Appliquee a la connexion avec
# request.session.set_expiry. Le defaut Django (2 semaines,
# settings SESSION_COOKIE_AGE) reste pour les autres cas.
DUREE_SESSION_PAR_ROLE = {
    "citoyen": 14 * 24 * 3600,
    "avocat": 7 * 24 * 3600,
    "admin": 8 * 3600,
}

# Verrouillage apres echecs de connexion (decision Lot 1 n. 8) :
# 5 echecs consecutifs bloquent le compte 30 minutes. Le
# compteur est persistant en base (Utilisateur.echecs_connexion
# et bloque_jusqu_a), pas seulement en memoire.
SEUIL_BLOCAGE_ECHECS = 5
DUREE_BLOCAGE_MINUTES = 30

# Cles de session de l'etape 2FA : l'utilisateur a passe le mot
# de passe mais n'est pas encore connecte tant que le code TOTP
# n'est pas verifie (ou tant que la 2FA obligatoire n'est pas
# configuree).
CLE_SESSION_2FA_UTILISATEUR = "2fa_en_attente_utilisateur_id"
CLE_SESSION_2FA_CONFIGURATION = "2fa_configuration_requise"



def _lire_json(request):
    """Lit le corps JSON de la requete, ou renvoie None si invalide."""
    if not request.body:
        return {}
    try:
        donnees = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(donnees, dict):
        return None
    return donnees


def _entier_ou_none(valeur):
    """Convertit une valeur en entier, ou renvoie None si vide."""
    if valeur is None or valeur == "":
        return None
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return False


def serialiser_utilisateur(utilisateur):
    """Renvoie le dictionnaire public d'un utilisateur, avec son
    profil, sans jamais inclure le mot de passe."""
    donnees = {
        "id": utilisateur.id,
        "email": utilisateur.email,
        "telephone": utilisateur.telephone,
        "role": utilisateur.role,
        "langue_preferee": utilisateur.langue_preferee,
        "double_authentification_activee": (
            utilisateur.double_auth_configuree
        ),
        "double_authentification_obligatoire": (
            utilisateur.double_auth_obligatoire
        ),
    }
    profil = None
    if utilisateur.role == ROLE_CITOYEN:
        citoyen = getattr(utilisateur, "profil_citoyen", None)
        if citoyen is not None:
            profil = {
                "nom_complet": nettoyer_texte_simple(citoyen.nom_complet),
                "ville": nettoyer_texte_simple(citoyen.ville),
                "pays_residence": citoyen.pays_residence,
                "est_mre": citoyen.est_mre,
            }
    elif utilisateur.role == ROLE_AVOCAT:
        avocat = getattr(utilisateur, "profil_avocat", None)
        if avocat is not None:
            profil = {
                "nom_complet": nettoyer_texte_simple(avocat.nom_complet),
                "ville": nettoyer_texte_simple(avocat.ville),
                "barreau": nettoyer_texte_simple(avocat.barreau),
                "annees_barreau": avocat.annees_barreau,
                "taille_cabinet": avocat.taille_cabinet,
                "palier": avocat.palier,
                "est_pilote": avocat.est_pilote,
                "specialites": list(
                    avocat.specialites.values_list("nom", flat=True)
                ),
            }
    donnees["profil"] = profil
    return donnees


@require_POST
def inscription(request):
    """Cree un compte citoyen ou avocat, avec son profil.

    Corps JSON attendu : email, mot_de_passe, role (citoyen ou avocat),
    nom_complet, telephone (facultatif), langue_preferee (facultatif,
    fr par defaut). Pour un citoyen : ville, pays_residence, est_mre
    (facultatifs). Pour un avocat : ville et barreau obligatoires,
    annees_barreau, taille_cabinet, specialites (liste de noms)
    et palier (facultatifs, palier 1 par defaut).
    """
    donnees = _lire_json(request)
    if donnees is None:
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)

    email = (donnees.get("email") or "").strip().lower()
    mot_de_passe = donnees.get("mot_de_passe") or donnees.get("password") or ""
    telephone = nettoyer_texte_simple(donnees.get("telephone")) or None
    role = (donnees.get("role") or ROLE_CITOYEN).strip()
    langue = (donnees.get("langue_preferee") or LANGUE_FR).strip()
    nom_complet = nettoyer_texte_simple(donnees.get("nom_complet"))

    erreurs = {}
    if not email:
        erreurs["email"] = "Le courriel est obligatoire."
    elif Utilisateur.objects.filter(email__iexact=email).exists():
        erreurs["email"] = "Un compte existe deja avec ce courriel."
    if role not in ROLES_INSCRIPTION:
        erreurs["role"] = "Le role doit etre citoyen ou avocat."
    if langue not in LANGUES_VALIDES:
        erreurs["langue_preferee"] = "Langue inconnue."
    if telephone and Utilisateur.objects.filter(
        telephone=telephone
    ).exists():
        erreurs["telephone"] = "Un compte existe deja avec ce telephone."
    if not nom_complet:
        erreurs["nom_complet"] = "Le nom complet est obligatoire."

    ville = nettoyer_texte_simple(donnees.get("ville"))
    barreau = nettoyer_texte_simple(donnees.get("barreau"))
    specialites_demandees = donnees.get("specialites") or []
    palier = PALIER_1
    annees_barreau = None
    taille_cabinet = None
    if role == ROLE_AVOCAT:
        if not ville:
            erreurs["ville"] = "La ville est obligatoire pour un avocat."
        if not barreau:
            erreurs["barreau"] = "Le barreau est obligatoire pour un avocat."
        if not isinstance(specialites_demandees, list):
            erreurs["specialites"] = "Les specialites doivent etre une liste."
        else:
            inconnues = [
                nom
                for nom in specialites_demandees
                if nom not in SPECIALITES_VALIDES
            ]
            if inconnues:
                erreurs["specialites"] = (
                    "Specialites inconnues : " + ", ".join(inconnues) + "."
                )
        if donnees.get("palier") is not None:
            try:
                palier = int(donnees.get("palier"))
            except (TypeError, ValueError):
                erreurs["palier"] = "Le palier doit etre 1, 2 ou 3."
            if palier not in PALIERS_VALIDES:
                erreurs["palier"] = "Le palier doit etre 1, 2 ou 3."
        annees_barreau = _entier_ou_none(donnees.get("annees_barreau"))
        if annees_barreau is False:
            erreurs["annees_barreau"] = "Nombre entier attendu."
            annees_barreau = None
        taille_cabinet = _entier_ou_none(donnees.get("taille_cabinet"))
        if taille_cabinet is False:
            erreurs["taille_cabinet"] = "Nombre entier attendu."
            taille_cabinet = None

    if erreurs:
        return JsonResponse({"erreurs": erreurs}, status=400)

    brouillon = Utilisateur(email=email, role=role, telephone=telephone)
    try:
        validate_password(mot_de_passe, user=brouillon)
    except ValidationError as exc:
        return JsonResponse(
            {"erreurs": {"mot_de_passe": list(exc.messages)}}, status=400
        )

    with transaction.atomic():
        utilisateur = Utilisateur(
            email=email,
            role=role,
            telephone=telephone,
            langue_preferee=langue,
        )
        utilisateur.set_password(mot_de_passe)
        utilisateur.save()
        if role == ROLE_CITOYEN:
            Citoyen.objects.create(
                utilisateur=utilisateur,
                nom_complet=nom_complet,
                telephone=telephone or "",
                ville=ville,
                pays_residence=(
                    (donnees.get("pays_residence") or "").strip() or "Maroc"
                ),
                est_mre=bool(donnees.get("est_mre", False)),
            )
        else:
            avocat = Avocat.objects.create(
                utilisateur=utilisateur,
                nom_complet=nom_complet,
                ville=ville,
                barreau=barreau,
                annees_barreau=annees_barreau,
                taille_cabinet=taille_cabinet,
                palier=palier,
            )
            for nom in specialites_demandees:
                specialite, _creee = Specialite.objects.get_or_create(nom=nom)
                avocat.specialites.add(specialite)

    return JsonResponse(
        {"utilisateur": serialiser_utilisateur(utilisateur)}, status=201
    )


def _utilisateur_par_identifiant(identifiant):
    """Utilisateur cherche par courriel puis par telephone, ou
    None. Sert au verrouillage sans reveler l'existence du
    compte dans les messages d'echec."""
    try:
        return Utilisateur.objects.get(email__iexact=identifiant)
    except Utilisateur.DoesNotExist:
        pass
    try:
        return Utilisateur.objects.get(telephone=identifiant)
    except Utilisateur.DoesNotExist:
        return None


def _enregistrer_echec(utilisateur):
    """Incremente le compteur persistant. A 5 echecs, bloque le
    compte 30 minutes."""
    utilisateur.echecs_connexion += 1
    if utilisateur.echecs_connexion >= SEUIL_BLOCAGE_ECHECS:
        utilisateur.bloque_jusqu_a = timezone.now() + timezone.timedelta(
            minutes=DUREE_BLOCAGE_MINUTES
        )
    utilisateur.save(
        update_fields=["echecs_connexion", "bloque_jusqu_a"]
    )


def _reinitialiser_echecs(utilisateur):
    """Remet a zero le compteur d'echecs apres une connexion
    reussie."""
    if utilisateur.echecs_connexion or utilisateur.bloque_jusqu_a:
        utilisateur.echecs_connexion = 0
        utilisateur.bloque_jusqu_a = None
        utilisateur.save(
            update_fields=["echecs_connexion", "bloque_jusqu_a"]
        )


def _terminer_connexion(request, utilisateur):
    """Connecte vraiment l'utilisateur : session Django, duree
    par role, compteur d'echecs remis a zero. L'utilisateur en
    attente 2FA est relu en base sans backend : on le pose
    explicitement avant login (plusieurs backends configures)."""
    if not hasattr(utilisateur, "backend"):
        utilisateur.backend = "comptes.backends.EmailOrPhoneBackend"
    login(request, utilisateur)
    request.session.set_expiry(
        DUREE_SESSION_PAR_ROLE.get(utilisateur.role, 14 * 24 * 3600)
    )
    _reinitialiser_echecs(utilisateur)
    return JsonResponse(
        {"utilisateur": serialiser_utilisateur(utilisateur)}
    )


def _reponse_blocage(utilisateur):
    """Reponse 429 quand le compte est bloque apres 5 echecs :
    message clair, duree restante, sans preciser autre chose
    sur le compte."""
    minutes = utilisateur.minutes_blocage_restantes()
    return JsonResponse(
        {
            "detail": (
                "Trop de tentatives de connexion. Compte "
                "temporairement bloque. Reessayez dans "
                f"{minutes} minute" + ("s" if minutes > 1 else "")
                + "."
            )
        },
        status=429,
    )


def _demander_2fa(request, utilisateur, configuration_requise):
    """Met l'utilisateur en attente 2FA dans la session (mot de
    passe deja verifie, connexion non terminee) et renvoie 202.
    La session ne contient que l'identifiant, jamais le mot de
    passe ni le secret TOTP."""
    request.session[CLE_SESSION_2FA_UTILISATEUR] = utilisateur.id
    request.session[CLE_SESSION_2FA_CONFIGURATION] = (
        configuration_requise
    )
    if configuration_requise:
        detail = (
            "La double authentification est obligatoire pour ce "
            "compte. Configurez-la avant de vous connecter."
        )
    else:
        detail = (
            "Saisissez le code de votre application "
            "d'authentification pour terminer la connexion."
        )
    return JsonResponse(
        {
            "detail": detail,
            "double_authentification_requise": True,
            "configuration_requise": configuration_requise,
        },
        status=202,
    )


def _utilisateur_en_attente_2fa(request):
    """Utilisateur en attente 2FA (session), ou None."""
    utilisateur_id = request.session.get(CLE_SESSION_2FA_UTILISATEUR)
    if not utilisateur_id:
        return None
    try:
        return Utilisateur.objects.get(pk=utilisateur_id)
    except Utilisateur.DoesNotExist:
        return None


def _nettoyer_attente_2fa(request):
    """Supprime les cles d'attente 2FA de la session."""
    request.session.pop(CLE_SESSION_2FA_UTILISATEUR, None)
    request.session.pop(CLE_SESSION_2FA_CONFIGURATION, None)


def _lire_code(request, donnees):
    """Code TOTP lu dans le JSON ou dans le formulaire HTML."""
    if donnees is not None:
        code = donnees.get("code") or ""
    else:
        code = request.POST.get("code") or ""
    return str(code).strip()


@require_POST
def connexion(request):
    """Connecte un utilisateur par courriel ou par telephone.

    Corps JSON attendu : identifiant (courriel ou telephone) et
    mot_de_passe. Le message d'echec reste volontairement
    generique pour ne pas reveler si l'identifiant existe.
    Apres 5 echecs, le compte est bloque 30 minutes (429).
    Si la double authentification est obligatoire et non
    configuree, la connexion s'arrete en 202 avec un parcours
    d'activation forcee. Si elle est configuree, la connexion
    s'arrete en 202 en attendant le code TOTP.
    """
    donnees = _lire_json(request)
    if donnees is None:
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)

    identifiant = (
        donnees.get("identifiant")
        or donnees.get("email")
        or donnees.get("telephone")
        or ""
    ).strip()
    mot_de_passe = donnees.get("mot_de_passe") or donnees.get("password") or ""
    if not identifiant or not mot_de_passe:
        return JsonResponse(
            {"detail": "Identifiant et mot de passe obligatoires."},
            status=400,
        )

    utilisateur_connu = _utilisateur_par_identifiant(identifiant)
    if (
        utilisateur_connu is not None
        and utilisateur_connu.connexion_bloquee
    ):
        return _reponse_blocage(utilisateur_connu)

    utilisateur = authenticate(
        request, username=identifiant, password=mot_de_passe
    )
    if utilisateur is None:
        if utilisateur_connu is not None:
            _enregistrer_echec(utilisateur_connu)
            utilisateur_connu.refresh_from_db()
            if utilisateur_connu.connexion_bloquee:
                return _reponse_blocage(utilisateur_connu)
        return JsonResponse(
            {"detail": "Identifiant ou mot de passe incorrect."}, status=401
        )
    if utilisateur.double_auth_obligatoire and (
        not utilisateur.double_auth_configuree
    ):
        return _demander_2fa(request, utilisateur, True)
    if utilisateur.double_auth_configuree:
        return _demander_2fa(request, utilisateur, False)
    return _terminer_connexion(request, utilisateur)


def configurer_double_auth(request):
    """Page et activation de la double authentification (TOTP).

    GET : page HTML avec l'URL otpauth et le code manuel a
    saisir dans l'application d'authentification. POST JSON ou
    formulaire {code} : verifie le code, active la 2FA, puis
    termine la connexion si l'utilisateur etait en attente
    apres son mot de passe. Un utilisateur deja connecte peut
    aussi activer la 2FA optionnelle ici.
    """
    utilisateur = None
    en_attente = False
    if request.user.is_authenticated:
        utilisateur = request.user
    else:
        utilisateur = _utilisateur_en_attente_2fa(request)
        en_attente = utilisateur is not None
    if utilisateur is None:
        return JsonResponse(
            {"detail": "Connexion requise."}, status=401
        )
    if utilisateur.double_auth_configuree:
        return JsonResponse(
            {"detail": "La double authentification est deja activee."},
            status=400,
        )
    secret = utilisateur.secret_totp()
    if not secret:
        secret = generer_secret()
        utilisateur.definir_secret_totp(secret)
        utilisateur.save(update_fields=["secret_totp_chiffre"])
    if request.method == "POST":
        donnees = _lire_json(request)
        code = _lire_code(request, donnees)
        if not verifier_code(secret, code):
            return JsonResponse(
                {"detail": "Code incorrect."}, status=400
            )
        utilisateur.double_auth_activee = True
        utilisateur.save(update_fields=["double_auth_activee"])
        if en_attente:
            _nettoyer_attente_2fa(request)
            return _terminer_connexion(request, utilisateur)
        return JsonResponse(
            {
                "detail": "Double authentification activee.",
                "utilisateur": serialiser_utilisateur(utilisateur),
            }
        )
    if request.method != "GET":
        return JsonResponse(
            {"detail": "Methode non autorisee."}, status=405
        )
    return render(
        request,
        "comptes/double_authentification_configurer.html",
        {
            "qr_code_base64": qr_code_base64(
                url_otpauth(secret, utilisateur.email)
            ),
            "code_manuel": formater_secret(secret),
            "obligatoire": utilisateur.double_auth_obligatoire,
            "en_attente": en_attente,
        },
    )


@require_POST
def verifier_double_auth(request):
    """POST JSON ou formulaire {code} : verifie le code TOTP
    d'un utilisateur en attente apres son mot de passe, puis
    termine la connexion. Sans attente en cours : 401."""
    utilisateur = _utilisateur_en_attente_2fa(request)
    if utilisateur is None:
        return JsonResponse(
            {"detail": "Connexion requise."}, status=401
        )
    if not utilisateur.double_auth_configuree:
        return JsonResponse(
            {
                "detail": (
                    "La double authentification n'est pas "
                    "configuree pour ce compte."
                )
            },
            status=400,
        )
    donnees = _lire_json(request)
    code = _lire_code(request, donnees)
    secret = utilisateur.secret_totp()
    if not verifier_code(secret, code):
        # Code de recuperation a usage unique, quand le code TOTP
        # est perdu (application perdue, telephone change). Le code
        # est consomme : il ne peut servir qu'une seule fois.
        from .models import CodeRecuperation

        if CodeRecuperation.verifier(code, utilisateur):
            _nettoyer_attente_2fa(request)
            return _terminer_connexion(request, utilisateur)
        return JsonResponse(
            {"detail": "Code incorrect."}, status=400
        )
    _nettoyer_attente_2fa(request)
    return _terminer_connexion(request, utilisateur)



@require_POST
def deconnexion(request):
    """Deconnecte la session courante seulement."""
    logout(request)
    return JsonResponse({"detail": "Deconnexion effectuee."})


@require_POST
@connexion_requise
def deconnexion_totale(request):
    """Revoque toutes les sessions de l'utilisateur, sur tous les
    appareils, puis deconnecte la session courante."""
    SessionUtilisateur.revoquer_toutes(request.user)
    logout(request)
    return JsonResponse(
        {"detail": "Toutes les sessions ont ete revoquees."}
    )


@connexion_requise
def profil(request):
    """Renvoie le compte connecte : role, langue preferee et profil."""
    if request.method != "GET":
        return JsonResponse(
            {"detail": "Methode non autorisee."}, status=405
        )
    return JsonResponse({"utilisateur": serialiser_utilisateur(request.user)})


@require_GET
def liste_avocats(request):
    """Liste publique des avocats, neutre (critere 4.7.8).

    Regles :
    - seuls les avocats dont le justificatif d'inscription au
      barreau est verifie sont listes ; en acces ouvert (mode
      test), les avocats a fiche complete mais non encore
      verifies sont aussi listes, marques comme tels ;
    - tri alphabetique fixe sur le nom complet, puis sur la cle
      primaire : aucun ordre lie au palier, au paiement ou a un
      autre critere ;
    - filtre optionnel ?specialite=<nom exact de Specialite> ;
    - la reponse ne contient que des faits (nom, ville, barreau,
      habitue dossiers MRE declare, specialites, verification),
      sans classement ni mise en avant.
    """
    from django.conf import settings

    from comptes.services_annuaire import avocats_listables, barreau_affiche

    acces_ouvert = getattr(settings, "MIZANE_ACCES_OUVERT", False)
    avocats = avocats_listables()
    specialite = request.GET.get("specialite")
    if specialite:
        avocats = avocats.filter(specialites__nom=specialite)
    if request.GET.get("mre") == "1":
        avocats = avocats.filter(habitue_dossiers_mre=True)
    lignes = [
        {
            "nom_complet": nettoyer_texte_simple(avocat.nom_complet),
            "ville": nettoyer_texte_simple(avocat.ville),
            "barreau": barreau_affiche(avocat.barreau),
            "habitue_dossiers_mre": avocat.habitue_dossiers_mre,
            "verifie": avocat.justificatif_barreau_verifie,
            "mode_test": bool(
                acces_ouvert
                and not avocat.justificatif_barreau_verifie
            ),
            "specialites": sorted(
                specialite.nom
                for specialite in avocat.specialites.all()
            ),
        }
        for avocat in avocats.prefetch_related("specialites")
    ]
    return JsonResponse(
        {"avocats": lignes}, json_dumps_params={"ensure_ascii": False}
    )


@require_GET
def page_avocats(request):
    """Page publique Trouver un avocat, mêmes règles que l'API."""
    from django.conf import settings

    from comptes.services_annuaire import avocats_listables

    avocats = avocats_listables().prefetch_related("specialites")
    specialite = request.GET.get("specialite")
    if specialite:
        avocats = avocats.filter(specialites__nom=specialite)
    filtre_mre = request.GET.get("mre") == "1"
    if filtre_mre:
        avocats = avocats.filter(habitue_dossiers_mre=True)
    return render(
        request,
        "comptes/avocats.html",
        {
            "avocats": avocats,
            "specialite": specialite or "",
            "filtre_mre": filtre_mre,
            "filtre_actif": bool(specialite or filtre_mre),
            "acces_ouvert": getattr(
                settings, "MIZANE_ACCES_OUVERT", False
            ),
            "est_citoyen": request.user.is_authenticated
            and hasattr(request.user, "profil_citoyen"),
            "specialites": [
                {"slug": code, "nom": nom}
                for code, nom in SPECIALITES
            ],
        },
    )


@require_GET
def detail_avocat(request, avocat_id):
    """Fiche publique d'un avocat de l'annuaire.

    Mêmes règles que la liste : seuls les avocats listables
    ont une fiche (404 sinon). La fiche n'expose que des faits
    publics (nom, ville, barreau, spécialités, vérification) :
    jamais le courriel ni le téléphone.
    """
    from django.conf import settings
    from django.shortcuts import get_object_or_404

    from comptes.services_annuaire import avocats_listables, barreau_affiche

    avocat = get_object_or_404(
        avocats_listables().prefetch_related("specialites"),
        pk=avocat_id,
    )
    return render(
        request,
        "comptes/avocat_detail.html",
        {
            "avocat": avocat,
            "barreau": barreau_affiche(avocat.barreau),
            "acces_ouvert": getattr(
                settings, "MIZANE_ACCES_OUVERT", False
            ),
            "est_citoyen": request.user.is_authenticated
            and hasattr(request.user, "profil_citoyen"),
        },
    )
