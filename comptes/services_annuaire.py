"""Avocats listables dans l'annuaire et proposables pour une
transmission de dossier.

Regle du cahier (critere 4.7.8, lot E) : l'annuaire public ne
liste que les avocats dont le justificatif d'inscription au
barreau est verifie par le back-office. Mizane n'affiche aucun
profil non verifie.

Acces ouvert (mode test decide par Moulay) : pour que la
transmission citoyen vers avocat soit testable avant tout
pilote, les avocats a fiche complete mais non encore verifies
sont aussi listables, marques comme non verifies. Des que
l'acces ouvert se ferme, ils disparaissent de l'annuaire.
Aucune verification n'est inventee : le badge dit la verite.
"""
from django.conf import settings
from django.db.models import Count, Q

from comptes.models import Avocat


def avocats_listables():
    """Queryset des avocats proposables, tri alphabetique fixe,
    sans classement ni mise en avant."""
    verifies = Q(justificatif_barreau_verifie=True)
    if not getattr(settings, "MIZANE_ACCES_OUVERT", False):
        return Avocat.objects.filter(verifies).order_by(
            "nom_complet", "pk"
        )
    fiche_complete = (
        ~Q(nom_complet="")
        & ~Q(ville="")
        & ~Q(barreau="")
        & Q(nb_specialites__gt=0)
    )
    return (
        Avocat.objects.annotate(nb_specialites=Count("specialites"))
        .filter(verifies | fiche_complete)
        .order_by("nom_complet", "pk")
    )
