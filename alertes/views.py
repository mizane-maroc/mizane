"""Vues du module F4 (alertes de delais, lot 2).

- Liste des alertes de l'avocat connecte, avec le code couleur F4
  calcule en direct par alertes.services (rouge moins de 48h,
  orange de 48h a 7 jours, normal au-dela) : la couleur affichee
  reprend desormais le champ niveau stocke par le lot 1, qui
  appliquait deja orange de 48h a 7 jours. L'alignement a ete
  decide par Moulay le 18 novembre 2026 (decision Lot 1 n. 10).
- Creation d'une alerte a partir du formulaire de saisie
  (libelle, type de delai, date de depart ou date limite, dossier
  lie). L'alerte est dossiers.AlerteDelai (lot 1) ; le detail de
  la saisie est conserve dans alertes.DetailDelai.
- Calcul sans enregistrement (endpoint JSON) : permet a tout
  utilisateur, y compris un citoyen sans compte avocat, de
  calculer une echeance et sa couleur. Le modele du lot 1 ne lie
  une alerte qu'a un avocat : l'enregistrement des delais d'un
  citoyen demande une evolution du modele, documentee dans le
  journal des decisions.
- Avertissement permanent et note sur les fetes religieuses sur
  chaque ecran.
"""
import json

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from communs.constantes import LANGUES_CHAMP_DATE
from comptes.jeton_api import jeton_api_requis
from comptes.models import Avocat
from dossiers.models import AlerteDelai

from . import services
from .forms import DelaiForm
from .models import DetailDelai


def _profil_avocat(request):
    """Profil Avocat de l'utilisateur connecte, ou None si le
    compte n'est pas un compte avocat."""
    try:
        return request.user.profil_avocat
    except (Avocat.DoesNotExist, AttributeError):
        return None


def _contexte_commun():
    """Avertissement permanent et note sur les fetes religieuses,
    presents sur chaque ecran du module."""
    return {
        "avertissement": services.AVERTISSEMENT,
        "note_fetes_religieuses": services.NOTE_FETES_RELIGIEUSES,
    }


def _enrichir_alerte(alerte, maintenant):
    """Ajoute a une alerte sa couleur F4 calculee en direct, le
    temps restant et la mention du report si elle existe."""
    couleur = services.couleur_delai(alerte.date_limite, maintenant)
    alerte.couleur_f4 = couleur
    alerte.libelle_couleur_f4 = services.LIBELLES_COULEUR[couleur]
    alerte.delai_restant = services.delai_restant_texte(
        alerte.date_limite, maintenant
    )
    detail = getattr(alerte, "detail", None)
    alerte.type_delai = detail.type_delai if detail else ""
    alerte.mention_report = (
        detail.mention_report if detail and detail.reporte else ""
    )
    return alerte


@login_required
def liste_alertes(request):
    """GET /alertes/ : alertes de l'avocat connecte, triees par
    echeance. Un citoyen sans compte avocat voit l'explication et
    le lien vers le calcul sans enregistrement."""
    avocat = _profil_avocat(request)
    maintenant = timezone.now()
    filtre = Q(utilisateur=request.user)
    if avocat is not None:
        filtre = filtre | Q(avocat=avocat)
    alertes = [
        _enrichir_alerte(alerte, maintenant)
        for alerte in AlerteDelai.objects.filter(
            filtre
        ).select_related("dossier", "detail").order_by("date_limite")
    ]
    contexte = _contexte_commun()
    contexte.update(
        {
            "avocat": avocat,
            "alertes": alertes,
        }
    )
    return render(request, "alertes/liste.html", contexte)


@login_required
def nouvelle_alerte(request):
    """GET/POST /alertes/nouveau/ : enregistrement d'un delai.
    Sans compte avocat, le formulaire n'est pas propose : le
    calcul sans enregistrement reste disponible."""
    avocat = _profil_avocat(request)
    if request.method == "POST":
        formulaire = DelaiForm(request.POST, avocat=avocat)
        if formulaire.is_valid():
            donnees = formulaire.cleaned_data
            alerte = AlerteDelai.objects.create(
                avocat=avocat,
                utilisateur=request.user,
                dossier=donnees.get("dossier"),
                libelle=donnees["libelle"],
                date_limite=services.fin_de_journee(
                    donnees["date_limite_retenue"]
                ),
            )
            DetailDelai.objects.create(
                alerte=alerte,
                type_delai=donnees["type_delai"],
                date_depart=donnees.get("date_depart"),
                duree_jours=donnees.get("duree_jours"),
                date_limite_saisie=donnees["date_limite_saisie"],
                reporte=donnees["reporte"],
                mention_report=donnees["mention_report"],
            )
            return redirect("alertes:liste")
    else:
        initial = {}
        if request.GET.get("libelle"):
            initial["libelle"] = request.GET["libelle"]
        if request.GET.get("type_delai"):
            initial["type_delai"] = request.GET["type_delai"]
        if request.GET.get("date_limite"):
            initial["date_limite"] = request.GET["date_limite"]
        formulaire = DelaiForm(initial=initial, avocat=avocat)
    # Lot 1 (2026-12-07) : les dates s'affichent dans la langue
    # du site, pas dans celle du navigateur (mm/dd/yyyy).
    langue = request.GET.get("langue") or request.session.get("langue") or "fr"
    for champ in ("date_depart", "date_limite"):
        formulaire.fields[champ].widget.attrs["lang"] = (
            LANGUES_CHAMP_DATE.get(langue, "fr-FR")
        )
    contexte = _contexte_commun()
    contexte.update({"avocat": avocat, "form": formulaire})
    return render(request, "alertes/nouvelle.html", contexte)


@login_required
@require_POST
def marquer_traitee(request, alerte_id):
    """POST /alertes/<id>/traitee/ : marque une alerte traitee.
    Seul l'avocat proprietaire de l'alerte peut le faire."""
    avocat = _profil_avocat(request)
    filtre = Q(utilisateur=request.user)
    if avocat is not None:
        filtre = filtre | Q(avocat=avocat)
    alerte = get_object_or_404(
        AlerteDelai.objects.filter(filtre), pk=alerte_id
    )
    alerte.statut = AlerteDelai.STATUT_TRAITEE
    alerte.save(update_fields=["statut"])
    return redirect("alertes:liste")


def _analyser_parametres(donnees):
    """Lit date_limite ou (date_depart, duree_jours) dans un
    dictionnaire de parametres. Renvoie (parametres, erreur)."""
    from datetime import datetime

    def _lire_date(valeur):
        if not valeur:
            return None, None
        try:
            return (
                datetime.strptime(str(valeur), "%Y-%m-%d").date(),
                None,
            )
        except ValueError:
            return None, (
                "Date invalide : utilisez le format AAAA-MM-JJ, "
                f"par exemple 2027-01-01 (recu : {valeur})."
            )

    limite, erreur = _lire_date(donnees.get("date_limite"))
    if erreur:
        return None, erreur
    depart, erreur = _lire_date(donnees.get("date_depart"))
    if erreur:
        return None, erreur
    duree_brute = donnees.get("duree_jours")
    duree = None
    if duree_brute not in (None, ""):
        try:
            duree = int(duree_brute)
        except (TypeError, ValueError):
            return None, "Duree invalide : un nombre entier de jours."
        if duree < 1:
            return None, "Duree invalide : au moins 1 jour."
    par_calcul = depart is not None or duree is not None
    if limite is not None and par_calcul:
        return None, (
            "Donnez soit une date limite, soit une date de depart "
            "et une duree, pas les deux."
        )
    if limite is None and not (depart is not None and duree is not None):
        return None, (
            "Donnez une date limite, ou une date de depart avec "
            "une duree en jours."
        )
    return {
        "date_limite": limite,
        "date_depart": depart,
        "duree_jours": duree,
    }, None


@jeton_api_requis
def calculer_delai(request):
    """GET ou POST /alertes/calculer/ : calcul d'echeance sans
    enregistrement. Parametres : date_limite (AAAA-MM-JJ) ou
    date_depart et duree_jours. Renvoie la date retenue apres
    report, la mention du report, la couleur F4 et le temps
    restant. Aucune donnee n'est enregistree. Jeton API
    obligatoire (Authorization: Token <cle>), decision Lot 1
    n. 9 (18 novembre 2026)."""
    if request.method == "POST":
        try:
            donnees = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse(
                {"erreur": "Corps JSON invalide."}, status=400
            )
        if not isinstance(donnees, dict):
            return JsonResponse(
                {"erreur": "Corps JSON invalide."}, status=400
            )
    elif request.method == "GET":
        donnees = request.GET
    else:
        return JsonResponse(
            {"erreur": "Methode non acceptee."}, status=405
        )
    parametres, erreur = _analyser_parametres(donnees)
    if erreur:
        return JsonResponse({"erreur": erreur}, status=400)
    if parametres["date_limite"] is not None:
        saisie, retenue, reporte, mention = (
            services.resoudre_date_limite(parametres["date_limite"])
        )
    else:
        saisie, retenue, reporte, mention = (
            services.calculer_date_limite(
                parametres["date_depart"], parametres["duree_jours"]
            )
        )
    date_limite = services.fin_de_journee(retenue)
    maintenant = timezone.now()
    couleur = services.couleur_delai(date_limite, maintenant)
    return JsonResponse(
        {
            "date_limite_saisie": saisie.isoformat(),
            "date_limite_retenue": retenue.isoformat(),
            "reporte": reporte,
            "mention_report": mention,
            "couleur": couleur,
            "libelle_couleur": services.LIBELLES_COULEUR[couleur],
            "delai_restant": services.delai_restant_texte(
                date_limite, maintenant
            ),
            "avertissement": services.AVERTISSEMENT,
            "note_fetes_religieuses": (
                services.NOTE_FETES_RELIGIEUSES
            ),
        }
    )
