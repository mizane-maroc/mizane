"""Vues du mode MRE (Lot 2).

Parcours adapté aux Marocains résidant à l'étranger. Le contenu est
lu dans le corpus du domaine MRE (domaine 23), jamais écrit en dur
ici. Le parcours réutilise les écrans F3 (parcours) par lien, sans
dupliquer leur code. Aucune promesse de dépôt par Mizane.
"""
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_GET

from corpus.models import Domaine
from mre.themes import (
    BLOCS_MRE,
    LIBELLE_DEPOT,
    THEMES_MRE,
    URL_PARCOURS,
    URL_PARCOURS_MRE,
)

THEMES_I18N = {
    "documents": {
        "ar": ("الوثائق", "أوراق ووثائق يجب تحضيرها من الخارج."),
        "dar": ("الوثائق", "أوراق ووثائق خاصك تحضرهم من الخارج."),
        "en": ("Documents", "Papers and documents to prepare from abroad."),
    },
    "procuration": {
        "ar": ("الوكالة", "أن تجعل شخصاً يتصرف باسمك في المغرب، من القنصلية."),
        "dar": ("الوكالة", "تخلي شخص يتصرف باسمك في المغرب، من القنصلية."),
        "en": ("Power of attorney", "Have someone act in your name in Morocco, from the consulate."),
    },
    "depot-distance": {
        "ar": ("التسوية عن بعد", "تسوية قضية في المغرب دون العودة: عقار، نزاع، طلاق."),
        "dar": ("التسوية عن بعد", "تسوي قضية في المغرب بلا ما ترجع: عقار، نزاع، طلاق."),
        "en": ("Handling from abroad", "Settle a matter in Morocco without going back: real estate, dispute, divorce."),
    },
}

BLOCS_I18N = {
    "A": {"ar": "وضع مغربي العالم وتعريفه", "dar": "وضع مغربي العالم وتعريفو", "en": "MRE status and definition"},
    "B": {"ar": "الخدمات القنصلية", "dar": "الخدمات القنصلية", "en": "Consular services"},
    "C": {"ar": "حق التصويت والمشاركة السياسية", "dar": "حق التصويت والمشاركة السياسية", "en": "Voting rights and political participation"},
    "D": {"ar": "الملكية العقارية في المغرب", "dar": "الملكية العقارية في المغرب", "en": "Real estate ownership in Morocco"},
    "E": {"ar": "الأسرة والإرث بين بلدين", "dar": "العائلة والإرث بين جوج بلدان", "en": "Family and inheritance between two countries"},
    "F": {"ar": "المال والتحويلات والاستثمار", "dar": "الفلوس والتحويلات والاستثمار", "en": "Money, transfers and investment"},
    "G": {"ar": "العودة إلى المغرب", "dar": "الرجوع للمغرب", "en": "Returning to Morocco"},
    "H": {"ar": "الحماية عند مشكل في الخارج", "dar": "الحماية عند مشكل برا", "en": "Protection when a problem happens abroad"},
    "I": {"ar": "الجنسية والخدمة العسكرية", "dar": "الجنسية والخدمة العسكرية", "en": "Nationality and military service"},
    "J": {"ar": "الضرائب", "dar": "الضرائب", "en": "Taxation"},
}


def _langue(request):
    langue = request.GET.get("langue") or request.session.get("langue") or "fr"
    return langue if langue in {"fr", "ar", "dar", "en"} else "fr"


def _question_affichee(question, langue):
    titre = question.intitule
    if langue != "fr":
        titre = (question.intitule_i18n or {}).get(langue) or titre
    return {"id": question.id, "numero": question.numero, "titre": titre}


@require_GET
def accueil(request):
    """Page du mode MRE : thèmes, blocs du corpus, liens vers F3."""
    langue = _langue(request)
    domaine = Domaine.objects.filter(slug="mre").first()
    questions = []
    if domaine is not None:
        questions = list(
            domaine.questions.order_by("numero").all()
        )
    par_numero = {question.numero: question for question in questions}
    themes = []
    for slug, titre, description, numeros in THEMES_MRE:
        if langue != "fr":
            titre, description = THEMES_I18N.get(slug, {}).get(
                langue, (titre, description)
            )
        themes.append(
            {
                "slug": slug,
                "titre": titre,
                "description": description,
                "questions": [
                    _question_affichee(par_numero[numero], langue)
                    for numero in numeros
                    if numero in par_numero
                ],
            }
        )
    blocs = []
    for lettre, titre, debut, fin in BLOCS_MRE:
        if langue != "fr":
            titre = BLOCS_I18N.get(lettre, {}).get(langue, titre)
        questions_bloc = [
            _question_affichee(question, langue)
            for question in questions
            if debut <= question.numero <= fin
        ]
        blocs.append(
            {
                "lettre": lettre,
                "titre": titre,
                "debut": debut,
                "fin": fin,
                "questions": questions_bloc,
            }
        )
    nom_domaine = ""
    if domaine is not None:
        nom_domaine = domaine.nom
        if langue != "fr":
            nom_domaine = (domaine.nom_i18n or {}).get(langue) or nom_domaine
    contexte = {
        "avertissement": settings.MIZANE_AVERTISSEMENT.get(
            langue, settings.MIZANE_AVERTISSEMENT["fr"]
        ),
        "libelle_depot": LIBELLE_DEPOT,
        "domaine": domaine,
        "nom_domaine": nom_domaine,
        "themes": themes,
        "blocs": blocs,
        "nombre_questions": len(questions),
        "url_parcours_mre": URL_PARCOURS_MRE,
        "url_parcours": URL_PARCOURS,
        "langue": langue,
    }
    return render(request, "mre/accueil.html", contexte)
