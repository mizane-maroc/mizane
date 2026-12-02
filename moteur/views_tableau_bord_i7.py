"""Vue admin du tableau de bord de demande juridique G3 (lot I, I7)."""

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_GET

from communs.constantes import LANGUES, LANGUE_FR, ROLE_ADMIN
from moteur.services_tableau_bord_g3 import construire_tableau_bord_demande_g3


def _texte_ui_i7():
    """Libelles simples en francais pour la page admin du tableau de bord G3."""
    return {
        "titre": "Tableau de bord demande juridique (G3)",
        "mes_reponses": "Mes reponses",
        "langue": "Langue",
    }


def _nettoyer_dossiers_sans_donnee_personnelle(dossiers_non_acceptes):
    """Conserve uniquement les agregats/metadonnees non nominatives des dossiers F8."""
    propres = []
    for item in dossiers_non_acceptes or []:
        propres.append(
            {
                "dossier_id": item.get("dossier_id"),
                "ville": item.get("ville"),
                "specialite": item.get("specialite"),
                "statut": item.get("statut"),
                "date_limite_acceptation": item.get("date_limite_acceptation"),
                "compteur_expire": item.get("compteur_expire"),
            }
        )
    return propres


@require_GET
def page_admin_tableau_bord_g3(request):
    """Page admin du tableau de bord G3 : acces administrateur uniquement, agregats sans donnees personnelles."""
    langue = (request.GET.get("langue") or LANGUE_FR).strip()
    if langue not in {code for code, _ in LANGUES}:
        langue = LANGUE_FR

    avertissement = (
        getattr(settings, "MIZANE_AVERTISSEMENT", {}).get(langue)
        or getattr(settings, "MIZANE_AVERTISSEMENT", {}).get("fr")
        or "Information juridique generale, ne remplace pas la consultation d'un avocat."
    )

    if not getattr(request.user, "is_authenticated", False):
        return render(
            request,
            "moteur/tableau_bord_g3_admin.html",
            {
                "t": _texte_ui_i7(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": "Connexion administrateur requise.",
                "tableau_bord": None,
            },
            status=401,
        )

    if getattr(request.user, "role", None) != ROLE_ADMIN:
        return render(
            request,
            "moteur/tableau_bord_g3_admin.html",
            {
                "t": _texte_ui_i7(),
                "langue": langue,
                "langues": LANGUES,
                "avertissement": avertissement,
                "erreur_acces": "Acces reserve aux administrateurs.",
                "tableau_bord": None,
            },
            status=403,
        )

    brut = construire_tableau_bord_demande_g3(executer_compteurs_f8=False)
    tableau_bord = {
        "recherches_sans_compte": brut.get("recherches_sans_compte", 0),
        "par_ville": brut.get("par_ville", {}),
        "par_domaine": brut.get("par_domaine", {}),
        "dossiers_f8_non_acceptes": _nettoyer_dossiers_sans_donnee_personnelle(
            brut.get("dossiers_f8_non_acceptes", [])
        ),
        "total_dossiers_non_acceptes": len(brut.get("dossiers_f8_non_acceptes", [])),
    }

    return render(
        request,
        "moteur/tableau_bord_g3_admin.html",
        {
            "t": _texte_ui_i7(),
            "langue": langue,
            "langues": LANGUES,
            "avertissement": avertissement,
            "erreur_acces": None,
            "tableau_bord": tableau_bord,
        },
    )
