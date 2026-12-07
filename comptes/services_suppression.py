"""Suppression et anonymisation d'un compte (loi 09-08 / CNDP).

Fonction : supprimer_compte(utilisateur, acteur=None).

Regles appliquees :
- Droit a la suppression (loi 09-08) : toutes les donnees
  personnelles du compte sont supprimees ou anonymisees. Les
  fichiers televerses (pieces, notes vocales, en-tete de cabinet)
  sont effaces du stockage, pas seulement leurs lignes en base.
- Conservation legale : les lignes du journal horodate sont
  conservees telles quelles (preuve F8 art. 143 et paiements ;
  journal en lecture seule, voir journal/models.py). Les
  paiements et abonnements sont conserves comme traces
  comptables, anonymises (code especes efface, abonnement
  annule) : la ligne ne permet plus d'identifier personne une
  fois le compte anonymise.
- Dossiers : les dossiers F8 du citoyen sont supprimes avec son
  profil. Un dossier recu par un avocat supprime n'est pas
  supprime : il appartient au citoyen, l'avocat en est seulement
  detache (avocat mis a nul), pour que le citoyen garde son
  dossier. Les actes et alertes de l'avocat supprime sont
  supprimes (ils contiennent des donnees de clients).
- Sessions et jetons : toutes les sessions suivies sont
  revoquees, les sessions Django sont effacees, les jetons API
  sont revoques. Un compte supprime ne peut plus se connecter
  nulle part.
- Anonymisation du compte : courriel remplace par une adresse
  anonymisee unique, telephone efface, nom et prenom effaces,
  mot de passe inutilisable, compte inactif, secret de double
  authentification efface. Le champ username de Django n'existe
  pas chez nous (identifiant = courriel) : il n'est pas touche
  (defaut B8 du Lot 7 : l'affectation username etait un no-op).
- La suppression elle-meme est journalisee (evenement
  "suppression_compte", a ajouter aux choix EVENEMENTS de
  journal/models.py, voir le rapport d'integration du Lot 7).
  L'acteur est l'admin qui declenche la suppression, ou nul
  quand l'utilisateur supprime son propre compte.

La fonction est idempotente en lecture seule : un compte deja
supprime (inactif) leve ValueError au lieu de tourner deux fois.
"""
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone

from communs.constantes import (
    ABONNEMENT_ACTIF,
    ABONNEMENT_ANNULE,
    ABONNEMENT_EN_ATTENTE,
    LANGUE_FR,
)
from comptes.models import (
    Avocat,
    Citoyen,
    JetonAPI,
    SessionUtilisateur,
)

EVENEMENT_SUPPRESSION_COMPTE = "suppression_compte"


def _supprimer_fichier(champ_fichier):
    """Efface le fichier du stockage, sans toucher a la ligne."""
    if champ_fichier:
        champ_fichier.delete(save=False)


def _supprimer_sessions_django(utilisateur):
    """Efface les sessions Django ouvertes de l'utilisateur.

    Renvoie le nombre de sessions effacees.
    """
    effacees = 0
    for session in Session.objects.all().iterator():
        donnees = session.get_decoded()
        if str(donnees.get("_auth_user_id")) == str(utilisateur.pk):
            session.delete()
            effacees += 1
    return effacees


@transaction.atomic
def supprimer_compte(utilisateur, acteur=None):
    """Supprime et anonymise le compte d'un utilisateur.

    Renvoie un dictionnaire de synthese (elements supprimes,
    elements conserves). Leve ValueError si le compte est deja
    supprime (inactif).
    """
    if not utilisateur.is_active:
        raise ValueError("Ce compte est deja supprime.")

    from communaute.models import Idee, NoteBourse, Vote
    from dossiers.models import (
        Acte,
        AlerteDelai,
        Calcul,
        DossierF8,
        Piece,
    )
    from journal.models import JournalHorodate, Notification
    from paiements.models import Abonnement, BonPrepaye, Paiement
    from parcours.models import Favori, Parcours, VerificationF10

    citoyen = getattr(utilisateur, "profil_citoyen", None)
    avocat = getattr(utilisateur, "profil_avocat", None)

    suppressions = {}

    # 1. Revocation des acces : sessions suivies, sessions Django,
    #    jetons API. Faite en premier pour qu'aucune requete
    #    authentifiee ne puisse plus passer pendant la suppression.
    sessions_actives = SessionUtilisateur.objects.filter(
        utilisateur=utilisateur, active=True
    ).count()
    SessionUtilisateur.revoquer_toutes(utilisateur)
    suppressions["sessions_revoquees"] = sessions_actives
    suppressions["sessions_django_effacees"] = (
        _supprimer_sessions_django(utilisateur)
    )
    suppressions["jetons_api_revoques"] = (
        JetonAPI.objects.filter(utilisateur=utilisateur, revoque=False)
        .update(revoque=True)
    )

    # 2. Detachement des dossiers recus par un avocat supprime :
    #    le dossier appartient au citoyen, il survit sans avocat.
    if avocat is not None:
        suppressions["dossiers_detaches_avocat"] = (
            DossierF8.objects.filter(avocat=avocat).update(avocat=None)
        )
    else:
        suppressions["dossiers_detaches_avocat"] = 0

    # 3. Fichiers a effacer du stockage avant la suppression des
    #    lignes (la suppression en cascade n'efface pas les
    #    fichiers). Pieces du citoyen, notes vocales des idees,
    #    en-tete de cabinet et photo de profil de l'avocat.
    fichiers_effaces = 0
    if citoyen is not None:
        pieces = Piece.objects.filter(
            dossier__citoyen=citoyen
        ) | Piece.objects.filter(coffre__citoyen=citoyen)
        for piece in pieces.distinct():
            if piece.fichier:
                _supprimer_fichier(piece.fichier)
                fichiers_effaces += 1
    for idee in Idee.objects.filter(auteur=utilisateur):
        if idee.note_vocale:
            _supprimer_fichier(idee.note_vocale)
            fichiers_effaces += 1
    if avocat is not None and avocat.en_tete_cabinet:
        _supprimer_fichier(avocat.en_tete_cabinet)
        fichiers_effaces += 1
    if avocat is not None and avocat.photo:
        _supprimer_fichier(avocat.photo)
        fichiers_effaces += 1
    suppressions["fichiers_effaces"] = fichiers_effaces

    # 4. Donnees personnelles liees au compte, supprimees.
    idees_votees = list(
        Vote.objects.filter(votant=utilisateur).values_list(
            "idee_id", flat=True
        )
    )
    suppressions["votes_supprimes"] = Vote.objects.filter(
        votant=utilisateur
    ).delete()[0]
    for idee_id in set(idees_votees):
        idee_survivante = Idee.objects.filter(pk=idee_id).first()
        if idee_survivante is not None:
            idee_survivante.mettre_a_jour_votes()
    suppressions["idees_supprimees"] = Idee.objects.filter(
        auteur=utilisateur
    ).delete()[0]
    suppressions["parcours_supprimes"] = Parcours.objects.filter(
        utilisateur=utilisateur
    ).delete()[0]
    suppressions["favoris_supprimes"] = Favori.objects.filter(
        utilisateur=utilisateur
    ).delete()[0]
    suppressions["verifications_f10_supprimees"] = (
        VerificationF10.objects.filter(utilisateur=utilisateur).delete()[
            0
        ]
    )
    suppressions["calculs_supprimes"] = Calcul.objects.filter(
        utilisateur=utilisateur
    ).delete()[0]
    suppressions["notifications_supprimees"] = (
        Notification.objects.filter(utilisateur=utilisateur).delete()[0]
    )
    if avocat is not None:
        suppressions["notes_bourse_supprimees"] = (
            NoteBourse.objects.filter(avocat=avocat).delete()[0]
        )
        suppressions["actes_supprimes"] = Acte.objects.filter(
            avocat=avocat
        ).delete()[0]
        suppressions["alertes_delai_supprimees"] = (
            AlerteDelai.objects.filter(avocat=avocat).delete()[0]
        )
    else:
        suppressions["notes_bourse_supprimees"] = 0
        suppressions["actes_supprimes"] = 0
        suppressions["alertes_delai_supprimees"] = 0

    # 5. Profils : la suppression en cascade efface les dossiers
    #    F8 du citoyen, son coffre et ses pieces, son passeport,
    #    ainsi que la convention pilote de l'avocat.
    if citoyen is not None:
        suppressions["dossiers_supprimes"] = DossierF8.objects.filter(
            citoyen=citoyen
        ).count()
        citoyen.delete()
    else:
        suppressions["dossiers_supprimes"] = 0
    if avocat is not None:
        avocat.delete()

    # 6. Abonnements et paiements : traces comptables conservees,
    #    anonymisees. Les abonnements actifs ou en attente sont
    #    annules. Le code especes des paiements est efface (il ne
    #    doit plus pouvoir etre utilise). Les lignes ne permettent
    #    plus d'identifier personne une fois le compte anonymise.
    suppressions["abonnements_annules"] = (
        Abonnement.objects.filter(
            utilisateur=utilisateur,
            statut__in=(ABONNEMENT_ACTIF, ABONNEMENT_EN_ATTENTE),
        ).update(statut=ABONNEMENT_ANNULE)
    )
    suppressions["paiements_anonymises"] = (
        Paiement.objects.filter(utilisateur=utilisateur).update(
            code_reference_agent=None, date_expiration_code=None
        )
    )
    suppressions["bons_prepayes_delies"] = (
        BonPrepaye.objects.filter(utilise_par=utilisateur).update(
            utilise_par=None
        )
    )

    # 7. Anonymisation du compte. L'adresse anonymisee reprend
    #    l'identifiant du compte : elle reste unique. Le telephone
    #    passe a nul (champ unique, nullable) pour ne pas bloquer
    #    un futur compte avec le meme numero.
    identifiant = str(utilisateur.pk)
    email_anonymise = (
        f"compte_supprime_{identifiant}@anonymise.mizane.ma"
    )
    utilisateur.email = email_anonymise
    utilisateur.telephone = None
    utilisateur.first_name = ""
    utilisateur.last_name = ""
    utilisateur.langue_preferee = LANGUE_FR
    utilisateur.echecs_connexion = 0
    utilisateur.bloque_jusqu_a = None
    utilisateur.secret_totp_chiffre = ""
    utilisateur.double_auth_activee = False
    utilisateur.is_active = False
    utilisateur.set_unusable_password()
    utilisateur.save()

    # 8. Journalisation de la suppression. Les lignes du journal
    #    horodate anterieures sont conservees telles quelles
    #    (preuve legale F8 et paiements) : seule cette nouvelle
    #    ligne est ajoutee, avec l'identifiant anonymise.
    JournalHorodate.objects.create(
        evenement=EVENEMENT_SUPPRESSION_COMPTE,
        acteur=acteur,
        details={
            "utilisateur_anonymise_id": identifiant,
            "suppressions": suppressions,
            "journaux_legaux_conserves": True,
            "base_legale": "Loi n° 09-08 (droit a la suppression)",
        },
    )

    return {
        "statut": "SUPPRIME",
        "utilisateur_id": utilisateur.pk,
        "email_anonymise": email_anonymise,
        "date_suppression": timezone.now().isoformat(),
        "suppressions": suppressions,
        "conserves": {
            "journal_horodate": True,
            "paiements_traces_comptables": True,
            "abonnements_traces_comptables": True,
        },
    }
