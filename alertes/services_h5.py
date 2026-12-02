"""Point H5 (Lot H) : radar de delais croises avec export .ics.

- Frise chronologique d'un dossier (`DossierF8`) regroupant ses echeances
  (`AlerteDelai`, limite d'acceptation F8, delais du catalogue ferme
  `DELAIS_PAR_ID` si demandes) et une fenetre de sejour MRE optionnelle ;
- Calendrier des jours feries fixes marocains via `corpus.models.JourFerie`
  et report au premier jour ouvrable (`reporter_au_premier_jour_ouvrable`),
  sans aucune fete religieuse en dur ;
- Codes couleur F4 (`couleur_delai`) et mentions `AVERTISSEMENT` /
  `NOTE_FETES_RELIGIEUSES` ;
- Export iCalendar (`.ics`) deterministe.
"""
from datetime import datetime, time, timedelta, timezone as dt_timezone
from uuid import uuid5, NAMESPACE_DNS

from django.utils import timezone

from alertes.services import (
    AVERTISSEMENT,
    COULEUR_NORMALE,
    NOTE_FETES_RELIGIEUSES,
    couleur_delai,
    delai_restant_texte,
    est_jour_ferie,
    formater_date_fr,
    reporter_au_premier_jour_ouvrable,
)
from calculateurs.services import DELAIS_PAR_ID, calculer_delai
from corpus.models import JourFerie
from dossiers.models import AlerteDelai, DossierF8


def _vers_datetime_aware(valeur, heure=23, minute=59):
    """Convertit une `date` ou un `datetime` en `datetime` aware."""
    if isinstance(valeur, datetime):
        if timezone.is_aware(valeur):
            return valeur
        return timezone.make_aware(valeur)
    return timezone.make_aware(datetime.combine(valeur, time(heure, minute)))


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


def construire_radar_delais_croises_h5(
    dossier,
    fenetre_sejour_mre=None,
    delais_catalogue=None,
    maintenant=None,
):
    """Construit la frise chronologique croisee d'un `DossierF8`.

    `fenetre_sejour_mre` : dictionnaire optionnel `{"debut": date, "fin": date, "libelle": str}`.
    `delais_catalogue` : liste optionnelle de dicts `{"delai_id": str, "date_depart": date}`.
    """
    if not isinstance(dossier, DossierF8):
        raise ValueError("Un dossier F8 valide est requis pour le radar.")

    if maintenant is None:
        maintenant = timezone.now()

    evenements = []

    # 1. Echeance d'acceptation F8 si presente
    if dossier.date_limite_acceptation is not None:
        dt_limite = dossier.date_limite_acceptation
        jour_limite = timezone.localtime(dt_limite).date()
        jour_retenu, reporte, motifs = reporter_au_premier_jour_ouvrable(
            jour_limite
        )
        evenements.append(
            {
                "type": "echeance_f8",
                "titre": f"Limite acceptation F8 - {dossier.titre}",
                "date_limite": dt_limite,
                "date_texte": formater_date_fr(jour_limite),
                "date_ouvrable_retenue": formater_date_fr(jour_retenu),
                "reporte": reporte,
                "motifs_report": motifs,
                "couleur_f4": couleur_delai(dt_limite, maintenant=maintenant),
                "delai_restant": delai_restant_texte(
                    dt_limite, maintenant=maintenant
                ),
            }
        )

    # 2. Alertes delai F4 liees au dossier
    alertes_qs = AlerteDelai.objects.filter(dossier=dossier).order_by(
        "date_limite"
    )
    for alerte in alertes_qs:
        jour_limite = timezone.localtime(alerte.date_limite).date()
        jour_retenu, reporte, motifs = reporter_au_premier_jour_ouvrable(
            jour_limite
        )
        evenements.append(
            {
                "type": "alerte_f4",
                "titre": alerte.libelle,
                "statut_alerte": alerte.statut,
                "date_limite": alerte.date_limite,
                "date_texte": formater_date_fr(jour_limite),
                "date_ouvrable_retenue": formater_date_fr(jour_retenu),
                "reporte": reporte,
                "motifs_report": motifs,
                "couleur_f4": couleur_delai(
                    alerte.date_limite, maintenant=maintenant
                ),
                "delai_restant": delai_restant_texte(
                    alerte.date_limite, maintenant=maintenant
                ),
            }
        )

    # 3. Delais du catalogue ferme si fournis
    for item in delais_catalogue or []:
        delai_id = item.get("delai_id")
        date_depart = item.get("date_depart")
        if delai_id not in DELAIS_PAR_ID:
            raise ValueError(f"Delai inconnu : {delai_id}")
        calcul = calculer_delai(
            date_depart, delai_id, aujourd_hui=timezone.localtime(maintenant).date()
        )
        if calcul is not None:
            jour_final = datetime.fromisoformat(calcul["date_limite"]).date()
            dt_final = _vers_datetime_aware(jour_final)
            evenements.append(
                {
                    "type": "delai_catalogue",
                    "titre": f"{calcul['delai_libelle']} ({calcul['reference']})",
                    "date_texte": formater_date_fr(jour_final),
                    "date_limite": dt_final,
                    "date_ouvrable_retenue": formater_date_fr(jour_final),
                    "reporte": calcul["reporte"],
                    "motifs_report": (
                        [calcul["mention_report"]]
                        if calcul["mention_report"]
                        else []
                    ),
                    "couleur_f4": couleur_delai(
                        dt_final, maintenant=maintenant
                    ),
                    "delai_restant": delai_restant_texte(
                        dt_final, maintenant=maintenant
                    ),
                }
            )

    # 4. Fenetre de sejour MRE optionnelle
    fenetre_formatee = None
    if isinstance(fenetre_sejour_mre, dict) and fenetre_sejour_mre.get(
        "debut"
    ) and fenetre_sejour_mre.get("fin"):
        debut = fenetre_sejour_mre["debut"]
        fin = fenetre_sejour_mre["fin"]
        if fin < debut:
            raise ValueError(
                "La date de fin du sejour MRE ne peut pas preceder le debut."
            )
        dt_fin = _vers_datetime_aware(fin)
        libelle_sejour = (
            fenetre_sejour_mre.get("libelle") or "Fenetre de sejour MRE"
        )
        fenetre_formatee = {
            "libelle": libelle_sejour,
            "date_debut": debut.isoformat(),
            "date_fin": fin.isoformat(),
            "date_debut_texte": formater_date_fr(debut),
            "date_fin_texte": formater_date_fr(fin),
        }
        evenements.append(
            {
                "type": "sejour_mre",
                "titre": f"{libelle_sejour} ({formater_date_fr(debut)} - {formater_date_fr(fin)})",
                "date_limite": dt_fin,
                "date_texte": formater_date_fr(fin),
                "date_ouvrable_retenue": formater_date_fr(fin),
                "reporte": False,
                "motifs_report": [],
                "couleur_f4": couleur_delai(dt_fin, maintenant=maintenant),
                "delai_restant": delai_restant_texte(
                    dt_fin, maintenant=maintenant
                ),
            }
        )

    evenements.sort(key=lambda evt: evt["date_limite"])

    # Jours feries marocains en base couvrant la plage des evenements
    jours_feries_liste = []
    if evenements:
        min_jour = min(
            timezone.localtime(e["date_limite"]).date() for e in evenements
        )
        max_jour = max(
            timezone.localtime(e["date_limite"]).date() for e in evenements
        )
        if fenetre_formatee:
            min_jour = min(
                min_jour, datetime.fromisoformat(fenetre_formatee["date_debut"]).date()
            )
            max_jour = max(
                max_jour, datetime.fromisoformat(fenetre_formatee["date_fin"]).date()
            )
        for jf in JourFerie.objects.filter(
            date__gte=min_jour - timedelta(days=7),
            date__lte=max_jour + timedelta(days=7),
        ).order_by("date"):
            jours_feries_liste.append(
                {
                    "date": jf.date.isoformat(),
                    "date_texte": formater_date_fr(jf.date),
                    "libelle": jf.libelle,
                    "est_ferie": est_jour_ferie(jf.date),
                }
            )

    return {
        "dossier_id": str(dossier.pk),
        "dossier_titre": dossier.titre,
        "frise_chronologique": evenements,
        "fenetre_sejour_mre": fenetre_formatee,
        "jours_feries_maroc": jours_feries_liste,
        "couleur_par_defaut": COULEUR_NORMALE,
        "avertissement": AVERTISSEMENT,
        "note_fetes_religieuses": NOTE_FETES_RELIGIEUSES,
    }


def exporter_radar_ics_h5(radar):
    """Genere le contenu iCalendar (.ics) a partir d'un radar H5."""
    lignes = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Mizane//Radar Delais Croises H5//FR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]

    for evt in radar.get("frise_chronologique", []):
        dt_local = timezone.localtime(evt["date_limite"])
        dt_utc = dt_local.astimezone(dt_timezone.utc)
        dtstamp = timezone.now().astimezone(dt_timezone.utc).strftime(
            "%Y%m%dT%H%M%SZ"
        )
        dtstart = dt_utc.strftime("%Y%m%dT%H%M%SZ")
        dtend = (dt_utc + timedelta(hours=1)).strftime("%Y%m%dT%H%M%SZ")
        uid_base = f"{radar.get('dossier_id', 'dossier')}-{evt['type']}-{evt['titre']}-{dtstart}"
        uid = f"{uuid5(NAMESPACE_DNS, uid_base)}@mizane.ma"

        description_parties = [
            f"Type: {evt['type']}",
            f"Couleur F4: {evt['couleur_f4']}",
            f"Delai restant: {evt['delai_restant']}",
        ]
        if evt.get("reporte"):
            description_parties.append(
                f"Report jour ouvrable: {evt['date_ouvrable_retenue']}"
            )
        description_parties.append(radar.get("note_fetes_religieuses", ""))

        lignes.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{_echapper_ics(uid)}",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{dtstart}",
                f"DTEND:{dtend}",
                f"SUMMARY:{_echapper_ics(evt['titre'])}",
                f"DESCRIPTION:{_echapper_ics(' | '.join(p for p in description_parties if p))}",
                "END:VEVENT",
            ]
        )

    lignes.append("END:VCALENDAR")
    return "\r\n".join(lignes) + "\r\n"
