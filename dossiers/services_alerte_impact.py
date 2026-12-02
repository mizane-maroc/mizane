import datetime
from django.db import IntegrityError, transaction
from django.utils import timezone

from corpus.models import ArticleBO, VeilleBO
from corpus.models_veille import (
    AbonnementDomaineVeille,
    SourceAbonnementVeille,
)
from dossiers.gabarits_alerte_impact import (
    LANGUES_SUPPORTEES,
    construire_libelles_4_langues,
)
from dossiers.models import DossierF8, STATUTS_DOSSIER
from dossiers.models_alertes_impact import (
    AlerteImpactDossier,
    NatureChangementBO,
)

# Statuts exclus (clos ou termines : refuse, expire, libere, etc.)
_STATUTS_CLOS_EXCLUS = {
    "clos",
    "cloture",
    "clôturé",
    "archive",
    "archivé",
    "refuse",
    "refusé",
    "expire",
    "expiré",
    "libere",
    "libéré",
}


class PublicationNonValideeError(Exception):
    """Empeche toute emission avant statut == 'publie' ET
    avis_avocat_recu == True."""


def _statuts_non_clos():
    if isinstance(STATUTS_DOSSIER, dict):
        tous = list(STATUTS_DOSSIER.keys())
    else:
        tous = [
            item[0] if isinstance(item, (tuple, list)) else item
            for item in STATUTS_DOSSIER
        ]
    return [s for s in tous if str(s).lower() not in _STATUTS_CLOS_EXCLUS]


def _normaliser_nature(nature_brute):
    val = (nature_brute or "").strip().lower()
    mapping = {
        "ajoute": NatureChangementBO.AJOUTE,
        "ajouté": NatureChangementBO.AJOUTE,
        "modifie": NatureChangementBO.MODIFIE,
        "modifié": NatureChangementBO.MODIFIE,
        "abroge": NatureChangementBO.ABROGE,
        "abrogé": NatureChangementBO.ABROGE,
    }
    return mapping.get(val, NatureChangementBO.MODIFIE)


def _resoudre_domaine_ligne(ligne):
    if getattr(ligne, "domaine", None) is not None:
        return ligne.domaine
    art_obj = getattr(ligne, "article", None)
    if art_obj is not None and getattr(art_obj, "domaine", None) is not None:
        return art_obj.domaine
    art_num = getattr(ligne, "article_numero", None)
    if art_num:
        art = (
            ArticleBO.objects.filter(article_numero=str(art_num))
            .select_related("domaine")
            .first()
        )
        if art and art.domaine:
            return art.domaine
    raise ValueError(
        "Impossible de determiner le Domaine de la ligne VeilleBO."
    )


def _extraire_article_ligne(ligne):
    art_num = getattr(ligne, "article_numero", None)
    if art_num:
        return str(art_num)
    art_obj = getattr(ligne, "article", None)
    if art_obj is not None:
        return str(
            getattr(art_obj, "article_numero", None)
            or getattr(art_obj, "loi_numero", None)
            or art_obj.pk
        )
    return None


def _extraire_nature_ligne(ligne):
    diff = getattr(ligne, "diff_details", None) or {}
    nature_raw = ""
    if isinstance(diff, dict):
        nature_raw = (
            diff.get("nature")
            or diff.get("type_changement")
            or diff.get("action")
            or ""
        )
    if not nature_raw:
        nature_raw = getattr(ligne, "nature_changement", "") or ""
    if nature_raw:
        return _normaliser_nature(nature_raw)
    return NatureChangementBO.MODIFIE


def _regrouper_lignes_publication(veille_bo):
    """Regroupe les lignes de VeilleBO partageant le meme domaine et
    le meme bo_numero_detecte, avec ancrage sur la premiere ligne du
    groupe. Retourne (ligne_ancrage, domaine, nature, articles)."""
    domaine_cible = _resoudre_domaine_ligne(veille_bo)
    bo_num_cible = getattr(veille_bo, "bo_numero_detecte", None)

    if bo_num_cible:
        candidats = list(
            VeilleBO.objects.filter(
                domaine=domaine_cible,
                bo_numero_detecte=bo_num_cible,
            ).order_by("pk")
        )
    else:
        candidats = [veille_bo]

    if not candidats:
        candidats = [veille_bo]

    # Ancrage explicite sur la premiere ligne du groupe
    ligne_ancrage = candidats[0]
    articles_ordonnes = []
    natures_detectees = []

    for ligne in candidats:
        natures_detectees.append(_extraire_nature_ligne(ligne))
        art = _extraire_article_ligne(ligne)
        if art and art not in articles_ordonnes:
            articles_ordonnes.append(art)

    nature_finale = (
        natures_detectees[0]
        if natures_detectees
        else NatureChangementBO.MODIFIE
    )
    return ligne_ancrage, domaine_cible, nature_finale, articles_ordonnes


def _construire_url_texte_officiel(veille_bo):
    """Construit l'URL officielle via construire_url_bo_pdf a partir de
    veille_bo.bo_numero_detecte et veille_bo.bo_date_source.year."""
    bo_numero = getattr(veille_bo, "bo_numero_detecte", None)
    bo_date_source = getattr(veille_bo, "bo_date_source", None)
    if not bo_numero or bo_date_source is None:
        return ""
    bo_annee = bo_date_source.year
    try:
        from corpus.services_veille import construire_url_bo_pdf

        url = construire_url_bo_pdf(bo_numero, bo_annee=bo_annee)
        return str(url or "")
    except ImportError:
        return ""


def _construire_url_avant_apres(veille_bo):
    """Retourne le lien avant / apres uniquement si une archive
    publiee existe ; sinon chaine vide (le gabarit affiche '-')."""
    if getattr(veille_bo, "archive_publiee", None) or getattr(
        veille_bo, "archive_id", None
    ):
        return ""
    return ""


def _verifier_porte_veille_bo(veille_bo):
    statut = getattr(veille_bo, "statut", None)
    avis_avocat = bool(getattr(veille_bo, "avis_avocat_recu", False))
    return statut == "publie" and avis_avocat


def _dossiers_non_clos_pour_domaine(domaine):
    ids_articles_domaine = set(
        str(pk)
        for pk in ArticleBO.objects.filter(domaine=domaine).values_list(
            "pk", flat=True
        )
    )
    if not ids_articles_domaine:
        return []

    statuts_actifs = _statuts_non_clos()
    qs = DossierF8.objects.select_related("citoyen", "citoyen__utilisateur")
    if statuts_actifs:
        qs = qs.filter(statut__in=statuts_actifs)

    dossiers_concernes = []
    for dossier in qs:
        citoyen = getattr(dossier, "citoyen", None)
        utilisateur = getattr(citoyen, "utilisateur", None)
        if utilisateur is None:
            continue

        textes = getattr(dossier, "textes_applicables", None) or []
        ids_textes = set()
        for item in textes:
            if isinstance(item, dict):
                val = item.get("article_id") or item.get("id")
                if val is not None:
                    ids_textes.add(str(val))
            elif item is not None:
                ids_textes.add(str(item))

        if ids_textes & ids_articles_domaine:
            dossiers_concernes.append((dossier, utilisateur))

    return dossiers_concernes


def basculer_suivi_domaine_veille(
    *, utilisateur, domaine, actif, dossier=None
):
    source = (
        SourceAbonnementVeille.DOSSIER
        if dossier is not None
        else SourceAbonnementVeille.MANUEL
    )
    with transaction.atomic():
        abonnement, cree = AbonnementDomaineVeille.objects.get_or_create(
            utilisateur=utilisateur,
            domaine=domaine,
            defaults={
                "actif": bool(actif),
                "source": source,
                "dossier_origine": dossier,
            },
        )
        if not cree:
            abonnement.actif = bool(actif)
            if dossier is not None and abonnement.dossier_origine is None:
                abonnement.dossier_origine = dossier
            abonnement.save(
                update_fields=["actif", "dossier_origine", "modifie_le"]
            )
    return abonnement


def _journaliser_evenement(*, evenement_valeur, acteur, details):
    """Journalise dans journal.JournalHorodate avec la valeur de la
    constante EVENEMENT_* et le champ acteur (horodatage a la creation)."""
    from journal.models import JournalHorodate

    JournalHorodate.objects.create(
        evenement=evenement_valeur,
        acteur=acteur,
        details=details,
    )


def _envoyer_canaux_sans_celery(
    alerte, *, envoyer_courriel_fn=None, envoyer_sms_fn=None
):
    maintenant = timezone.now()

    from journal.models import JournalHorodate

    if envoyer_courriel_fn is not None:
        envoyer_courriel_fn(alerte)
        alerte.courriel_envoye_le = maintenant
        alerte.save(update_fields=["courriel_envoye_le"])
        _journaliser_evenement(
            evenement_valeur=(
                JournalHorodate.EVENEMENT_ALERTE_IMPACT_COURRIEL_ENVOYE
            ),
            acteur=alerte.utilisateur,
            details={
                "alerte_id": alerte.pk,
                "veille_bo_id": alerte.veille_bo_id,
                "canal": "courriel",
            },
        )

    if alerte.est_critique and envoyer_sms_fn is not None:
        envoyer_sms_fn(alerte)
        alerte.sms_envoye_le = maintenant
        alerte.save(update_fields=["sms_envoye_le"])
        _journaliser_evenement(
            evenement_valeur=(
                JournalHorodate.EVENEMENT_ALERTE_IMPACT_SMS_CRITIQUE_ENVOYE
            ),
            acteur=alerte.utilisateur,
            details={
                "alerte_id": alerte.pk,
                "veille_bo_id": alerte.veille_bo_id,
                "canal": "sms",
                "critique": True,
            },
        )


@transaction.atomic
def emettre_alertes_impact_veille_bo(
    veille_bo,
    *,
    envoyer_courriel_fn=None,
    envoyer_sms_fn=None,
):
    """Emet les alertes d'impact uniquement si veille_bo.statut == 'publie'
    ET veille_bo.avis_avocat_recu is True. Ancrage sur la premiere
    ligne du groupe (domaine, bo_numero_detecte)."""
    if not _verifier_porte_veille_bo(veille_bo):
        raise PublicationNonValideeError(
            "La publication VeilleBO doit avoir statut='publie' et "
            "avis_avocat_recu=True pour emettre des alertes."
        )

    from journal.models import JournalHorodate

    ligne_ancrage, domaine, nature, articles = (
        _regrouper_lignes_publication(veille_bo)
    )
    nom_domaine = (
        getattr(domaine, "nom", None)
        or getattr(domaine, "titre", None)
        or getattr(domaine, "slug", str(domaine.pk))
    )
    url_officiel = _construire_url_texte_officiel(ligne_ancrage)
    url_avant_apres = _construire_url_avant_apres(ligne_ancrage)
    est_critique = bool(
        getattr(ligne_ancrage, "est_critique", False)
        or getattr(veille_bo, "est_critique", False)
    )

    titres_4l, corps_4l = construire_libelles_4_langues(
        nom_domaine=nom_domaine,
        nature_changement=nature,
        articles_touches=articles,
        url_texte_officiel=url_officiel,
        url_avant_apres=url_avant_apres,
    )

    par_utilisateur = {}

    for dossier, utilisateur in _dossiers_non_clos_pour_domaine(domaine):
        entry = par_utilisateur.setdefault(
            utilisateur.pk,
            {
                "utilisateur": utilisateur,
                "dossier": dossier,
                "par_dossier": False,
                "par_suivi": False,
            },
        )
        entry["par_dossier"] = True
        if entry["dossier"] is None:
            entry["dossier"] = dossier

    abonnements_actifs = AbonnementDomaineVeille.objects.filter(
        domaine=domaine, actif=True
    ).select_related("utilisateur", "dossier_origine")

    for abo in abonnements_actifs:
        utilisateur = abo.utilisateur
        entry = par_utilisateur.setdefault(
            utilisateur.pk,
            {
                "utilisateur": utilisateur,
                "dossier": abo.dossier_origine,
                "par_dossier": False,
                "par_suivi": False,
            },
        )
        entry["par_suivi"] = True
        if entry["dossier"] is None and abo.dossier_origine is not None:
            entry["dossier"] = abo.dossier_origine

    alertes_creees = []
    horodatage_creation = timezone.now()

    for uid in sorted(par_utilisateur.keys()):
        info = par_utilisateur[uid]
        utilisateur = info["utilisateur"]
        langue = getattr(utilisateur, "langue_preferee", None) or "fr"
        if langue not in LANGUES_SUPPORTEES:
            langue = "fr"

        try:
            with transaction.atomic():
                alerte = AlerteImpactDossier.objects.create(
                    utilisateur=utilisateur,
                    domaine=domaine,
                    veille_bo=ligne_ancrage,
                    dossier=info["dossier"],
                    declenchee_par_dossier=info["par_dossier"],
                    declenchee_par_suivi=info["par_suivi"],
                    est_critique=est_critique,
                    articles_touches=articles,
                    nature_changement=nature,
                    url_texte_officiel=url_officiel,
                    url_avant_apres=url_avant_apres,
                    langue_affichage=langue,
                    titre_par_langue=titres_4l,
                    corps_par_langue=corps_4l,
                    horodatee_le=horodatage_creation,
                )
        except IntegrityError:
            continue

        _journaliser_evenement(
            evenement_valeur=JournalHorodate.EVENEMENT_ALERTE_IMPACT_CREEE,
            acteur=utilisateur,
            details={
                "alerte_id": alerte.pk,
                "domaine_id": domaine.pk,
                "veille_bo_id": ligne_ancrage.pk,
                "par_dossier": info["par_dossier"],
                "par_suivi": info["par_suivi"],
            },
        )
        _envoyer_canaux_sans_celery(
            alerte,
            envoyer_courriel_fn=envoyer_courriel_fn,
            envoyer_sms_fn=envoyer_sms_fn,
        )
        alertes_creees.append(alerte)

    return alertes_creees
