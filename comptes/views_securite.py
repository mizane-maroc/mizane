"""Page Securite du profil (lots 5 et 6).

Une seule page, style Meta : etat de la double authentification,
codes de recuperation, sessions actives, alertes de connexion,
changement de mot de passe, telechargement des donnees (loi 09-08),
suppression du compte et, pour les avocats seulement, photo de
profil. Toutes les vues exigent une session connectee.
"""
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.forms import ModelForm
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from .models import Avocat, CodeRecuperation, SessionUtilisateur
from .services_securite import (
    _smtp_configure,
    exporter_donnees_compte,
    generer_codes_recuperation as generer_codes_service,
    nom_appareil_lisible,
)
from .services_suppression import supprimer_compte

LOGIN_URL = reverse_lazy("comptes:page_connexion")
TAILLE_MAX_PHOTO_OCTETS = 2 * 1024 * 1024


class FormulairePhotoAvocat(ModelForm):
    """Photo de profil avocat : image de 2 Mo maximum."""

    class Meta:
        model = Avocat
        fields = ["photo"]

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo is not None and photo.size > TAILLE_MAX_PHOTO_OCTETS:
            from django.core.exceptions import ValidationError

            raise ValidationError(
                "La photo doit faire 2 Mo maximum."
            )
        return photo


@login_required(login_url=LOGIN_URL)
def page_securite(request):
    """Page Securite : tout l'etat de securite du compte, avec
    les liens vers la configuration 2FA et le changement de mot
    de passe. Les codes de recuperation nouveaux sont affiches
    une seule fois, puis retires de la session."""
    utilisateur = request.user
    cle_courante = request.session.session_key
    langue = request.GET.get("langue") or request.session.get("langue") or "fr"
    if langue not in ("fr", "ar", "dar", "en"):
        langue = "fr"
    sessions = SessionUtilisateur.objects.filter(
        utilisateur=utilisateur, active=True
    ).order_by("-cree_le")
    for session in sessions:
        session.est_courante = session.cle_session == cle_courante
        session.appareil_lisible = nom_appareil_lisible(
            session.appareil, langue=langue
        )
    alertes = list(utilisateur.alertes_connexion.all()[:20])
    for alerte in alertes:
        alerte.appareil_lisible = nom_appareil_lisible(
            alerte.appareil, langue=langue
        )
    codes_nouveaux = request.session.pop(
        "codes_recuperation_nouveaux", None
    )
    avocat = getattr(utilisateur, "profil_avocat", None)
    return render(
        request,
        "comptes/securite.html",
        {
            "double_auth_activee": utilisateur.double_auth_configuree,
            "double_auth_obligatoire": utilisateur.double_auth_obligatoire,
            "codes_restants": CodeRecuperation.objects.filter(
                utilisateur=utilisateur, utilise=False
            ).count(),
            "codes_nouveaux": codes_nouveaux,
            "sessions": sessions,
            "alertes": alertes,
            "courriel_alerte_actif": _smtp_configure(),
            "est_avocat": avocat is not None,
            "avocat": avocat,
            "formulaire_photo": FormulairePhotoAvocat(instance=avocat)
            if avocat is not None
            else None,
        },
    )


@login_required(login_url=LOGIN_URL)
@require_POST
def generer_codes_recuperation(request):
    """Genere 10 nouveaux codes de recuperation, annule les
    anciens non utilises, et les affiche une seule fois sur la
    page Securite."""
    codes = generer_codes_service(request.user)
    request.session["codes_recuperation_nouveaux"] = codes
    messages.success(
        request,
        "10 nouveaux codes de recuperation ont ete generes. "
        "Notez-les maintenant : ils ne seront plus affiches.",
    )
    return redirect("comptes:page_securite")


@login_required(login_url=LOGIN_URL)
@require_POST
def revoquer_session(request):
    """Revoque une session active, sauf la session courante.
    La session Django correspondante est aussi effacee, pour
    qu'elle ne puisse plus servir."""
    session_id = request.POST.get("session_id") or ""
    try:
        session = SessionUtilisateur.objects.get(
            pk=int(session_id),
            utilisateur=request.user,
            active=True,
        )
    except (SessionUtilisateur.DoesNotExist, TypeError, ValueError):
        messages.error(request, "Session introuvable.")
        return redirect("comptes:page_securite")
    if session.cle_session == request.session.session_key:
        messages.error(
            request,
            "Impossible de revoquer la session en cours. "
            "Utilisez la deconnexion pour quitter cet appareil.",
        )
        return redirect("comptes:page_securite")
    session.revoquer()
    Session.objects.filter(session_key=session.cle_session).delete()
    messages.success(request, "Session revoquee.")
    return redirect("comptes:page_securite")


@login_required(login_url=LOGIN_URL)
def telecharger_donnees(request):
    """Telechargement des donnees du compte en JSON (loi 09-08,
    droit d'acces) : identite, role, formule, dossiers."""
    donnees = exporter_donnees_compte(request.user)
    reponse = JsonResponse(
        donnees, json_dumps_params={"ensure_ascii": False, "indent": 2}
    )
    reponse["Content-Disposition"] = (
        'attachment; filename="mizane-mes-donnees.json"'
    )
    return reponse


@login_required(login_url=LOGIN_URL)
@require_POST
def supprimer_mon_compte(request):
    """Suppression du compte depuis la page Securite, avec
    confirmation explicite. Utilise le meme service que l'API
    api_supprimer_compte (loi 09-08, anonymisation). Apres la
    suppression, l'utilisateur est deconnecte."""
    if request.POST.get("confirmation") != "oui":
        messages.error(
            request,
            "Cochez la confirmation pour supprimer votre compte.",
        )
        return redirect("comptes:page_securite")
    supprimer_compte(request.user)
    logout(request)
    messages.success(
        request,
        "Votre compte a ete supprime conformement a la loi 09-08.",
    )
    return redirect("parcours:accueil")


@login_required(login_url=LOGIN_URL)
@require_POST
def televerser_photo(request):
    """Televersement de la photo de profil, avocats seulement.
    Aucun champ ni formulaire cote citoyen."""
    avocat = getattr(request.user, "profil_avocat", None)
    if avocat is None:
        messages.error(
            request, "La photo de profil est reservee aux avocats."
        )
        return redirect("comptes:page_securite")
    formulaire = FormulairePhotoAvocat(
        request.POST, request.FILES, instance=avocat
    )
    if not formulaire.is_valid():
        for erreurs in formulaire.errors.values():
            for erreur in erreurs:
                messages.error(request, str(erreur))
        return redirect("comptes:page_securite")
    if request.POST.get("retirer_photo") == "oui":
        if avocat.photo:
            avocat.photo.delete(save=False)
        avocat.photo = None
        avocat.save(update_fields=["photo"])
        messages.success(request, "Photo retiree.")
        return redirect("comptes:page_securite")
    formulaire.save()
    messages.success(request, "Photo de profil mise a jour.")
    return redirect("comptes:page_securite")
