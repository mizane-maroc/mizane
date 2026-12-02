"""Utilitaires de test du parcours (Lot 2).

Toutes les donnees de test sont CLAIREMENT FAUSSES et marquees
comme telles ("de test", "sans contenu juridique") : elles ne
contiennent aucun droit invente et ne servent qu'a verifier les
regles du parcours et du verificateur.
"""
from corpus.models import Domaine, QuestionVerifiee


def _points_test(point4, point5):
    """8 points de test, sans contenu juridique. Seuls les points
    4 et 5 portent le texte a decouper."""
    points = {}
    for numero in range(1, 9):
        points[str(numero)] = {
            "fr": (
                f"Point de test {numero} : texte de test sans "
                "contenu juridique."
            ),
            "ar": None,
            "dar": None,
            "en": None,
        }
    points["4"] = {"fr": point4, "ar": None, "dar": None, "en": None}
    points["5"] = {"fr": point5, "ar": None, "dar": None, "en": None}
    return points


def creer_question(point4, point5, numero=1, slug="test"):
    """Cree un domaine de test et une question de test avec les
    points 4 et 5 donnes."""
    domaine, _ = Domaine.objects.get_or_create(
        slug=slug,
        defaults={"nom": "Domaine de test", "nombre_questions": 1},
    )
    return QuestionVerifiee.objects.create(
        domaine=domaine,
        numero=numero,
        intitule=f"Question de test numero {numero}",
        points=_points_test(point4, point5),
    )
