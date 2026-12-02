"""Services de consultation des nouveautes BO (lot A, A2)."""

from corpus.models import NotificationVeilleBO, VeilleBO

STATUTS_CIBLES_A2 = ("detecte", "en_validation", "publie")

MAP_STATUT_VERS_CIBLE = {
    "detecte": "detecte",
    "brouillon": "en_validation",
    "verifie": "en_validation",
    "publie": "publie",
}

MAP_CIBLE_VERS_DB = {
    "detecte": ["detecte"],
    "en_validation": ["brouillon", "verifie"],
    "publie": ["publie"],
}


def mapper_statut_veille_a2(statut_db):
    """Convertit un statut VeilleBO vers les statuts A2 (detecte, en_validation, publie)."""
    return MAP_STATUT_VERS_CIBLE.get(statut_db or "", "detecte")


def lister_nouveautes_bo(statut_cible=None, domaine_slug=None):
    """Retourne les entrees de veille (nouveaux BO, modifications, abrogations)."""
    qs = (
        VeilleBO.objects.select_related("domaine", "article")
        .exclude(statut="rejete")
        .order_by("-date_detection")
    )

    if statut_cible in MAP_CIBLE_VERS_DB:
        qs = qs.filter(statut__in=MAP_CIBLE_VERS_DB[statut_cible])

    slug = (domaine_slug or "").strip()
    if slug:
        qs = qs.filter(domaine__slug=slug)

    lignes = []
    for veille in qs:
        details = veille.diff_details if isinstance(veille.diff_details, dict) else {}
        nature = details.get("nature") or veille.nature_changement or "MODIFIE"
        statut_a2 = mapper_statut_veille_a2(veille.statut)
        nb_notifications = 0
        if statut_a2 == "publie" and veille.domaine_id:
            nb_notifications = NotificationVeilleBO.objects.filter(
                domaine_id=veille.domaine_id
            ).count()

        lignes.append(
            {
                "id": veille.id,
                "bo_numero": veille.bo_numero_detecte,
                "bo_date": veille.bo_date_source,
                "loi_numero": veille.loi_numero or (
                    veille.article.loi_numero if veille.article else ""
                ),
                "article_numero": veille.article_numero or (
                    veille.article.article_numero if veille.article else ""
                ),
                "domaine_nom": veille.domaine.nom if veille.domaine else "",
                "nature": nature,
                "statut_db": veille.statut,
                "statut_a2": statut_a2,
                "avis_avocat_recu": veille.avis_avocat_recu,
                "date_detection": veille.date_detection,
                "date_publication": veille.date_publication,
                "notifications_apres_publication": nb_notifications if statut_a2 == "publie" else 0,
            }
        )
    return lignes
