"""Pages HTML des comptes : inscription, connexion, profil."""
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from communs.constantes import ROLE_AVOCAT, SPECIALITES, SPECIALITES_DOMAINES
from comptes import views as vues_api


def _appeler_api(request, fonction, donnees):
    ancien_body = getattr(request, "_body", None)
    ancien_content_type = request.content_type
    request._body = json.dumps(donnees).encode("utf-8")
    request.content_type = "application/json"
    try:
        reponse = fonction(request)
    finally:
        request._body = ancien_body
        request.content_type = ancien_content_type
    try:
        contenu = json.loads(reponse.content.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        contenu = {}
    return reponse, contenu


def _erreurs_texte(contenu):
    erreurs = contenu.get("erreurs") or {}
    lignes = []
    for champ, message in erreurs.items():
        if isinstance(message, list):
            message = " ".join(str(item) for item in message)
        lignes.append(f"{champ} : {message}")
    if contenu.get("detail"):
        lignes.append(str(contenu["detail"]))
    return lignes


def _specialites_groupes():
    from corpus.models import Domaine

    noms = {d.slug: d.nom for d in Domaine.objects.all()}
    return [
        {
            "code": code,
            "nom": nom,
            "domaines": [noms.get(slug, slug) for slug in SPECIALITES_DOMAINES.get(code, [])],
        }
        for code, nom in SPECIALITES
    ]


def page_inscription(request):
    erreurs = []
    valeurs = {}
    if request.method == "POST":
        valeurs = request.POST
        donnees = {
            "email": request.POST.get("email") or "",
            "mot_de_passe": request.POST.get("mot_de_passe") or "",
            "role": request.POST.get("role") or "citoyen",
            "nom_complet": request.POST.get("nom_complet") or "",
            "telephone": request.POST.get("telephone") or "",
            "ville": request.POST.get("ville") or "",
            "pays_residence": request.POST.get("pays_residence") or "Maroc",
            "est_mre": request.POST.get("est_mre") == "1",
            "barreau": request.POST.get("barreau") or "",
            "annees_barreau": request.POST.get("annees_barreau") or "",
            "taille_cabinet": request.POST.get("taille_cabinet") or "",
            "palier": (request.POST.get("palier_periode") or "").split("-")[0]
            if (request.POST.get("palier_periode") or "").split("-")[0] in ("1", "2", "3")
            else request.POST.get("palier") or "1",
            "specialites": request.POST.getlist("specialites"),
            "langue_preferee": request.POST.get("langue_preferee") or "fr",
        }
        reponse, contenu = _appeler_api(request, vues_api.inscription, donnees)
        if reponse.status_code == 201:
            from comptes.models import Utilisateur

            utilisateur = Utilisateur.objects.filter(
                email=donnees["email"]
            ).first()
            if utilisateur is not None:
                login(
                    request,
                    utilisateur,
                    backend=settings.AUTHENTICATION_BACKENDS[0],
                )
                periode_choisie = (
                    request.POST.get("palier_periode") or ""
                ).split("-")[-1]
                if donnees["role"] == "avocat" and periode_choisie in ("mensuel", "trimestriel", "annuel"):
                    request.session["mizane_periode_choisie"] = periode_choisie
                formule_citoyen = request.POST.get("abonnement_citoyen") or ""
                if donnees["role"] == "citoyen" and formule_citoyen in ("citoyen_mensuel", "citoyen_annuel"):
                    request.session["mizane_formule_citoyen_choisie"] = formule_citoyen
                if donnees["role"] == "citoyen" and formule_citoyen == "gratuit":
                    request.session["mizane_formule_gratuite"] = "citoyen"
                    utilisateur.formule_gratuite = True
                    utilisateur.save(update_fields=["formule_gratuite"])
                elif donnees["role"] == "avocat" and (request.POST.get("palier_periode") or "") == "gratuit":
                    request.session["mizane_formule_gratuite"] = "avocat"
                    utilisateur.formule_gratuite = True
                    utilisateur.save(update_fields=["formule_gratuite"])
                messages.success(
                    request,
                    "Compte créé. Tu es connecté, bienvenue sur Mizane.",
                )
                return redirect("comptes:page_profil")
            messages.success(
                request,
                "Compte créé. Connecte-toi avec ton courriel et ton mot de passe.",
            )
            return redirect("comptes:page_connexion")
        erreurs = _erreurs_texte(contenu)
    valeurs = dict(valeurs)
    if request.method != "POST":
        if request.GET.get("role") in ("avocat", "citoyen"):
            valeurs["role"] = request.GET["role"]
        if request.GET.get("palier") == "gratuit":
            valeurs["palier_periode"] = "gratuit"
        elif request.GET.get("palier") in ("1", "2", "3"):
            valeurs["palier"] = request.GET["palier"]
            periode = request.GET.get("periode")
            if periode not in ("mensuel", "trimestriel", "annuel"):
                periode = "mensuel"
            valeurs["palier_periode"] = f"{request.GET['palier']}-{periode}"
        if request.GET.get("mre") == "1":
            valeurs["est_mre"] = "1"
        if request.GET.get("formule") in ("gratuit", "citoyen_mensuel", "citoyen_annuel"):
            valeurs["abonnement_citoyen"] = request.GET["formule"]
        elif getattr(settings, "MIZANE_ACCES_OUVERT", False):
            valeurs["abonnement_citoyen"] = "gratuit"
        if "palier_periode" not in valeurs and getattr(
            settings, "MIZANE_ACCES_OUVERT", False
        ):
            valeurs["palier_periode"] = "gratuit"
    return render(
        request,
        "comptes/inscription.html",
        {"erreurs": erreurs, "valeurs": valeurs, "specialites": SPECIALITES, "specialites_groupes": _specialites_groupes()},
    )


def page_connexion(request):
    erreurs = []
    if request.method == "POST":
        donnees = {
            "identifiant": request.POST.get("identifiant") or "",
            "mot_de_passe": request.POST.get("mot_de_passe") or "",
        }
        reponse, contenu = _appeler_api(request, vues_api.connexion, donnees)
        if reponse.status_code == 200:
            suivant = request.POST.get("next") or request.GET.get("next") or ""
            if suivant.startswith("/"):
                return redirect(suivant)
            return redirect("comptes:page_profil")
        if reponse.status_code == 202:
            if contenu.get("configuration_requise"):
                return redirect("comptes:double_authentification_configurer")
            suivant = request.POST.get("next") or request.GET.get("next") or ""
            url = reverse("comptes:double_authentification_code")
            if suivant.startswith("/"):
                url = f"{url}?next={suivant}"
            return redirect(url)
        else:
            erreurs = _erreurs_texte(contenu)
    return render(
        request,
        "comptes/connexion.html",
        {"erreurs": erreurs, "next": request.GET.get("next") or ""},
    )


def page_verifier_double_auth(request):
    """Page HTML de saisie du code de double authentification.

    Apres le mot de passe, la connexion s'arrete en 202 en attendant
    le code TOTP ou un code de recuperation. Cette page donne le
    champ qui manquait : sans elle, un compte avec 2FA ne pouvait
    pas se connecter depuis le navigateur.
    """
    erreur = ""
    if request.method == "POST":
        reponse, _contenu = _appeler_api(
            request,
            vues_api.verifier_double_auth,
            {"code": request.POST.get("code") or ""},
        )
        if reponse.status_code == 200:
            suivant = request.POST.get("next") or request.GET.get("next") or ""
            if suivant.startswith("/"):
                return redirect(suivant)
            return redirect("comptes:page_profil")
        erreur = "Code incorrect. Essaie ton code de l'application ou un code de récupération."
    return render(
        request,
        "comptes/double_authentification_code.html",
        {"erreur": erreur, "next": request.GET.get("next") or ""},
    )


def _espace_avocat(utilisateur):
    avocat = getattr(utilisateur, "profil_avocat", None)
    if avocat is None:
        return None
    palier = avocat.palier or 1
    credits_bourse = {1: 10, 2: 30, 3: 100}.get(palier, 10)
    fonctionnalites = [
        {
            "titre": "Tableau de bord avocat",
            "description": "Délais, alertes et dossiers selon ton palier.",
            "url": reverse("dossiers:page_cockpit_avocat_f3"),
            "palier_min": 1,
        },
        {
            "titre": "Fiche vérifiée et annuaire",
            "description": "Présence vérifiée dans la recherche d'avocats.",
            "url": reverse("comptes:page_profil"),
            "palier_min": 1,
        },
        {
            "titre": "Bibliothèque des textes",
            "description": "Textes vérifiés au Bulletin officiel.",
            "url": reverse("corpus:page_bibliotheque"),
            "palier_min": 1,
        },
        {
            "titre": "Calculateur de délais",
            "description": "Délais calculés avec date et règle vérifiées.",
            "url": reverse("calculateurs:delais"),
            "palier_min": 1,
        },
        {
            "titre": "Bourse aux jurisprudences",
            "description": f"{credits_bourse} crédits inclus par mois. Répondre reste gratuit.",
            "url": reverse("communaute:page_bourse"),
            "palier_min": 1,
        },
        {
            "titre": "Modèles d'actes Mizane",
            "description": "Modèles actifs, y compris les modèles bilingues.",
            "url": reverse("corpus:page_modeles"),
            "palier_min": 1,
        },
        {
            "titre": "Réception des dossiers F8",
            "description": "Dossiers citoyens prêts, avec consentement explicite.",
            "url": reverse("dossiers:page_cockpit_avocat_f3"),
            "palier_min": 2,
        },
        {
            "titre": "Réception des dossiers MRE",
            "description": "Dossiers MRE préparés et checklist consulat.",
            "url": reverse("dossiers:page_reception_mre"),
            "palier_min": 2,
        },
        {
            "titre": "Rédacteur d'actes",
            "description": "Actes préparés, texte modifiable avant de terminer.",
            "url": reverse("corpus:page_redacteur"),
            "palier_min": 2,
        },
        {
            "titre": "Mes modèles personnels",
            "description": "Tes modèles réutilisables, isolés dans ton compte.",
            "url": reverse("corpus:page_mes_modeles"),
            "palier_min": 2,
        },
        {
            "titre": "Contrôleur de clauses",
            "description": "Contrôle de document avec confirmation du texte lu.",
            "url": reverse("dossiers:page_controleur_avocat"),
            "palier_min": 2,
        },
        {
            "titre": "Calculateur d'indemnité",
            "description": "Estimation d'indemnité avec les règles vérifiées.",
            "url": reverse("calculateurs:indemnite"),
            "palier_min": 2,
        },
        {
            "titre": "Analytics marché anonymisées",
            "description": "Groupes anonymisés par ville et spécialité.",
            "url": reverse("dossiers:page_cockpit_avocat_f3"),
            "palier_min": 3,
        },
        {
            "titre": "Exporter mes dossiers en CSV",
            "description": "Export de tes dossiers pour ton suivi.",
            "url": reverse("dossiers:export_dossiers_palier3"),
            "palier_min": 3,
        },
        {
            "titre": "Exporter mon calendrier en ICS",
            "description": "Export calendrier de tes échéances.",
            "url": reverse("dossiers:export_calendrier_palier3"),
            "palier_min": 3,
        },
    ]
    for fonctionnalite in fonctionnalites:
        from django.conf import settings

        acces_ouvert = getattr(settings, "MIZANE_ACCES_OUVERT", False)
        fonctionnalite["accessible"] = (
            acces_ouvert or palier >= fonctionnalite["palier_min"]
        )
        # En acces ouvert, une fonctionnalite de palier superieur
        # est vraiment accessible : l'etiquette doit le dire.
        fonctionnalite["ouvert_test"] = (
            acces_ouvert and palier < fonctionnalite["palier_min"]
        )
    from dossiers.models import DossierF8

    return {
        "palier": palier,
        "credits_bourse": credits_bourse,
        "justificatif_verifie": avocat.justificatif_barreau_verifie,
        "est_pilote": avocat.est_pilote,
        "dossiers_total": DossierF8.objects.filter(avocat=avocat).count(),
        "fonctionnalites": fonctionnalites,
    }


def _espace_citoyen(profil):
    citoyen = profil.get("profil") or {}
    est_mre = bool(citoyen.get("est_mre"))
    categories = []
    if est_mre:
        categories.append(
            {
                "titre": "Depuis l'étranger",
                "fonctionnalites": [
                    {
                        "titre": "Parcours MRE",
                        "description": "Préparer ton dossier depuis ton pays de résidence.",
                        "url": reverse("mre:accueil"),
                    },
                    {
                        "titre": "Checklist MRE",
                        "description": "Consulat, procuration et papiers à vérifier.",
                        "url": reverse("parcours:page_checklist_mre"),
                    },
                ],
            }
        )
    categories.extend(
        [
            {
                "titre": "Comprendre",
                "fonctionnalites": [
                    {
                        "titre": "Rechercher une réponse",
                        "description": "Questions juridiques par domaine, avec sources.",
                        "url": reverse("parcours:accueil"),
                    },
                    {
                        "titre": "Bibliothèque des textes",
                        "description": "Textes vérifiés au Bulletin officiel.",
                        "url": reverse("corpus:page_bibliotheque"),
                    },
                    {
                        "titre": "Calculateur de délais",
                        "description": "Délais calculés avec date et règle vérifiées.",
                        "url": reverse("calculateurs:delais"),
                    },
                    {
                        "titre": "Calculateur d'indemnité",
                        "description": "Estimation d'indemnité avec les règles vérifiées.",
                        "url": reverse("calculateurs:indemnite"),
                    },
                ],
            },
            {
                "titre": "Préparer",
                "fonctionnalites": [
                    {
                        "titre": "Dépôt de document",
                        "description": "Dépose un fichier, une photo ou un scan.",
                        "url": reverse("dossiers:page_depot_f0"),
                    },
                    {
                        "titre": "Note vocale en darija",
                        "description": "Dicte ta situation, confirme le texte, puis prépare.",
                        "url": reverse("dossiers:page_intake_vocal"),
                    },
                    {
                        "titre": "Contrôleur de document",
                        "description": "Vérifie un document avant de signer.",
                        "url": reverse("dossiers:page_controleur_citoyen"),
                    },
                    {
                        "titre": "Passeport familial",
                        "description": "Dossier familial préparé et suivi.",
                        "url": reverse("dossiers:page_passeport"),
                    },
                    {
                        "titre": "Passeport de preuves",
                        "description": "Preuves classées et exportables.",
                        "url": reverse("dossiers:page_passeport_preuves"),
                    },
                    {
                        "titre": "Pack héritier",
                        "description": "Transmission préparée pour les héritiers.",
                        "url": reverse("dossiers:page_pack_heritier"),
                    },
                ],
            },
            {
                "titre": "Suivre",
                "fonctionnalites": [
                    {
                        "titre": "Radar des délais",
                        "description": "Échéances importantes à surveiller.",
                        "url": reverse("parcours:page_radar_delais"),
                    },
                    {
                        "titre": "Mon historique",
                        "description": "Tes parcours et réponses déjà consultés.",
                        "url": reverse("parcours:mon_historique"),
                    },
                    {
                        "titre": "Mes favoris",
                        "description": "Réponses gardées pour y revenir.",
                        "url": reverse("parcours:mes_favoris"),
                    },
                ],
            },
            {
                "titre": "Avocat et abonnement",
                "fonctionnalites": [
                    {
                        "titre": "Rechercher un avocat",
                        "description": "Avocats vérifiés, sans classement payant.",
                        "url": reverse("avocats:page_avocats"),
                    },
                    {
                        "titre": "Mes abonnements",
                        "description": "Ton abonnement citoyen et ses accès.",
                        "url": reverse("parcours:abonnement"),
                    },
                ],
            },
        ]
    )
    return {"est_mre": est_mre, "categories": categories}


def _libelle_formule_active(utilisateur, profil, formule_gratuite):
    """Libelle clair de la formule active du compte, affiche sur
    Mon compte : Gratuite, Palier N avec son prix mensuel pour un
    avocat, ou le type de son abonnement payant pour un citoyen."""
    if formule_gratuite:
        return "Gratuite"
    if profil.get("role") == "avocat":
        palier = (profil.get("profil") or {}).get("palier") or 1
        prix = settings.MIZANE_TARIFS.get(
            f"pro_palier_{palier}_mensuel_ttc_dh"
        )
        if prix:
            return f"Palier {palier} - {prix:,} DH/mois".replace(",", " ")
        return f"Palier {palier}"
    from paiements.models import Abonnement

    abonnement = (
        Abonnement.objects.filter(utilisateur=utilisateur)
        .order_by("-date_debut", "-pk")
        .first()
    )
    if abonnement is not None:
        return (
            f"{abonnement.get_type_abonnement_display()} - "
            f"{abonnement.montant:.0f} DH"
        )
    return None


def _en_tete_cabinet(profil):
    """En-tete du cabinet tel qu'il apparaitra en haut des actes.

    Donnees reprises du profil deja serialise (aucune requete
    supplementaire) : nom, ville et barreau depuis le profil
    avocat, telephone et courriel depuis le compte. Une valeur
    manquante s'affiche "Non renseigné" et le drapeau incomplet
    sert a afficher la note d'invitation a completer le profil.
    Renvoie None pour un compte qui n'est pas avocat.
    """
    if profil.get("role") != "avocat":
        return None
    donnees = profil.get("profil") or {}

    def valeur(texte):
        texte = (texte or "").strip()
        return texte if texte else "Non renseigné"

    brutes = [
        donnees.get("nom_complet"),
        donnees.get("ville"),
        profil.get("telephone"),
        profil.get("email"),
        donnees.get("barreau"),
    ]
    return {
        "nom_complet": valeur(donnees.get("nom_complet")),
        "ville": valeur(donnees.get("ville")),
        "telephone": valeur(profil.get("telephone")),
        "courriel": valeur(profil.get("email")),
        "barreau": valeur(donnees.get("barreau")),
        "incomplet": any(not (texte or "").strip() for texte in brutes),
    }


def page_profil(request):
    if not request.user.is_authenticated:
        return redirect(f"{reverse('comptes:page_connexion')}?next={reverse('comptes:page_profil')}")
    profil = vues_api.serialiser_utilisateur(request.user)
    espace_avocat = None
    espace_citoyen = None
    if profil.get("role") == "avocat":
        espace_avocat = _espace_avocat(request.user)
    elif profil.get("role") == "citoyen":
        espace_citoyen = _espace_citoyen(profil)
    en_tete_cabinet = (
        _en_tete_cabinet(profil) if espace_avocat is not None else None
    )
    formule_gratuite = bool(
        getattr(request.user, "formule_gratuite", False)
        or request.session.get("mizane_formule_gratuite")
    )
    dossiers_prets = []
    avocats_transmission = []
    if profil.get("role") == "citoyen":
        from comptes.services_annuaire import avocats_listables
        from dossiers.models_passeport_preuves import PasseportPreuves

        citoyen = getattr(request.user, "profil_citoyen", None)
        if citoyen is not None:
            dossiers_prets = list(
                PasseportPreuves.objects.filter(
                    citoyen=citoyen, dossier_f8__isnull=False
                )
                .exclude(statut=PasseportPreuves.STATUT_TRANSMIS)
                .order_by("cree_le", "pk")
            )
            if dossiers_prets:
                avocats_transmission = list(
                    avocats_listables().prefetch_related("specialites")
                )
    return render(
        request,
        "comptes/profil.html",
        {
            "profil": profil,
            "espace_avocat": espace_avocat,
            "espace_citoyen": espace_citoyen,
            "en_tete_cabinet": en_tete_cabinet,
            "categories_fonctionnalites": (
                espace_citoyen["categories"] if espace_citoyen else None
            ),
            "dossiers_prets": dossiers_prets,
            "avocats_transmission": avocats_transmission,
            "formule_gratuite": formule_gratuite,
            "formule_active": _libelle_formule_active(
                request.user, profil, formule_gratuite
            ),
        },
    )


def page_deconnexion(request):
    if request.method == "POST":
        logout(request)
        return redirect("parcours:accueil")
    return render(request, "comptes/deconnexion.html")


@login_required
def page_notifications(request):
    """Page Notifications : les notifications de l'utilisateur
    connecte, plus recentes d'abord. Aucune fausse notification
    n'est creee ici : seules celles deja en base s'affichent.
    """
    from journal.models import Notification

    notifications = Notification.objects.filter(
        utilisateur=request.user
    ).order_by("-cree_le", "-id")
    return render(
        request,
        "comptes/notifications.html",
        {
            "notifications": notifications,
            "est_avocat": request.user.role == ROLE_AVOCAT,
        },
    )
