"""Renforts palier 3 : analytics anonymisees, exports, contenus relus."""

import csv
import io

from django.core.exceptions import PermissionDenied
from django.db.models import Count

from corpus.models import VeilleBO
from dossiers.models import AlerteDelai, DossierF8

SEUIL_ANONYMISATION = 3


def _exiger_palier3(avocat):
    from django.conf import settings

    if getattr(settings, "MIZANE_ACCES_OUVERT", False) and avocat is not None:
        return avocat
    if avocat is None or avocat.palier != 3 or not avocat.justificatif_barreau_verifie:
        raise PermissionDenied("Acces reserve aux avocats palier 3 verifies.")


def construire_analytics_marche_palier3(avocat):
    _exiger_palier3(avocat)
    lignes = (
        DossierF8.objects.filter(consentement=True)
        .values("ville", "specialite__nom")
        .annotate(total=Count("id"))
        .order_by("ville", "specialite__nom")
    )
    analytics = [
        {
            "ville": ligne["ville"] or "Non renseignee",
            "specialite": ligne["specialite__nom"] or "Non renseignee",
            "dossiers": ligne["total"],
        }
        for ligne in lignes
        if ligne["total"] >= SEUIL_ANONYMISATION
    ]
    contenus_relus = [
        {
            "bo_numero": veille.bo_numero_detecte,
            "nature": veille.nature_changement,
            "date_publication": veille.date_publication.isoformat()
            if veille.date_publication
            else "",
        }
        for veille in VeilleBO.objects.filter(
            statut="publie", avis_avocat_recu=True
        ).order_by("-date_publication", "-id")[:20]
    ]
    return {
        "mention": (
            "Analytics agrégées par ville et spécialité. Aucune donnée "
            "identifiante. Les groupes de moins de 3 dossiers sont masqués. "
            "Aucun classement payant."
        ),
        "analytics": analytics,
        "contenus_relus": contenus_relus,
    }


def exporter_dossiers_csv_palier3(avocat):
    _exiger_palier3(avocat)
    # Excel en locale francaise decoupe sur le point-virgule (separateur
    # de liste Windows fr) et ne detecte l'UTF-8 que via le BOM : sans
    # les deux, tout le fichier tient dans une seule colonne.
    sortie = io.StringIO()
    sortie.write("\ufeff")
    ecrivain = csv.writer(sortie, delimiter=";")
    ecrivain.writerow(["dossier", "statut", "ville", "specialite", "date_envoi"])
    dossiers = (
        DossierF8.objects.filter(avocat=avocat)
        .select_related("specialite")
        .order_by("id")
    )
    for dossier in dossiers:
        ecrivain.writerow(
            [
                dossier.id,
                dossier.statut,
                dossier.ville,
                dossier.specialite.nom if dossier.specialite else "",
                dossier.date_envoi.isoformat() if dossier.date_envoi else "",
            ]
        )
    return sortie.getvalue()


def exporter_calendrier_ics_palier3(avocat):
    _exiger_palier3(avocat)
    lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Mizane//Palier 3//FR"]
    alertes = AlerteDelai.objects.filter(
        avocat=avocat, statut=AlerteDelai.STATUT_ACTIVE
    ).order_by("date_limite", "id")
    for alerte in alertes:
        debut = alerte.date_limite.strftime("%Y%m%dT%H%M%S")
        lignes.extend(
            [
                "BEGIN:VEVENT",
                f"UID:mizane-alerte-{alerte.id}@mizane",
                f"DTSTART:{debut}",
                f"SUMMARY:{alerte.libelle}",
                "END:VEVENT",
            ]
        )
    lignes.append("END:VCALENDAR")
    return "\r\n".join(lignes) + "\r\n"
