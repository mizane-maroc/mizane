"""Vue HTML de la Fiche de Rappel Légal du Pacte Amiable
Pré-Tribunal (cahier des charges, section 4.14.5).

GET : page de génération, avec la référence BO qui sera citée.
POST : télécharge la fiche PDF et enregistre une trace de
génération après succès (point P1.8). La génération exige un compte :
la fiche est un document personnel du citoyen. Sans référence
BO complète pour la question, la page l'explique et aucun PDF
n'est produit.
"""
import io

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse
from django.shortcuts import get_object_or_404, render

from comptes.models import Citoyen, nettoyer_texte_simple
from corpus.models import QuestionVerifiee
from dossiers.services_pacte import reference_bo_pour_question
from dossiers.services_trace_pacte import generer_pacte_et_tracer
from parcours.models import Parcours

ERREUR_SANS_REFERENCE = (
    "La fiche ne peut pas être générée pour cette question : "
    "aucune référence complète au Bulletin officiel (numéro et "
    "date) n'est disponible dans le corpus."
)


@login_required
def fiche_pacte(request, question_id):
    """GET : formulaire de génération. POST : fiche PDF en
    téléchargement."""
    question = get_object_or_404(
        QuestionVerifiee.objects.select_related("domaine")
        .prefetch_related("articles"),
        pk=question_id,
    )
    reference = reference_bo_pour_question(question)
    citoyen = Citoyen.objects.filter(
        utilisateur=request.user
    ).first()
    nom_defaut = (
        nettoyer_texte_simple(citoyen.nom_complet) if citoyen else ""
    )
    if request.method == "POST":
        if reference is None:
            return render(
                request,
                "dossiers/pacte.html",
                {
                    "question": question,
                    "reference": None,
                    "erreur": ERREUR_SANS_REFERENCE,
                    "langue": "fr",
                },
                status=400,
            )
        nom = request.POST.get("nom_citoyen", "").strip()[:200]
        destinataire = request.POST.get(
            "destinataire", ""
        ).strip()[:200]
        parcours = Parcours.objects.filter(
            utilisateur=request.user, question=question
        ).first()
        try:
            pdf, _infos, _trace = generer_pacte_et_tracer(
                question,
                request.user,
                parcours=parcours,
                langue="fr",
                nom_citoyen=nom,
                destinataire=destinataire,
            )
        except (ValueError, ValidationError) as erreur:
            return render(
                request,
                "dossiers/pacte.html",
                {
                    "question": question,
                    "reference": reference,
                    "erreur": str(erreur),
                    "langue": "fr",
                },
                status=400,
            )
        reponse = FileResponse(
            io.BytesIO(pdf), content_type="application/pdf"
        )
        reponse["Content-Disposition"] = (
            'attachment; filename="fiche-rappel-legal.pdf"'
        )
        return reponse
    return render(
        request,
        "dossiers/pacte.html",
        {
            "question": question,
            "reference": reference,
            "nom_defaut": nom_defaut,
            "langue": "fr",
        },
    )
