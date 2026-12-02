"""Services Boite a Idees (Lot 6, sections 4.14.1 et 4.14.2).

Adapte a nos modeles communaute.Idee et communaute.Vote (pas de
doublon) et a nos roles (citoyen / avocat / admin, voir
communs.constantes). Privee par defaut, jamais publiee sans
validation de l'admin. Un seul vote par compte et par idee.
"""
import subprocess
import tempfile

from django.db import transaction
from django.utils import timezone

from communs.constantes import ROLE_ADMIN, ROLE_AVOCAT
from communaute.constantes import (
    SEUIL_EXAMEN_IDEE,
    SEUIL_PRIORITE_IDEE,
    VOTES_ACTIFS_MAX_PAR_COMPTE,
)
from communaute.models import Idee, Vote
from journal.models import JournalHorodate, Notification

DUREE_MAX_NOTE_VOCALE = 30
TAILLE_MAX_NOTE_VOCALE = 1 * 1024 * 1024
EXTENSIONS_AUDIO_ACCEPTEES = (".mp3", ".m4a", ".ogg", ".opus", ".wav", ".webm")


def _duree_reelle_audio(chemin):
    """Duree reelle d'un fichier audio en secondes, via ffprobe.

    Renvoie None si ffprobe est absent ou si le fichier est
    illisible : l'appelant se rabat alors sur la duree declaree
    et sur le plafond de taille.
    """
    try:
        resultat = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(chemin),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if resultat.returncode != 0:
        return None
    try:
        return float(resultat.stdout.strip())
    except ValueError:
        return None


def _mesurer_duree_fichier(fichier_audio):
    """Mesure la duree reelle d'un fichier televerse.

    Ecrit une copie temporaire pour ffprobe, puis la supprime.
    Renvoie la duree en secondes, ou None si elle n'a pas pu etre
    mesuree.
    """
    suffixe = ""
    nom = getattr(fichier_audio, "name", "") or ""
    for extension in EXTENSIONS_AUDIO_ACCEPTEES:
        if nom.lower().endswith(extension):
            suffixe = extension
            break
    with tempfile.NamedTemporaryFile(
        suffix=suffixe, delete=False
    ) as copie:
        for morceau in fichier_audio.chunks():
            copie.write(morceau)
        chemin = copie.name
    try:
        return _duree_reelle_audio(chemin)
    finally:
        import os

        try:
            os.unlink(chemin)
        except OSError:
            pass
        try:
            fichier_audio.seek(0)
        except (AttributeError, OSError, ValueError):
            pass


def _mur_de(utilisateur):
    """Mur de l'utilisateur selon son role : avocats ou citoyens."""
    if utilisateur.role == ROLE_AVOCAT:
        return Idee.MUR_AVOCATS
    return Idee.MUR_CITOYENS


def soumettre_idee(
    utilisateur,
    categorie,
    domaine,
    description_texte="",
    fichier_audio=None,
    duree_audio_secondes=0,
):
    """Soumet une idee. Privee par defaut, jamais publiee
    automatiquement (critere 4.14.1)."""
    description = (description_texte or "").strip()
    if len(description) > 300:
        return {
            "statut": "ERREUR",
            "message": "La description ne doit pas depasser 300 caracteres.",
        }

    duree_mesuree = None
    if fichier_audio is not None:
        if fichier_audio.size > TAILLE_MAX_NOTE_VOCALE:
            return {
                "statut": "ERREUR",
                "message": "La note vocale est trop lourde (1 Mo maximum).",
            }
        duree_mesuree = _mesurer_duree_fichier(fichier_audio)
        if duree_mesuree is not None and duree_mesuree > DUREE_MAX_NOTE_VOCALE:
            return {
                "statut": "ERREUR",
                "message": "La note vocale en darija ne doit pas depasser "
                "30 secondes.",
            }
        if duree_mesuree is None and duree_audio_secondes > DUREE_MAX_NOTE_VOCALE:
            return {
                "statut": "ERREUR",
                "message": "La note vocale en darija ne doit pas depasser "
                "30 secondes.",
            }

    if not description and fichier_audio is None:
        return {
            "statut": "ERREUR",
            "message": "Veuillez saisir un texte court ou enregistrer "
            "une note vocale.",
        }

    if categorie not in dict(Idee.CATEGORIES):
        return {"statut": "ERREUR", "message": "Categorie inconnue."}

    duree = (
        int(round(duree_mesuree))
        if duree_mesuree is not None
        else int(duree_audio_secondes or 0)
    )
    idee = Idee.objects.create(
        auteur=utilisateur,
        mur=_mur_de(utilisateur),
        categorie=categorie,
        domaine=domaine,
        texte_original=description,
        note_vocale=fichier_audio,
        duree_audio_secondes=duree,
        statut=Idee.STATUT_PRIVEE,
    )
    return {
        "statut": "RECUE",
        "idee_id": idee.pk,
        "est_publique": False,
    }


@transaction.atomic
def moderer_et_publier_idee(idee, admin_user, titre_court):
    """Publie une idee sur le mur, anonymisee (titre court ecrit
    par l'admin, jamais le nom de l'auteur). Notifie l'auteur et
    les votants (critere 4.14.2)."""
    if admin_user.role != ROLE_ADMIN:
        return {
            "statut": "REFUSE",
            "message": "Action reservee a l'administrateur.",
        }
    titre = (titre_court or "").strip()
    if not titre:
        return {
            "statut": "ERREUR",
            "message": "Le titre court public est obligatoire pour "
            "publier une idee.",
        }

    idee.titre_court = titre
    idee.statut = Idee.STATUT_PUBLIEE
    idee.date_validation = timezone.now()
    idee.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_VALIDATION_IDEE,
        acteur=admin_user,
        details={
            "idee_id": idee.pk,
            "mur": idee.mur,
            "titre_public": idee.titre_court,
        },
        idee=idee,
    )

    Notification.objects.create(
        utilisateur=idee.auteur,
        type_notification=Notification.TYPE_IDEE_PUBLIEE,
        canal=Notification.CANAL_APPLICATION,
        contenu=(
            "Ton idee « " + idee.titre_court + " » a ete publiee "
            "sur le mur."
        ),
    )
    votants = (
        Vote.objects.filter(idee=idee)
        .exclude(votant_id=idee.auteur_id)
        .values_list("votant", flat=True)
        .distinct()
    )
    for votant_id in votants:
        Notification.objects.create(
            utilisateur_id=votant_id,
            type_notification=Notification.TYPE_IDEE_PUBLIEE,
            canal=Notification.CANAL_APPLICATION,
            contenu=(
                "Une idee que tu as soutenue a ete publiee : « "
                + idee.titre_court
                + " »."
            ),
        )

    return {"statut": "PUBLIEE", "idee_id": idee.pk}


@transaction.atomic
def refuser_idee(idee, admin_user, motif):
    """Refuse une idee : elle reste privee, avec un motif."""
    if admin_user.role != ROLE_ADMIN:
        return {
            "statut": "REFUSE",
            "message": "Action reservee a l'administrateur.",
        }
    idee.statut = Idee.STATUT_REFUSEE
    idee.motif_refus = (motif or "").strip()
    idee.save()
    return {"statut": "REFUSEE", "idee_id": idee.pk}


@transaction.atomic
def voter_pour_idee(idee, votant):
    """Vote +1, unique par compte et par idee, sur le mur du
    votant seulement (critere 4.14.2).

    Point 16 fige le 20 novembre 2026 : chaque compte dispose
    de 10 votes actifs au maximum (sur des idees publiees) ;
    a 15 votes une idee passe en examen officiel, a 50 elle
    devient prioritaire."""
    if idee.statut != Idee.STATUT_PUBLIEE:
        return {
            "statut": "ERREUR",
            "message": "Cette idee n'est pas ouverte au vote public.",
        }
    if _mur_de(votant) != idee.mur:
        return {
            "statut": "REFUSE",
            "message": "Le vote se fait sur ton mur seulement.",
        }

    deja_vote = Vote.objects.filter(idee=idee, votant=votant).exists()
    if not deja_vote:
        votes_actifs = Vote.objects.filter(
            votant=votant, idee__statut=Idee.STATUT_PUBLIEE
        ).count()
        if votes_actifs >= VOTES_ACTIFS_MAX_PAR_COMPTE:
            return {
                "statut": "REFUSE",
                "message": (
                    f"Limite atteinte : {VOTES_ACTIFS_MAX_PAR_COMPTE} "
                    "votes actifs au maximum par compte. Un vote se "
                    "libere quand une idee que tu as soutenue sort "
                    "du mur public."
                ),
                "compteur_votes": idee.nombre_votes,
            }

    _, cree = Vote.objects.get_or_create(idee=idee, votant=votant)
    idee.refresh_from_db()
    if not cree:
        return {
            "statut": "DEJA_VOTE",
            "compteur_votes": idee.nombre_votes,
        }

    return {
        "statut": "VOTE_ENREGISTRE",
        "compteur_votes": idee.nombre_votes,
        "seuil_examen_atteint": idee.nombre_votes >= SEUIL_EXAMEN_IDEE,
        "prioritaire": idee.nombre_votes >= SEUIL_PRIORITE_IDEE,
    }


def idees_a_examiner():
    """File d'examen de la Boite a Idees (point 16) : les idees
    publiees ayant atteint le seuil de 15 votes, triees par
    nombre de votes decroissant ; a 50 votes et plus, l'idee
    est marquee prioritaire."""
    idees = (
        Idee.objects.filter(
            statut=Idee.STATUT_PUBLIEE,
            nombre_votes__gte=SEUIL_EXAMEN_IDEE,
        ).order_by("-nombre_votes", "cree_le")
    )
    return [
        {
            "idee_id": idee.pk,
            "titre_court": idee.titre_court,
            "nombre_votes": idee.nombre_votes,
            "prioritaire": idee.nombre_votes >= SEUIL_PRIORITE_IDEE,
        }
        for idee in idees
    ]


@transaction.atomic
def fusionner_idees(idee_principale, idee_doublon, admin_user):
    """Fusionne un doublon dans l'idee principale : les votes
    uniques sont transferes sans double comptage (critere
    4.14.2)."""
    if admin_user.role != ROLE_ADMIN:
        return {
            "statut": "REFUSE",
            "message": "Action reservee a l'administrateur.",
        }
    if idee_principale.pk == idee_doublon.pk:
        return {
            "statut": "ERREUR",
            "message": "Impossible de fusionner une idee avec elle-meme.",
        }

    for vote in idee_doublon.votes.all():
        Vote.objects.get_or_create(
            idee=idee_principale, votant=vote.votant
        )

    idee_principale.mettre_a_jour_votes()
    idee_doublon.statut = Idee.STATUT_REFUSEE
    idee_doublon.motif_refus = (
        "Fusionnee avec l'idee " + str(idee_principale.pk)
    )
    idee_doublon.save()

    idee_principale.refresh_from_db()
    return {
        "statut": "FUSIONNEE",
        "total_votes": idee_principale.nombre_votes,
    }
