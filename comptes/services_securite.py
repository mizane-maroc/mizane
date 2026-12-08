"""Securite du compte : alertes de connexion et export des donnees
(loi 09-08). Page Securite, lots 5 et 6.

Alertes de connexion : chaque connexion reussie depuis un appareil
ou une adresse IP nouvelle pour le compte est enregistree
(AlerteConnexion) et affichee dans la page Securite. Un courriel
d'alerte est envoye seulement si la configuration SMTP le permet
(EMAIL_HOST renseigne) ; sinon, l'alerte reste visible dans la
page et courriel_envoye reste faux.

Export des donnees : dictionnaire JSON des donnees du compte
(identite, role, formule, dossiers), sans mot de passe ni secret
de double authentification.
"""
from django.conf import settings
from django.core.mail import send_mail

from .models import (
    AlerteConnexion,
    CodeRecuperation,
    nettoyer_texte_simple,
)


def _adresse_ip(request):
    """Adresse IP de la requete, en tenant compte du proxy."""
    transfere = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if transfere:
        return transfere.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def _appareil(request):
    """Chaine User-Agent, tronquee a 200 caracteres."""
    return (request.META.get("HTTP_USER_AGENT", "") or "")[:200]


def nom_appareil_lisible(user_agent, langue="fr"):
    """Nom d'appareil lisible a partir d'une chaine User-Agent.

    Lot 1 (2026-12-07) : la chaine brute (Mozilla/5.0, versions,
    details du systeme) ne doit jamais s'afficher dans
    l'interface. On n'en garde que le navigateur et le systeme,
    par exemple "Chrome sur Windows" ou "Safari sur iPhone".
    La chaine brute reste en base pour la detection d'un nouvel
    appareil, elle n'est que masquee a l'affichage.
    Lot 2 : le connecteur ("sur") et "Appareil inconnu" suivent
    la langue ; sans langue, le francais est conserve.
    """
    connecteur = {"fr": "sur", "ar": "على", "dar": "على", "en": "on"}.get(
        langue, "sur"
    )
    inconnu = {
        "fr": "Appareil inconnu",
        "ar": "جهاز غير معروف",
        "dar": "جهاز ما معروفش",
        "en": "Unknown device",
    }.get(langue, "Appareil inconnu")
    chaine = (user_agent or "").strip()
    if not chaine:
        return inconnu
    minuscules = chaine.lower()
    if "iphone" in minuscules:
        systeme = "iPhone"
    elif "ipad" in minuscules:
        systeme = "iPad"
    elif "android" in minuscules:
        systeme = "Android"
    elif "windows" in minuscules:
        systeme = "Windows"
    elif "mac os" in minuscules or "macintosh" in minuscules:
        systeme = "Mac"
    elif "linux" in minuscules:
        systeme = "Linux"
    else:
        systeme = ""
    if "edg/" in minuscules or "edge/" in minuscules:
        navigateur = "Edge"
    elif "opr/" in minuscules or "opera" in minuscules:
        navigateur = "Opera"
    elif "chrome" in minuscules:
        navigateur = "Chrome"
    elif "firefox" in minuscules:
        navigateur = "Firefox"
    elif "safari" in minuscules:
        navigateur = "Safari"
    else:
        navigateur = ""
    if navigateur and systeme:
        return f"{navigateur} {connecteur} {systeme}"
    if navigateur:
        return navigateur
    if systeme:
        return systeme
    return inconnu


def _smtp_configure():
    """Vrai quand un envoi SMTP est possible : backend SMTP et
    hote renseigne. En developpement et en test, le backend est
    console ou local : aucun envoi, l'alerte reste dans la page.
    """
    backend = getattr(settings, "EMAIL_BACKEND", "") or ""
    return "smtp" in backend.lower() and bool(
        getattr(settings, "EMAIL_HOST", "")
    )


def enregistrer_alerte_connexion(utilisateur, request):
    """Enregistre une alerte si la connexion vient d'un appareil
    ou d'une adresse IP nouvelle pour ce compte. Renvoie l'alerte
    creee, ou None quand l'appareil et l'adresse sont deja connus.
    """
    adresse_ip = _adresse_ip(request)
    appareil = _appareil(request)
    deja_vu_appareil = False
    deja_vue_ip = False
    if appareil:
        deja_vu_appareil = AlerteConnexion.objects.filter(
            utilisateur=utilisateur, appareil=appareil
        ).exists()
    if adresse_ip:
        deja_vue_ip = AlerteConnexion.objects.filter(
            utilisateur=utilisateur, adresse_ip=adresse_ip
        ).exists()
    nouvel_appareil = bool(appareil) and not deja_vu_appareil
    nouvelle_ip = bool(adresse_ip) and not deja_vue_ip
    premiere_connexion = not AlerteConnexion.objects.filter(
        utilisateur=utilisateur
    ).exists()
    if not premiere_connexion and not nouvel_appareil and not nouvelle_ip:
        return None
    alerte = AlerteConnexion.objects.create(
        utilisateur=utilisateur,
        adresse_ip=adresse_ip,
        appareil=appareil,
        nouvel_appareil=nouvel_appareil or premiere_connexion,
        nouvelle_adresse_ip=nouvelle_ip or premiere_connexion,
    )
    if _smtp_configure():
        try:
            send_mail(
                "Nouvelle connexion a votre compte Mizane",
                (
                    "Bonjour,\n\nUne connexion a votre compte Mizane "
                    "vient d'avoir lieu depuis un appareil ou une "
                    "adresse IP nouvelle.\n\n"
                    f"Appareil : {nom_appareil_lisible(appareil)}\n"
                    f"Adresse IP : {adresse_ip or 'inconnue'}\n\n"
                    "Si ce n'etait pas vous, changez votre mot de "
                    "passe et revoquez vos sessions dans la page "
                    "Securite de votre compte.\n\nL'equipe Mizane"
                ),
                settings.DEFAULT_FROM_EMAIL,
                [utilisateur.email],
                fail_silently=False,
            )
            alerte.courriel_envoye = True
            alerte.save(update_fields=["courriel_envoye"])
        except Exception:
            alerte.courriel_envoye = False
            alerte.save(update_fields=["courriel_envoye"])
    return alerte


def generer_codes_recuperation(utilisateur):
    """Cree 10 nouveaux codes de recuperation (anciens annules).
    Renvoie les codes en clair, a afficher une seule fois."""
    return CodeRecuperation.generer_pour(utilisateur)


def exporter_donnees_compte(utilisateur):
    """Donnees du compte au format JSON (loi 09-08, droit
    d'acces). Aucun mot de passe, aucun secret 2FA, aucun code
    de recuperation : seulement ce que l'utilisateur peut voir.
    """
    from dossiers.models import DossierF8

    donnees = {
        "compte": {
            "email": utilisateur.email,
            "telephone": utilisateur.telephone,
            "role": utilisateur.role,
            "langue_preferee": utilisateur.langue_preferee,
            "formule_gratuite": utilisateur.formule_gratuite,
            "double_authentification_activee": (
                utilisateur.double_auth_configuree
            ),
            "date_inscription": (
                utilisateur.date_joined.isoformat()
                if utilisateur.date_joined
                else None
            ),
        },
        "dossiers": [],
    }
    citoyen = getattr(utilisateur, "profil_citoyen", None)
    if citoyen is not None:
        donnees["profil"] = {
            "type": "citoyen",
            "nom_complet": nettoyer_texte_simple(citoyen.nom_complet),
            "ville": nettoyer_texte_simple(citoyen.ville),
            "pays_residence": citoyen.pays_residence,
            "est_mre": citoyen.est_mre,
        }
        dossiers = DossierF8.objects.filter(citoyen=citoyen).order_by(
            "-cree_le"
        )
        for dossier in dossiers:
            donnees["dossiers"].append(
                {
                    "id": dossier.pk,
                    "titre": dossier.titre,
                    "statut": dossier.statut,
                    "ville": dossier.ville,
                    "cree_le": dossier.cree_le.isoformat(),
                    "avocat": (
                        nettoyer_texte_simple(dossier.avocat.nom_complet)
                        if dossier.avocat is not None
                        else None
                    ),
                }
            )
    avocat = getattr(utilisateur, "profil_avocat", None)
    if avocat is not None:
        donnees["profil"] = {
            "type": "avocat",
            "nom_complet": nettoyer_texte_simple(avocat.nom_complet),
            "ville": nettoyer_texte_simple(avocat.ville),
            "barreau": nettoyer_texte_simple(avocat.barreau),
            "palier": avocat.palier,
            "specialites": sorted(
                avocat.specialites.values_list("nom", flat=True)
            ),
        }
        dossiers = DossierF8.objects.filter(avocat=avocat).order_by(
            "-cree_le"
        )
        for dossier in dossiers:
            donnees["dossiers"].append(
                {
                    "id": dossier.pk,
                    "titre": dossier.titre,
                    "statut": dossier.statut,
                    "ville": dossier.ville,
                    "cree_le": dossier.cree_le.isoformat(),
                    "citoyen": nettoyer_texte_simple(
                        dossier.citoyen.nom_complet
                    ),
                }
            )
    donnees["securite"] = {
        "sessions_actives": utilisateur.sessions_suivies.filter(
            active=True
        ).count(),
        "codes_recuperation_actifs": (
            utilisateur.codes_recuperation.filter(utilise=False).count()
        ),
        "alertes_connexion": utilisateur.alertes_connexion.count(),
    }
    return donnees
