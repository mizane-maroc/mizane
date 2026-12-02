"""Vue de la page dossier et action Pack Audience F4 (lot I, I5)."""

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from communs.constantes import LANGUES, LANGUE_FR, ROLE_AVOCAT
from dossiers.models import DateCandidateDelai, DocumentHonoraires, DossierF8, Piece
from dossiers.services_dates_candidates import (
    confirmer_date_candidate,
    extraire_dates_candidates,
    rejeter_date_candidate,
)
from dossiers.services_honoraires import (
    marquer_document_signe,
    preparer_document_honoraires,
)
from dossiers.services_mahakim_manuel import saisir_suivi_mahakim_manuel
from dossiers.services_pack_audience_f4 import construire_pack_audience_f4


def _texte_ui_i5():
    """Libelles simples en francais pour la page dossier et Pack Audience."""
    return {
        "titre": "Pack Audience (F4)",
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


@require_http_methods(["GET", "POST"])
def page_dossier_pack_audience_f4(request, dossier_id):
    """Page d'un dossier avec preparation et telechargement du Pack Audience F4."""
    langue = (request.GET.get("langue") or request.POST.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )

    dossier = (
        DossierF8.objects.select_related(
            "citoyen__utilisateur",
            "avocat__utilisateur",
            "specialite",
        )
        .filter(pk=dossier_id)
        .first()
    )
    if dossier is None:
        return render(
            request,
            "dossiers/pack_audience_dossier.html",
            {
                "t": _texte_ui_i5(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": "Dossier introuvable.",
                "dossier": None,
                "pack": None,
            },
            status=404,
        )

    utilisateur = request.user if getattr(request.user, "is_authenticated", False) else None
    est_proprietaire = (
        utilisateur is not None
        and getattr(utilisateur, "profil_citoyen", None) is not None
        and dossier.citoyen_id == utilisateur.profil_citoyen.pk
    )
    est_avocat_destinataire = (
        utilisateur is not None
        and getattr(utilisateur, "role", None) == ROLE_AVOCAT
        and getattr(utilisateur, "profil_avocat", None) is not None
        and dossier.avocat_id == utilisateur.profil_avocat.pk
    )

    if not (est_proprietaire or est_avocat_destinataire):
        return render(
            request,
            "dossiers/pack_audience_dossier.html",
            {
                "t": _texte_ui_i5(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": "Acces refuse a ce dossier.",
                "dossier": dossier,
                "pack": None,
            },
            status=403,
        )

    action = (request.POST.get("action") or "preparer").strip() if request.method == "POST" else "preparer"
    telecharger_bundle = request.method == "POST" and action == "telecharger_bundle"
    message_action = None
    erreur_action = None
    if request.method == "POST" and action in {
        "preparer_honoraires",
        "signer_honoraires",
        "extraire_dates",
        "confirmer_date",
        "rejeter_date",
        "saisir_mahakim",
    }:
        if not est_avocat_destinataire:
            erreur_action = "Action reservee a l'avocat du dossier."
        else:
            avocat = utilisateur.profil_avocat
            try:
                if action == "preparer_honoraires":
                    preparer_document_honoraires(
                        dossier,
                        avocat,
                        request.POST.get("type_document", ""),
                        request.POST.get("montant_honoraires_mad"),
                        request.POST.get("montant_provision_mad"),
                    )
                    message_action = "Document prepare. Relis-le avant signature."
                elif action == "signer_honoraires":
                    document = get_object_or_404(
                        DocumentHonoraires,
                        id=request.POST.get("document_id"),
                        dossier=dossier,
                        avocat=avocat,
                    )
                    marquer_document_signe(
                        document,
                        avocat,
                        relecture_confirmee=request.POST.get("relecture_confirmee") == "oui",
                    )
                    message_action = "Document marque signe par l'avocat."
                elif action == "extraire_dates":
                    piece = None
                    if request.POST.get("piece_id"):
                        piece = get_object_or_404(
                            Piece, id=request.POST.get("piece_id"), dossier=dossier
                        )
                    candidates = extraire_dates_candidates(
                        dossier,
                        avocat,
                        request.POST.get("texte_source", ""),
                        piece=piece,
                    )
                    message_action = f"{len(candidates)} date(s) candidate(s) a confirmer."
                elif action == "confirmer_date":
                    candidate = get_object_or_404(
                        DateCandidateDelai,
                        id=request.POST.get("candidate_id"),
                        dossier=dossier,
                        avocat=avocat,
                    )
                    confirmer_date_candidate(
                        candidate, avocat, libelle=request.POST.get("libelle") or None
                    )
                    message_action = "Date confirmee. Alerte cockpit creee."
                elif action == "rejeter_date":
                    candidate = get_object_or_404(
                        DateCandidateDelai,
                        id=request.POST.get("candidate_id"),
                        dossier=dossier,
                        avocat=avocat,
                    )
                    rejeter_date_candidate(candidate, avocat)
                    message_action = "Date candidate rejetee."
                elif action == "saisir_mahakim":
                    from datetime import date as date_classe

                    def _date_post(nom):
                        valeur = request.POST.get(nom)
                        return date_classe.fromisoformat(valeur) if valeur else None

                    saisir_suivi_mahakim_manuel(
                        dossier,
                        avocat,
                        request.POST.get("statut_saisi", ""),
                        _date_post("date_statut"),
                        prochaine_date=_date_post("prochaine_date"),
                        reference_mahakim=request.POST.get("reference_mahakim", ""),
                        note=request.POST.get("note", ""),
                    )
                    message_action = "Suivi Mahakim manuel enregistre."
            except (PermissionDenied, ValidationError) as exc:
                erreur_action = str(exc)

    try:
        pack = construire_pack_audience_f4(
            dossier=dossier,
            utilisateur=utilisateur,
            langue=langue,
            inclure_bundle_pdf=telecharger_bundle,
            journaliser=telecharger_bundle,
        )
    except PermissionDenied as exc:
        pack_apercu = construire_pack_audience_f4(
            dossier=dossier,
            utilisateur=utilisateur,
            langue=langue,
            inclure_bundle_pdf=False,
            journaliser=False,
        )
        return render(
            request,
            "dossiers/pack_audience_dossier.html",
            {
                "t": _texte_ui_i5(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": str(exc) or "Telechargement du bundle refuse.",
                "dossier": dossier,
                "pack": pack_apercu,
            },
            status=403,
        )

    if telecharger_bundle and pack["bundle_pdf"]["genere"] and pack["bundle_pdf"]["octets"]:
        reponse = HttpResponse(
            pack["bundle_pdf"]["octets"],
            content_type="application/pdf",
        )
        reponse["Content-Disposition"] = (
            f'attachment; filename="pack_audience_{dossier.id}.pdf"'
        )
        return reponse

    return render(
        request,
        "dossiers/pack_audience_dossier.html",
        {
            "t": _texte_ui_i5(),
            "langue": langue,
            "langues": LANGUES,
            "avertissement": avertissement,
            "erreur_acces": None,
            "dossier": dossier,
            "pack": pack,
            "message_action": message_action,
            "erreur_action": erreur_action,
            "est_avocat_destinataire": est_avocat_destinataire,
            "documents_honoraires": dossier.documents_honoraires.all(),
            "dates_candidates": dossier.dates_candidates_delai.all(),
            "suivis_mahakim": dossier.suivis_mahakim_manuels.all(),
        },
    )
