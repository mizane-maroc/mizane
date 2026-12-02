"""Evaluation des avocats, invitation avocat, suivi des pilotes."""
from django.db.models import Avg, Count
from django.shortcuts import render

from comptes.models import Avocat, Citoyen, EvaluationAvocat


def page_evaluer_avocat(request):
    message = ""
    citoyen = None
    if request.user.is_authenticated:
        citoyen = Citoyen.objects.filter(utilisateur=request.user).first()
    if request.method == "POST":
        if citoyen is None:
            message = "Connecte-toi avec un compte citoyen."
        elif request.POST.get("rendez_vous_confirme") != "oui":
            message = "L'évaluation exige un rendez-vous confirmé."
        else:
            avocat = Avocat.objects.filter(id=request.POST.get("avocat")).first()
            if avocat is None:
                message = "Avocat introuvable."
            else:
                EvaluationAvocat.objects.update_or_create(
                    citoyen=citoyen,
                    avocat=avocat,
                    defaults={
                        "note": max(1, min(5, int(request.POST.get("note", "3")))),
                        "commentaire": request.POST.get("commentaire", "").strip(),
                        "rendez_vous_confirme": True,
                    },
                )
                message = "Évaluation enregistrée."
    avocats = Avocat.objects.annotate(moyenne=Avg("evaluations_recues__note"), nombre=Count("evaluations_recues"))
    return render(request, "comptes/evaluer_avocat.html", {"avocats": avocats, "message": message})


def page_inviter_avocat(request):
    texte = ""
    if request.method == "POST":
        nom = request.POST.get("nom_avocat", "").strip()
        texte = (
            f"Bonjour Maître {nom}, je prépare mon dossier avec Mizane, "
            "la plateforme marocaine d'information juridique vérifiée au Bulletin officiel. "
            "Je viendrai avec un dossier prêt. Vous pouvez découvrir l'espace avocat sur Mizane."
        )
    return render(request, "comptes/inviter_avocat.html", {"texte": texte})


def page_suivi_pilotes(request):
    autorise = request.user.is_authenticated and request.user.is_staff
    par_ville = []
    par_specialite = []
    if autorise:
        par_ville = Avocat.objects.values("ville").annotate(total=Count("id")).order_by("-total")
        par_specialite = Avocat.objects.values("specialites__nom").annotate(total=Count("id")).order_by("-total")
    return render(request, "comptes/suivi_pilotes.html", {"autorise": autorise, "par_ville": par_ville, "par_specialite": par_specialite})
