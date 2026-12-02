"""Contexte de langue et de navigation pour toutes les pages.

Sans ce processeur, les pages qui ne passent pas elles-memes la
langue retombent en francais alors que l'utilisateur a choisi une
autre langue. Ici, la langue memorisee en session par le
middleware est injectee partout, avec les textes d'interface
partages et le fil d'Ariane des pages internes.
"""

from django.urls import reverse

LANGUES_VALIDES = {"fr", "ar", "dar", "en"}

LIBELLES_BREADCRUMB = {
    ("recherche", "page_recherche"): "Recherche",
    ("recherche", "detail_question"): "Reponse verifiee",
    ("recherche", "mes_reponses"): "Mes reponses",
    ("corpus", "page_bibliotheque"): "Bibliotheque",
    ("corpus", "page_modeles"): "Modeles",
    ("corpus", "page_redacteur"): "Redacteur d'actes",
    ("calculateurs", "index"): "Calculateurs",
    ("calculateurs", "delais"): "Calculateur de delais",
    ("calculateurs", "indemnite"): "Calculateur d'indemnite",
    ("parcours", "abonnement"): "Abonnement",
    ("parcours", "page_checklist_mre"): "Checklist MRE",
    ("parcours", "mon_historique"): "Mon historique",
    ("mre", "accueil"): "Parcours MRE",
    ("avocats", "page_avocats"): "Avocats",
    ("dossiers", "page_cockpit_avocat_f3"): "Tableau de bord avocat",
    ("dossiers", "page_depot_f0"): "Depot de document",
    ("dossiers", "page_controleur_citoyen"): "Controleur de document",
    ("communaute", "page_bourse"): "Bourse aux jurisprudences",
    ("paiements", "page_checkout"): "Paiement",
    ("paiements", "page_confirmation"): "Confirmation du paiement",
    ("paiements", "page_echec"): "Paiement non confirme",
    ("alertes", "liste"): "Alertes de delais",
    ("alertes", "nouveau"): "Nouvelle alerte",
    ("tribunal", "accueil"): "Tribunal competent",
    ("tribunal", "liste_tribunaux"): "Tribunaux",
    ("coffre", "accueil"): "Coffre",
}


def _breadcrumb_items(request):
    match = getattr(request, "resolver_match", None)
    if match is None:
        return []
    cle = (match.namespace or "", match.url_name or "")
    if cle == ("parcours", "accueil"):
        return []
    libelle = LIBELLES_BREADCRUMB.get(cle)
    if not libelle:
        return []
    return [
        {"label": "Accueil", "url": reverse("parcours:accueil")},
        {"label": libelle, "url": ""},
    ]


def langue_globale(request):
    langue = request.GET.get("langue") or request.session.get("langue")
    if langue not in LANGUES_VALIDES:
        langue = "fr"
    from communs.textes import textes_interface, textes_recherche

    return {
        "langue": langue,
        "textes": textes_interface(langue),
        "textes_recherche": textes_recherche(langue),
        "breadcrumb_items": _breadcrumb_items(request),
    }
