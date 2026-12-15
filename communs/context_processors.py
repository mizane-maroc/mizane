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
    ("recherche", "detail_question"): "Réponse vérifiée",
    ("recherche", "mes_reponses"): "Mes réponses",
    ("corpus", "page_bibliotheque"): "Bibliothèque",
    ("corpus", "page_modeles"): "Modèles",
    ("corpus", "page_redacteur"): "Rédacteur d'actes",
    ("calculateurs", "index"): "Calculateurs",
    ("calculateurs", "delais"): "Calculateur de délais",
    ("calculateurs", "indemnite"): "Calculateur d'indemnité",
    ("parcours", "abonnement"): "Abonnement",
    ("parcours", "page_checklist_mre"): "Checklist MRE",
    ("parcours", "mon_historique"): "Mon historique",
    ("mre", "accueil"): "Parcours MRE",
    ("avocats", "page_avocats"): "Avocats",
    ("dossiers", "page_cockpit_avocat_f3"): "Tableau de bord avocat",
    ("dossiers", "page_agenda"): "Mon agenda",
    ("dossiers", "page_conversations"): "Mes conversations",
    ("dossiers", "page_conversation"): "Conversation",
    ("dossiers", "page_mes_rendez_vous"): "Mes rendez-vous",
    ("dossiers", "page_depot_f0"): "Dépôt de document",
    ("dossiers", "page_controleur_citoyen"): "Contrôleur de document",
    ("communaute", "page_bourse"): "Bourse aux jurisprudences",
    ("paiements", "page_checkout"): "Paiement",
    ("paiements", "page_confirmation"): "Confirmation du paiement",
    ("paiements", "page_echec"): "Paiement non confirmé",
    ("alertes", "liste"): "Alertes de délais",
    ("alertes", "nouveau"): "Nouvelle alerte",
    ("tribunal", "accueil"): "Tribunal compétent",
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
    from communs.constantes import LANGUES_CHAMP_DATE
    from communs.textes import textes_interface, textes_recherche

    messages_non_lus = 0
    utilisateur = getattr(request, "user", None)
    if utilisateur is not None and getattr(
        utilisateur, "is_authenticated", False
    ):
        try:
            from dossiers.services_messagerie import (
                nombre_messages_non_lus,
            )

            messages_non_lus = nombre_messages_non_lus(utilisateur)
        except Exception:
            messages_non_lus = 0
    return {
        "messages_non_lus": messages_non_lus,
        "langue": langue,
        # Lot 1 (2026-12-07) : langue a poser sur les champs de
        # saisie de date, pour que le navigateur affiche la date
        # dans la langue du site (jj/mm/aaaa en francais) au lieu
        # de son propre format (mm/dd/yyyy). La darija utilise
        # l'arabe, comme pour le reste de l'interface.
        "lang_champ_date": LANGUES_CHAMP_DATE.get(langue, "fr-FR"),
        "textes": textes_interface(langue),
        "textes_recherche": textes_recherche(langue),
        "breadcrumb_items": _breadcrumb_items(request),
    }
