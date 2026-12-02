"""Service deterministe du tableau de bord de la demande juridique reelle par ville et domaine (lot G, G3)."""

from collections import defaultdict

from communs.constantes import DOSSIER_NOUVEAU
from communaute.models import Idee, Vote
from comptes.models import Citoyen
from corpus.models import QuestionVerifiee
from dossiers.models import DossierF8
from dossiers.services_f8 import traiter_compteurs_f8
from moteur.models import HistoriqueRecherche


def _ville_depuis_utilisateur(utilisateur):
    """Deduit la ville du profil Citoyen de l'utilisateur connecte.

    Une recherche sans compte (utilisateur is None) n'a ni utilisateur ni ville.
    """
    if utilisateur is None:
        return None
    profil = getattr(utilisateur, "profil_citoyen", None)
    if profil is None:
        profil = Citoyen.objects.filter(utilisateur=utilisateur).first()
    if profil is None:
        return None
    ville = (getattr(profil, "ville", "") or "").strip()
    return ville or None


def construire_tableau_bord_demande_g3(
    executer_compteurs_f8=False,
    maintenant=None,
):
    """Agrege la demande juridique reelle par ville et par domaine.

    - Lit HistoriqueRecherche : ville deduise du profil Citoyen si connecte,
      None si recherche sans compte ; domaine issu de question_selectionnee.domaine.
    - Lit DossierF8 par ville et specialite, et identifie les dossiers non acceptes
      en attente / expires (optionnellement via traiter_compteurs_f8).
    - Agrege les Idees et Votes par domaine.
    """
    resultats_compteurs_f8 = None
    if executer_compteurs_f8:
        resultats_compteurs_f8 = traiter_compteurs_f8(maintenant=maintenant)

    par_ville = defaultdict(
        lambda: {
            "recherches_total": 0,
            "reponses": 0,
            "listes_proches": 0,
            "je_ne_sais_pas": 0,
            "dossiers_f8_total": 0,
            "dossiers_f8_non_acceptes": 0,
        }
    )
    par_domaine = defaultdict(
        lambda: {
            "domaine_slug": None,
            "domaine_nom": "Non rattache",
            "recherches_selectionnees": 0,
            "idees": 0,
            "votes": 0,
        }
    )

    historiques = (
        HistoriqueRecherche.objects.select_related(
            "utilisateur",
            "utilisateur__profil_citoyen",
            "question_selectionnee",
            "question_selectionnee__domaine",
        )
        .order_by("id")
    )

    recherches_sans_compte = 0
    for hist in historiques:
        ville = _ville_depuis_utilisateur(hist.utilisateur)
        if hist.utilisateur_id is None:
            recherches_sans_compte += 1

        cle_ville = ville if ville else "Sans ville / Sans compte"
        bucket_ville = par_ville[cle_ville]
        bucket_ville["recherches_total"] += 1
        if hist.statut_reponse == "reponse":
            bucket_ville["reponses"] += 1
        elif hist.statut_reponse == "liste_proches":
            bucket_ville["listes_proches"] += 1
        elif hist.statut_reponse == "je_ne_sais_pas":
            bucket_ville["je_ne_sais_pas"] += 1

        domaine = (
            hist.question_selectionnee.domaine
            if isinstance(hist.question_selectionnee, QuestionVerifiee)
            else None
        )
        if domaine is not None:
            bucket_dom = par_domaine[domaine.slug]
            bucket_dom["domaine_slug"] = domaine.slug
            bucket_dom["domaine_nom"] = domaine.nom
            bucket_dom["recherches_selectionnees"] += 1

    dossiers = DossierF8.objects.select_related("citoyen", "specialite").order_by("id")
    dossiers_non_acceptes_liste = []
    for dossier in dossiers:
        ville_d = (dossier.ville or "").strip() or (
            (dossier.citoyen.ville or "").strip() if dossier.citoyen else ""
        ) or "Sans ville"
        bucket_ville = par_ville[ville_d]
        bucket_ville["dossiers_f8_total"] += 1

        non_accepte = dossier.statut == DOSSIER_NOUVEAU
        if non_accepte:
            bucket_ville["dossiers_f8_non_acceptes"] += 1
            dossiers_non_acceptes_liste.append(
                {
                    "dossier_id": dossier.id,
                    "titre": dossier.titre,
                    "ville": ville_d,
                    "specialite": (
                        dossier.specialite.nom if dossier.specialite_id else ""
                    ),
                    "statut": dossier.statut,
                    "date_limite_acceptation": (
                        dossier.date_limite_acceptation.isoformat()
                        if dossier.date_limite_acceptation
                        else None
                    ),
                    "compteur_expire": dossier.compteur_expire,
                }
            )

    for idee in Idee.objects.select_related("domaine").order_by("id"):
        if idee.domaine is not None:
            bucket_dom = par_domaine[idee.domaine.slug]
            bucket_dom["domaine_slug"] = idee.domaine.slug
            bucket_dom["domaine_nom"] = idee.domaine.nom
            bucket_dom["idees"] += 1

    for vote in Vote.objects.select_related("idee", "idee__domaine").order_by("id"):
        domaine_v = vote.idee.domaine if vote.idee is not None else None
        if domaine_v is not None:
            bucket_dom = par_domaine[domaine_v.slug]
            bucket_dom["domaine_slug"] = domaine_v.slug
            bucket_dom["domaine_nom"] = domaine_v.nom
            bucket_dom["votes"] += 1

    return {
        "recherches_sans_compte": recherches_sans_compte,
        "par_ville": dict(sorted(par_ville.items())),
        "par_domaine": dict(sorted(par_domaine.items())),
        "dossiers_f8_non_acceptes": dossiers_non_acceptes_liste,
        "compteurs_f8": resultats_compteurs_f8,
    }
