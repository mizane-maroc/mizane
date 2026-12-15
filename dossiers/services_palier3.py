"""Renforts palier 3 : analytics anonymisees, exports, contenus relus."""

import csv
import io
from datetime import timedelta, timezone as dt_timezone

from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.utils import timezone

from communs.constantes import DOSSIER_ACCEPTE, DOSSIER_NOUVEAU
from corpus.models import VeilleBO
from dossiers.models import (
    AlerteDelai,
    DossierF8,
    RendezVous,
    SuiviMahakimManuel,
)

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


def _echapper_ics(texte):
    """Echappe les caracteres reserves RFC 5545 pour les champs texte .ics."""
    chaine = str(texte or "")
    return (
        chaine.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _formater_date_ics(moment):
    """Formate une date en UTC avec suffixe Z (RFC 5545).

    Une date naive (sans fuseau) est rendue telle quelle, sans Z.
    """
    if moment is None:
        return ""
    if moment.tzinfo is None:
        return moment.strftime("%Y%m%dT%H%M%S")
    return moment.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def exporter_calendrier_ics_palier3(avocat):
    _exiger_palier3(avocat)
    lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Mizane//Palier 3//FR"]
    horodatage = timezone.now().strftime("%Y%m%dT%H%M%SZ")
    alertes = AlerteDelai.objects.filter(
        avocat=avocat, statut=AlerteDelai.STATUT_ACTIVE
    ).order_by("date_limite", "id")
    for alerte in alertes:
        debut = _formater_date_ics(alerte.date_limite)
        fin = _formater_date_ics(
            alerte.date_limite + timedelta(hours=1)
            if alerte.date_limite
            else None
        )
        lignes.extend(
            [
                "BEGIN:VEVENT",
                f"UID:mizane-alerte-{alerte.id}@mizane",
                f"DTSTAMP:{horodatage}",
                f"DTSTART:{debut}",
                f"DTEND:{fin}",
                f"SUMMARY:{_echapper_ics(alerte.libelle)}",
                "DESCRIPTION:"
                + _echapper_ics(
                    f"Alerte delai Mizane ({alerte.get_statut_display()})"
                ),
                "END:VEVENT",
            ]
        )
    # Les echeances affichees dans le cockpit ne sont pas que des
    # alertes : la limite d'acceptation F8 de chaque dossier de
    # l'avocat est une echeance reelle, meme sans AlerteDelai.
    dossiers = (
        DossierF8.objects.filter(
            avocat=avocat,
            statut__in=(DOSSIER_NOUVEAU, DOSSIER_ACCEPTE),
            date_limite_acceptation__isnull=False,
        )
        .order_by("date_limite_acceptation", "id")
    )
    for dossier in dossiers:
        debut = _formater_date_ics(dossier.date_limite_acceptation)
        fin = _formater_date_ics(
            dossier.date_limite_acceptation + timedelta(hours=1)
        )
        lignes.extend(
            [
                "BEGIN:VEVENT",
                f"UID:mizane-dossier-{dossier.id}@mizane",
                f"DTSTAMP:{horodatage}",
                f"DTSTART:{debut}",
                f"DTEND:{fin}",
                "SUMMARY:"
                + _echapper_ics(
                    f"Limite d'acceptation : {dossier.titre}"
                ),
                "DESCRIPTION:"
                + _echapper_ics(
                    f"Dossier Mizane : {dossier.titre} "
                    f"({dossier.get_statut_display()})"
                ),
                "END:VEVENT",
            ]
        )
    # Agenda (etape 1) : prochaines dates Mahakim saisies a la
    # main, futures seulement. Les dates candidates confirmees
    # passent deja par l alerte de delai liee : pas de doublon.
    from datetime import datetime, time

    suivis = SuiviMahakimManuel.objects.filter(
        avocat=avocat,
        prochaine_date__isnull=False,
        prochaine_date__gte=timezone.now().date(),
    ).select_related("dossier").order_by("prochaine_date", "id")
    for suivi in suivis:
        moment = timezone.make_aware(
            datetime.combine(suivi.prochaine_date, time(9, 0))
        )
        lignes.extend(
            [
                "BEGIN:VEVENT",
                f"UID:mizane-suivi-{suivi.id}@mizane",
                f"DTSTAMP:{horodatage}",
                f"DTSTART:{_formater_date_ics(moment)}",
                "DTEND:"
                + _formater_date_ics(moment + timedelta(hours=1)),
                "SUMMARY:"
                + _echapper_ics(
                    "Audience / prochaine date : "
                    f"{suivi.statut_saisi}"
                    + (
                        f" ({suivi.reference_mahakim})"
                        if suivi.reference_mahakim
                        else ""
                    )
                ),
                "DESCRIPTION:"
                + _echapper_ics(
                    f"Dossier Mizane : {suivi.dossier.titre}"
                    + (f". {suivi.note}" if suivi.note else "")
                ),
                "END:VEVENT",
            ]
        )
    # Agenda (etape 1) : rendez-vous confirmes seulement.
    rendez_vous = RendezVous.objects.filter(
        dossier__avocat=avocat,
        dossier__statut=DOSSIER_ACCEPTE,
        statut=RendezVous.STATUT_CONFIRME,
    ).select_related("dossier", "dossier__citoyen").order_by(
        "date_heure", "id"
    )
    for rdv in rendez_vous:
        lignes.extend(
            [
                "BEGIN:VEVENT",
                f"UID:mizane-rdv-{rdv.id}@mizane",
                f"DTSTAMP:{horodatage}",
                f"DTSTART:{_formater_date_ics(rdv.date_heure)}",
                "DTEND:"
                + _formater_date_ics(
                    rdv.date_heure + timedelta(hours=1)
                ),
                "SUMMARY:"
                + _echapper_ics(
                    f"Rendez-vous : {rdv.dossier.titre}"
                ),
                "DESCRIPTION:"
                + _echapper_ics(
                    f"Mode : {rdv.get_mode_display()}. "
                    f"Citoyen : {rdv.dossier.citoyen.nom_complet}"
                ),
                "END:VEVENT",
            ]
        )
    lignes.append("END:VCALENDAR")
    return "\r\n".join(lignes) + "\r\n"
