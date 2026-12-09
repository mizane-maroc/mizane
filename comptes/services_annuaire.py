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
import re
import unicodedata

from django.conf import settings
from django.db.models import Count, Q

from comptes.models import Avocat, nettoyer_texte_simple

# Les 17 barreaux du Maroc (sieges des Ordres des avocats, loi
# 28-08) : Casablanca, Rabat, Fes, Marrakech, Meknes, Tanger,
# Oujda, Agadir, Kenitra, Tetouan, Safi, El Jadida, Settat,
# Beni Mellal, Nador, Taza, Khouribga. Seule cette liste fermee
# peut s'afficher dans l'annuaire : une valeur libre saisie a
# l'inscription qui n'y ressemble pas n'est jamais affichee
# comme un barreau, et n'est jamais corrigee en base.
VILLES_BARREAUX_MAROC = (
    "Casablanca",
    "Rabat",
    "Fès",
    "Marrakech",
    "Meknès",
    "Tanger",
    "Oujda",
    "Agadir",
    "Kénitra",
    "Tétouan",
    "Safi",
    "El Jadida",
    "Settat",
    "Béni Mellal",
    "Nador",
    "Taza",
    "Khouribga",
)

# Noms composes attestes (ex. presse) pour deux barreaux, qui
# designent le meme siege : on les affiche tels quels, on ne les
# invente pas et on n'en deduit pas un autre barreau.
ALIAS_BARREAUX_MAROC = {
    "agadir laayoune": "Agadir-Laâyoune",
    "nador el hoceima": "Nador-El Hoceïma",
}

_PREFIXE_BARREAU = re.compile(
    r"^(barreau\s+(de\s+|d['’]\s*|du\s+)?)", re.IGNORECASE
)


def _normaliser_ville(valeur):
    """Minuscules, sans accents, espaces et traits d'union normalises."""
    decomposee = unicodedata.normalize("NFD", valeur or "")
    sans_accents = "".join(
        caractere
        for caractere in decomposee
        if unicodedata.category(caractere) != "Mn"
    )
    return re.sub(r"[\s\-]+", " ", sans_accents.lower()).strip()


_NOMS_BARREAUX_NORMALISES = {
    _normaliser_ville(ville): ville for ville in VILLES_BARREAUX_MAROC
}


def barreau_affiche(valeur):
    """Renvoie le barreau a afficher, ou "" si la valeur ne
    ressemble a aucun vrai barreau marocain.

    Accepte la ville seule (« Casablanca ») ou la forme
    « Barreau de X » / « Barreau d'X », sans tenir compte de la
    casse ni des accents. Ne corrige jamais la valeur en base :
    une valeur incoherente s'affiche « Barreau non renseigné »
    dans les gabarits.
    """
    ville = nettoyer_texte_simple(valeur)
    ville = _PREFIXE_BARREAU.sub("", ville).strip()
    if not ville:
        return ""
    normalisee = _normaliser_ville(ville)
    if normalisee in _NOMS_BARREAUX_NORMALISES:
        return _NOMS_BARREAUX_NORMALISES[normalisee]
    if normalisee in ALIAS_BARREAUX_MAROC:
        return ALIAS_BARREAUX_MAROC[normalisee]
    return ""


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
