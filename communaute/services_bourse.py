"""Services Bourse aux Jurisprudences et Tactiques (Lot 6,
section 4.14.6).

Adapte a notre modele communaute.NoteBourse (pas de doublon) et a
nos roles (citoyen / avocat / admin). Espace prive reserve aux
avocats verifies (justificatif du barreau verifie). Disclaimer
obligatoire sur chaque note. Moderation legere tracee.
"""
from django.db import transaction
from django.utils import timezone

from communs.constantes import ROLE_ADMIN, ROLE_AVOCAT
from comptes.models import nettoyer_texte_simple
from communaute.constantes import (
    COUT_PUBLICATION_NOTE_BOURSE,
    CREDITS_BOURSE_INCLUS_PAR_PALIER,
    PACK_CREDITS_BOURSE_NOMBRE,
    PACK_CREDITS_BOURSE_PRIX_DH_TTC,
)
from communaute.models import (
    CompteCreditsBourse,
    NoteBourse,
    SignalementNoteBourse,
)
from journal.models import JournalHorodate

DISCLAIMER_BOURSE_OBLIGATOIRE = (
    "Opinion de son auteur, Mizane ne la vérifie pas et ne l'endosse pas."
)

REGLES_GOUVERNANCE_BOURSE = [
    "Mizane heberge les notes des avocats. Mizane n'est pas l'editeur des notes.",
    "Chaque note affiche son auteur, sa date de publication, sa date de mise a jour et son statut de relecture.",
    "Un avocat verifie peut signaler une note inexacte, obsolete, hors sujet ou contenant une donnee sensible.",
    "Apres signalement, la note passe en relecture. L'auteur peut corriger, ou l'administration peut retirer la note.",
    "Aucune mise en avant payante. Les credits servent a publier, jamais a classer plus haut.",
    "Repondre reste gratuit. Le tri reste chronologique.",
]


def _profil_avocat_verifie(utilisateur):
    """Profil Avocat verifie de l'utilisateur, ou None.

    Verifie : role avocat, profil existant, justificatif du
    barreau verifie par le back-office.
    """
    if utilisateur.role != ROLE_AVOCAT:
        return None
    profil = getattr(utilisateur, "profil_avocat", None)
    if profil is None:
        return None
    from django.conf import settings

    if getattr(settings, "MIZANE_ACCES_OUVERT", False):
        return profil
    if not profil.justificatif_barreau_verifie:
        return None
    return profil


def _est_avocat_partenaire_verifie(utilisateur):
    """Vrai si l'utilisateur est un avocat partenaire verifie."""
    return _profil_avocat_verifie(utilisateur) is not None


def _compte_credits_bourse(profil):
    """Compte de credits de l'avocat, cree au besoin, avec
    remise a zero du quota inclus a chaque nouveau mois
    (point 15 fige le 20 novembre 2026)."""
    compte, _ = CompteCreditsBourse.objects.get_or_create(avocat=profil)
    mois_courant = timezone.now().strftime("%Y-%m")
    if compte.inclus_mois != mois_courant:
        compte.inclus_mois = mois_courant
        compte.inclus_utilises = 0
        compte.save(update_fields=["inclus_mois", "inclus_utilises"])
    return compte


def _inclus_restants(compte):
    quota = CREDITS_BOURSE_INCLUS_PAR_PALIER.get(compte.avocat.palier, 0)
    return max(quota - compte.inclus_utilises, 0)


def solde_credits_bourse(utilisateur):
    """Solde de credits Bourse d'un avocat verifie (point 15)."""
    profil = _profil_avocat_verifie(utilisateur)
    if profil is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats partenaires verifies.",
        }
    compte = _compte_credits_bourse(profil)
    inclus = _inclus_restants(compte)
    return {
        "statut": "OK",
        "inclus_restants": inclus,
        "credits_achetes": compte.credits_achetes,
        "total": inclus + compte.credits_achetes,
        "cout_publication": COUT_PUBLICATION_NOTE_BOURSE,
        "inclus_mensuel": CREDITS_BOURSE_INCLUS_PAR_PALIER.get(
            profil.palier, 0
        ),
    }


def crediter_pack_credits_bourse(utilisateur, nombre_packs=1):
    """Credite un ou plusieurs packs de credits Bourse (50
    credits, 99 DH TTC le pack, point 15). Le paiement passe par
    les rails de l'app paiements ; cette fonction enregistre le
    credit une fois le paiement confirme."""
    profil = _profil_avocat_verifie(utilisateur)
    if profil is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats partenaires verifies.",
        }
    if not isinstance(nombre_packs, int) or nombre_packs < 1:
        return {
            "statut": "ERREUR",
            "message": "Le nombre de packs doit etre un entier positif.",
        }
    compte = _compte_credits_bourse(profil)
    ajout = PACK_CREDITS_BOURSE_NOMBRE * nombre_packs
    compte.credits_achetes += ajout
    compte.save(update_fields=["credits_achetes"])
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_CREDITS_BOURSE,
        acteur=utilisateur,
        details={
            "type": "achat_pack",
            "packs": nombre_packs,
            "credits": ajout,
            "prix_dh_ttc": PACK_CREDITS_BOURSE_PRIX_DH_TTC * nombre_packs,
        },
    )
    return {
        "statut": "CREDITE",
        "credits_ajoutes": ajout,
        "credits_achetes": compte.credits_achetes,
        "total": _inclus_restants(compte) + compte.credits_achetes,
    }


@transaction.atomic
def publier_note_bourse(
    auteur, domaine, article_bo, juridiction, titre, contenu
):
    """Cree une note dans l'espace prive des avocats partenaires
    verifies. Tout avocat verifie peut contribuer ; le palier
    fixe son quota mensuel de credits inclus. La publication
    coute 5 credits (point 15 fige le 20 novembre 2026), debites
    d'abord sur les inclus du mois, puis sur les credits
    achetes."""
    profil = _profil_avocat_verifie(auteur)
    if profil is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats partenaires verifies.",
        }

    if not (titre or "").strip() or not (contenu or "").strip():
        return {
            "statut": "ERREUR",
            "message": "Le titre et le contenu sont obligatoires.",
        }

    compte = _compte_credits_bourse(profil)
    inclus = _inclus_restants(compte)
    total = inclus + compte.credits_achetes
    if total < COUT_PUBLICATION_NOTE_BOURSE:
        return {
            "statut": "REFUSE",
            "message": (
                "Credits Bourse insuffisants : publier une note coute "
                f"{COUT_PUBLICATION_NOTE_BOURSE} credits et ton solde "
                f"est de {total}. Recharge avec un pack de "
                f"{PACK_CREDITS_BOURSE_NOMBRE} credits "
                f"({PACK_CREDITS_BOURSE_PRIX_DH_TTC} DH) ou attends le "
                "renouvellement mensuel de tes credits inclus."
            ),
            "credits_restants": total,
        }
    pris_inclus = min(inclus, COUT_PUBLICATION_NOTE_BOURSE)
    pris_achetes = COUT_PUBLICATION_NOTE_BOURSE - pris_inclus
    compte.inclus_utilises += pris_inclus
    compte.credits_achetes -= pris_achetes
    compte.save(update_fields=["inclus_utilises", "credits_achetes"])

    note = NoteBourse.objects.create(
        avocat=profil,
        domaine=domaine,
        article_bo=article_bo,
        juridiction=(juridiction or "").strip(),
        titre=titre.strip(),
        contenu=contenu.strip(),
        statut=NoteBourse.STATUT_PUBLIE,
        date_publication=timezone.now(),
        statut_relecture=NoteBourse.RELECTURE_NON_RELUE,
        date_mise_a_jour_contenu=timezone.now(),
    )

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_PUBLICATION_NOTE_BOURSE,
        acteur=auteur,
        details={
            "note_id": note.pk,
            "article_bo": article_bo.pk if article_bo else None,
        },
    )
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_CREDITS_BOURSE,
        acteur=auteur,
        details={
            "type": "publication",
            "note_id": note.pk,
            "credits": -COUT_PUBLICATION_NOTE_BOURSE,
            "pris_inclus": pris_inclus,
            "pris_achetes": pris_achetes,
        },
    )

    return {
        "statut": "PUBLIEE",
        "message": (
            "Note publiée. Elle apparaît dans la liste ci-dessous. "
            f"Crédits restants : {total - COUT_PUBLICATION_NOTE_BOURSE}."
        ),
        "note_id": note.pk,
        "disclaimer": DISCLAIMER_BOURSE_OBLIGATOIRE,
        "credits_restants": total - COUT_PUBLICATION_NOTE_BOURSE,
    }


def lister_notes_bourse_espace_prive(demandeur, domaine_id=None):
    """Retourne les notes de la Bourse uniquement aux avocats
    verifies, avec le disclaimer obligatoire sur chaque note.
    L'attribution a l'auteur (nom complet et barreau) n'est
    visible que dans cet espace prive."""
    if not _est_avocat_partenaire_verifie(demandeur):
        return {
            "statut": "REFUSE",
            "message": "Espace prive strictement reserve aux avocats "
            "partenaires verifies.",
        }

    notes = (
        NoteBourse.objects.select_related(
            "avocat__utilisateur", "domaine", "article_bo"
        )
        .filter(
            statut=NoteBourse.STATUT_PUBLIE,
            est_masquee_moderation=False,
        )
        .order_by("-date_publication", "-cree_le")
    )
    if domaine_id is not None:
        notes = notes.filter(domaine_id=domaine_id)

    notes_formatees = []
    for note in notes:
        article = ""
        if note.article_bo is not None:
            article = (
                "Loi "
                + note.article_bo.loi_numero
                + ", art. "
                + note.article_bo.article_numero
                + " (BO "
                + (note.article_bo.bo_numero or "")
                + ")"
            )
        notes_formatees.append(
            {
                "id": note.pk,
                "titre": note.titre,
                "juridiction": note.juridiction,
                "domaine": note.domaine.nom if note.domaine else "",
                "article_bo": article,
                "contenu": note.contenu,
                "auteur_visible_membres_uniquement": (
                    "Maître "
                    + nettoyer_texte_simple(note.avocat.nom_complet)
                    + " (Barreau de "
                    + nettoyer_texte_simple(note.avocat.barreau)
                    + ")"
                ),
                "disclaimer": DISCLAIMER_BOURSE_OBLIGATOIRE,
                "date_publication": (
                    note.date_publication.isoformat()
                    if note.date_publication
                    else note.cree_le.isoformat()
                ),
                "date_mise_a_jour": (
                    note.date_mise_a_jour_contenu.isoformat()
                    if note.date_mise_a_jour_contenu
                    else note.modifie_le.isoformat()
                ),
                "statut_relecture": note.statut_relecture,
                "statut_relecture_libelle": note.get_statut_relecture_display(),
                "date_relecture": (
                    note.date_relecture.isoformat()
                    if note.date_relecture
                    else None
                ),
                "signalements_ouverts": note.signalements.filter(
                    statut=SignalementNoteBourse.STATUT_OUVERT
                ).count(),
            }
        )

    return {
        "statut": "OK",
        "total": len(notes_formatees),
        "disclaimer_global": DISCLAIMER_BOURSE_OBLIGATOIRE,
        "regles_gouvernance": REGLES_GOUVERNANCE_BOURSE,
        "notes": notes_formatees,
    }


def signaler_note_bourse(utilisateur, note, motif, detail=""):
    """Signalement par un avocat verifie. La note passe en relecture."""
    profil = _profil_avocat_verifie(utilisateur)
    if profil is None:
        return {
            "statut": "REFUSE",
            "message": "Acces reserve aux avocats partenaires verifies.",
        }
    if note.statut != NoteBourse.STATUT_PUBLIE or note.est_masquee_moderation:
        return {"statut": "REFUSE", "message": "Note non visible."}
    motifs_valides = {code for code, _ in SignalementNoteBourse.MOTIFS}
    motif = motif if motif in motifs_valides else SignalementNoteBourse.MOTIF_AUTRE
    signalement = SignalementNoteBourse.objects.create(
        note=note,
        avocat_rapporteur=profil,
        motif=motif,
        detail=(detail or "").strip(),
    )
    note.statut_relecture = NoteBourse.RELECTURE_EN_RELECTURE
    note.save(update_fields=["statut_relecture", "modifie_le"])
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_MODERATION_NOTE_BOURSE,
        acteur=utilisateur,
        details={
            "type": "signalement",
            "note_id": note.pk,
            "signalement_id": signalement.pk,
            "motif": motif,
        },
    )
    return {
        "statut": "SIGNALE",
        "message": "Signalement enregistre. La note passe en relecture.",
        "signalement_id": signalement.pk,
    }


def corriger_note_bourse(utilisateur, note, titre, contenu):
    """Correction par l'auteur apres signalement ou relecture."""
    profil = _profil_avocat_verifie(utilisateur)
    if profil is None or note.avocat_id != profil.pk:
        return {"statut": "REFUSE", "message": "Correction reservee a l'auteur."}
    if not (titre or "").strip() or not (contenu or "").strip():
        return {"statut": "ERREUR", "message": "Le titre et le contenu sont obligatoires."}
    note.titre = titre.strip()
    note.contenu = contenu.strip()
    note.statut = NoteBourse.STATUT_PUBLIE
    note.statut_relecture = NoteBourse.RELECTURE_EN_RELECTURE
    note.date_mise_a_jour_contenu = timezone.now()
    note.date_retrait = None
    note.motif_retrait = ""
    note.save()
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_PUBLICATION_NOTE_BOURSE,
        acteur=utilisateur,
        details={"type": "correction", "note_id": note.pk},
    )
    return {
        "statut": "CORRIGEE",
        "message": "Note corrigee. Elle reste en relecture.",
        "note_id": note.pk,
    }


def retirer_note_bourse(note, admin_user, motif=""):
    """Retrait apres signalement ou controle. La note sort de la liste."""
    if admin_user.role != ROLE_ADMIN:
        return {"statut": "REFUSE", "message": "Action reservee a l'administrateur."}
    note.statut = NoteBourse.STATUT_RETIRE
    note.statut_relecture = NoteBourse.RELECTURE_A_CORRIGER
    note.date_retrait = timezone.now()
    note.motif_retrait = (motif or "").strip()
    note.save()
    note.signalements.filter(statut=SignalementNoteBourse.STATUT_OUVERT).update(
        statut=SignalementNoteBourse.STATUT_TRAITE,
        date_traitement=timezone.now(),
    )
    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_MODERATION_NOTE_BOURSE,
        acteur=admin_user,
        details={"type": "retrait", "note_id": note.pk, "motif": note.motif_retrait},
    )
    return {"statut": "RETIREE", "message": "Note retiree de la Bourse."}


def marquer_note_relue(note, admin_user):
    """Cloture de relecture par l'administration, sans mise en avant."""
    if admin_user.role != ROLE_ADMIN:
        return {"statut": "REFUSE", "message": "Action reservee a l'administrateur."}
    note.statut_relecture = NoteBourse.RELECTURE_RELUE
    note.date_relecture = timezone.now()
    note.save(update_fields=["statut_relecture", "date_relecture", "modifie_le"])
    note.signalements.filter(statut=SignalementNoteBourse.STATUT_OUVERT).update(
        statut=SignalementNoteBourse.STATUT_TRAITE,
        date_traitement=timezone.now(),
    )
    return {"statut": "RELUE", "message": "Relecture cloturee."}


def moderer_note_bourse(note, admin_user, masquer, motif=""):
    """Moderation legere tracee (secrets clients, insultes,
    hors-sujet). La trace est dans le modele (masquee, motif,
    date) et au journal horodate."""
    if admin_user.role != ROLE_ADMIN:
        return {
            "statut": "REFUSE",
            "message": "Action reservee a l'administrateur.",
        }

    note.est_masquee_moderation = bool(masquer)
    note.motif_moderation = (motif or "").strip()
    note.date_moderation = timezone.now()
    note.save()

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_MODERATION_NOTE_BOURSE,
        acteur=admin_user,
        details={
            "note_id": note.pk,
            "masquee": bool(masquer),
            "motif": note.motif_moderation,
        },
    )
    return {
        "statut": "MODERE",
        "note_id": note.pk,
        "masquee": bool(masquer),
    }
