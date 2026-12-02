"""Vue de la page du Traducteur d'actes avec chainage F1 (lot I, I2)."""

from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from communaute.services_chainage_f1 import (
    analyser_acte_f1,
    chainer_acte_vers_coffre_et_alerte_f4,
)
from communaute.services_traducteur import MENTION_OBLIGATOIRE
from communs.constantes import LANGUES, LANGUE_FR
from comptes.models import Avocat, Citoyen
from corpus.models import QuestionVerifiee
from dossiers.models import Coffre


def _texte_ui_i2():
    """Libelles simples en francais pour la page du Traducteur."""
    return {
        "titre": "Traducteur d'actes (F1)",
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


def _date_iso_ou_none(valeur):
    """Convertit une date ISO AAAA-MM-JJ en date, ou None si absente/invalide."""
    texte = str(valeur or "").strip()
    if not texte:
        return None
    try:
        return date.fromisoformat(texte)
    except ValueError:
        return None


@require_http_methods(["GET", "POST"])
def page_traducteur_f1(request):
    """Page du Traducteur : analyse F1, depot optionnel au Coffre et alerte F4 si date fournie."""
    langue = (
        request.GET.get("langue") or request.POST.get("langue") or LANGUE_FR
    ).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )

    texte_initial = ""
    if request.session.get("f0_texte_confirme_valide"):
        texte_initial = str(request.session.get("f0_texte_confirme") or "")

    texte_saisi = texte_initial
    analyse = None
    resultat_aval = None
    erreur_message = None

    coffre_utilisateur = None
    profil_citoyen = None
    if getattr(request.user, "is_authenticated", False):
        profil_citoyen = (
            getattr(request.user, "profil_citoyen", None)
            or Citoyen.objects.filter(utilisateur=request.user).first()
        )
        if profil_citoyen is not None:
            coffre_utilisateur = Coffre.objects.filter(citoyen=profil_citoyen).first()

    avocats_disponibles = list(
        Avocat.objects.select_related("utilisateur").order_by("id")
    )

    if request.method == "POST":
        action = (request.POST.get("action") or "analyser").strip()
        texte_saisi = request.POST.get("texte", "")
        question_id = request.POST.get("question_id")
        question_obj = None
        if question_id:
            try:
                question_obj = QuestionVerifiee.objects.filter(
                    pk=int(question_id)
                ).first()
            except (TypeError, ValueError):
                question_obj = None

        try:
            if action == "actions_aval":
                coffre_cible = coffre_utilisateur
                if coffre_cible is None and request.POST.get("coffre_id"):
                    coffre_cible = Coffre.objects.filter(
                        pk=int(request.POST.get("coffre_id"))
                    ).first()

                fichier_piece = request.FILES.get("fichier_piece")
                nom_fichier = (
                    request.POST.get("nom_fichier") or ""
                ).strip() or getattr(fichier_piece, "name", "")

                avocat_alerte = None
                avocat_id_brut = request.POST.get("avocat_id")
                if avocat_id_brut:
                    avocat_alerte = Avocat.objects.filter(
                        pk=int(avocat_id_brut)
                    ).first()
                elif getattr(request.user, "is_authenticated", False):
                    avocat_alerte = (
                        getattr(request.user, "profil_avocat", None)
                        or Avocat.objects.filter(utilisateur=request.user).first()
                    )

                date_limite_saisie = _date_iso_ou_none(
                    request.POST.get("date_limite_saisie")
                )
                type_delai = (request.POST.get("type_delai") or "").strip()
                libelle_alerte = (
                    request.POST.get("libelle_alerte") or ""
                ).strip()

                if coffre_cible is None or fichier_piece is None:
                    raise ValidationError(
                        "Un Coffre existant et un fichier sont requis pour deposer la piece."
                    )

                resultat_aval = chainer_acte_vers_coffre_et_alerte_f4(
                    texte=texte_saisi,
                    coffre=coffre_cible,
                    fichier_piece=fichier_piece,
                    nom_fichier=nom_fichier,
                    avocat_alerte=avocat_alerte,
                    type_delai=type_delai,
                    date_limite_saisie=date_limite_saisie,
                    libelle_alerte=libelle_alerte,
                    question=question_obj,
                )
                analyse = resultat_aval["analyse"]
            else:
                analyse = analyser_acte_f1(
                    texte=texte_saisi,
                    question=question_obj,
                )
        except ValidationError as exc:
            erreur_message = (
                "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
            )
        except ValueError as exc:
            erreur_message = str(exc)

    contexte = {
        "t": _texte_ui_i2(),
        "langue": langue,
        "langues": LANGUES,
        "avertissement": avertissement,
        "mention_obligatoire_traducteur": MENTION_OBLIGATOIRE,
        "texte_saisi": texte_saisi,
        "analyse": analyse,
        "resultat_aval": resultat_aval,
        "erreur_message": erreur_message,
        "coffre_utilisateur": coffre_utilisateur,
        "avocats_disponibles": avocats_disponibles,
    }
    return render(request, "communaute/traducteur.html", contexte)
