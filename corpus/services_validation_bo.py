"""Service Lot J2 : validation en plateforme des brouillons de veille BO."""

from django.db import transaction

from corpus.models import VeilleBO
from corpus.services_veille import publier_mise_a_jour_bo
from journal.models import JournalHorodate

STATUTS_EN_ATTENTE_VALIDATION = ("detecte", "brouillon", "verifie")
STATUTS_TERMINAUX_BO = ("publie", "rejete")


def obtenir_profil_validateur_bo(utilisateur):
    """Retourne le profil Avocat si l'utilisateur est un avocat avec
    justificatif_barreau_verifie=True et est_validateur_bo=True,
    sinon None."""
    if utilisateur is None or not getattr(utilisateur, "is_authenticated", False):
        return None
    profil = getattr(utilisateur, "profil_avocat", None)
    if profil is None:
        return None
    if not getattr(profil, "justificatif_barreau_verifie", False):
        return None
    if not getattr(profil, "est_validateur_bo", False):
        return None
    return profil


def _nature_veille(veille):
    diff = veille.diff_details or {}
    return diff.get("nature") or veille.nature_changement or ""


def _loi_numero_veille(veille):
    if veille.loi_numero:
        return veille.loi_numero
    if veille.article is not None:
        return veille.article.loi_numero
    return ""


def _article_numero_veille(veille):
    if veille.article_numero:
        return veille.article_numero
    if veille.article is not None:
        return veille.article.article_numero
    return ""


def lister_brouillons_a_valider(utilisateur):
    """Liste les brouillons BO en attente (detecte, brouillon, verifie),
    recents d'abord, pour un avocat validateur BO verifie."""
    if obtenir_profil_validateur_bo(utilisateur) is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats validateurs BO "
            "dont le barreau est verifie.",
            "brouillons": [],
        }

    veilles = (
        VeilleBO.objects.select_related("domaine", "article")
        .filter(statut__in=STATUTS_EN_ATTENTE_VALIDATION)
        .order_by("-date_detection", "-id")
    )

    brouillons = []
    for veille in veilles:
        brouillons.append(
            {
                "id": veille.id,
                "loi_numero": _loi_numero_veille(veille),
                "article_numero": _article_numero_veille(veille),
                "bo_numero_detecte": veille.bo_numero_detecte,
                "nature": _nature_veille(veille),
                "domaine": veille.domaine,
                "date_detection": veille.date_detection,
                "statut": veille.statut,
            }
        )

    return {
        "statut": "OK",
        "brouillons": brouillons,
    }


def valider_brouillon_bo(veille, utilisateur):
    """Valide un brouillon BO en plateforme et declenche la publication
    immediate via le moteur existant."""
    if obtenir_profil_validateur_bo(utilisateur) is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats validateurs BO "
            "dont le barreau est verifie.",
        }

    if veille.statut in STATUTS_TERMINAUX_BO:
        return {
            "statut": "REFUSE",
            "message": f"Cette veille est deja au statut {veille.statut}.",
        }

    nature = _nature_veille(veille)

    with transaction.atomic():
        veille.verificateur = utilisateur
        veille.avis_avocat_recu = True
        veille.save(
            update_fields=[
                "verificateur",
                "avis_avocat_recu",
                "modifie_le",
            ]
        )

        resultat = publier_mise_a_jour_bo(
            veille=veille,
            admin_user=None,
            confirmation_humaine=True,
            validateur_bo=utilisateur,
        )

        JournalHorodate.objects.create(
            evenement=JournalHorodate.EVENEMENT_VALIDATION_BO_PLATEFORME,
            acteur=utilisateur,
            details={
                "veille_id": veille.id,
                "decision": "validee",
                "nature": nature,
            },
            article=veille.article,
        )

    return resultat


def refuser_brouillon_bo(veille, utilisateur, motif):
    """Refuse un brouillon BO en plateforme sans publier ni modifier
    l'article."""
    if obtenir_profil_validateur_bo(utilisateur) is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats validateurs BO "
            "dont le barreau est verifie.",
        }

    motif_nettoye = (motif or "").strip()
    if not motif_nettoye:
        return {
            "statut": "ERREUR",
            "message": "Un motif de refus est obligatoire.",
        }

    if veille.statut in STATUTS_TERMINAUX_BO:
        return {
            "statut": "REFUSE",
            "message": f"Cette veille est deja au statut {veille.statut}.",
        }

    with transaction.atomic():
        veille.statut = "rejete"
        veille.verificateur = utilisateur
        veille.save(update_fields=["statut", "verificateur", "modifie_le"])

        JournalHorodate.objects.create(
            evenement=JournalHorodate.EVENEMENT_VALIDATION_BO_PLATEFORME,
            acteur=utilisateur,
            details={
                "veille_id": veille.id,
                "decision": "refusee",
                "motif": motif_nettoye,
            },
            article=veille.article,
        )

    return {
        "statut": "REFUSEE",
        "veille_id": veille.id,
        "motif": motif_nettoye,
    }
