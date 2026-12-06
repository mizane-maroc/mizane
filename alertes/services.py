"""Services deterministes du module F4 (alertes de delais, lot 2).

Regles appliquees, toutes issues du cahier des charges (section 4.3)
et de l'architecture (section 7.5) :
- couleur rouge si moins de 48h restantes ;
- couleur orange de 48h a 7 jours restants (fenetre tranchee par
  Moulay le 18 novembre 2026, decision Lot 1 n. 10 : rouge moins
  de 48h, orange de 48h a 7 jours, pas de trou) ;
- couleur normale au-dela de 7 jours ;
- une date limite qui tombe un samedi, un dimanche ou un jour ferie
  fixe est reportee au premier jour ouvrable suivant, avec mention
  du report ;
- les fetes religieuses ne sont jamais codees en dur : aucune date
  de fete religieuse n'apparait dans ce fichier ni ailleurs dans le
  module. L'interface affiche la note prevue par le cahier.

Aucune IA generative, aucun contenu juridique code en dur : les
delais sont saisis par l'utilisateur, les jours feries fixes sont
lus en base (modele corpus.JourFerie, alimente par la commande
charger_jours_feries a partir de la liste de la spec).
"""
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from corpus.models import JourFerie

# Seuils de couleur F4 (cahier des charges, section 4.3, criteres 2
# et 3). Fenetre tranchee par Moulay le 18 novembre 2026
# (decision Lot 1 n. 10) : rouge moins de 48h, orange de 48h a
# 7 jours, normal au-dela. Aligne avec dossiers.AlerteDelai,
# qui appliquait deja orange de 48h a 7 jours.
SEUIL_ROUGE_HEURES = 48
ORANGE_MAX_JOURS = 7

COULEUR_DEPASSEE = "depasse"
COULEUR_ROUGE = "rouge"
COULEUR_ORANGE = "orange"
COULEUR_NORMALE = "normal"

COULEURS = (
    COULEUR_DEPASSEE,
    COULEUR_ROUGE,
    COULEUR_ORANGE,
    COULEUR_NORMALE,
)

LIBELLES_COULEUR = {
    COULEUR_DEPASSEE: "Delai depasse",
    COULEUR_ROUGE: "Rouge : moins de 48h restantes",
    COULEUR_ORANGE: "Orange : entre 48h et 7 jours restants",
    COULEUR_NORMALE: "Normal : plus de 7 jours restants",
}

# Avertissement permanent, affiche sur chaque ecran du module
# (cahier des charges, section 4.3 et 1.1). Texte exact exige.
AVERTISSEMENT = (
    "information juridique générale, "
    "ne remplace pas la consultation d'un avocat"
)

# Note sur les fetes religieuses, affichee sur chaque ecran du
# module (cahier des charges, section 4.3, critere 5). Texte exact
# exige. Aucune date de fete religieuse n'est codee en dur.
NOTE_FETES_RELIGIEUSES = (
    "Les fêtes religieuses dépendent du calendrier lunaire : "
    "dates à confirmer chaque année."
)

# Jours feries fixes marocains, liste fermee de la spec (cahier des
# charges, lot 2, F4). Donnees de la spec, pas inventees. Utilisee
# uniquement par la commande charger_jours_feries pour alimenter
# corpus.JourFerie ; le calcul lui-meme lit la base, jamais cette
# liste.
JOURS_FERIES_FIXES = [
    (1, 1, "1er janvier"),
    (1, 11, "11 janvier"),
    (5, 1, "1er mai"),
    (7, 30, "30 juillet"),
    (8, 14, "14 aout"),
    (8, 20, "20 aout"),
    (8, 21, "21 aout"),
    (11, 6, "6 novembre"),
    (11, 18, "18 novembre"),
]

NOMS_MOIS_FR = (
    "janvier",
    "fevrier",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "aout",
    "septembre",
    "octobre",
    "novembre",
    "decembre",
)


def formater_date_fr(jour):
    """Date au format "2 janvier 2027", sans dependre de la locale
    du systeme (deterministe)."""
    return f"{jour.day} {NOMS_MOIS_FR[jour.month - 1]} {jour.year}"


def est_jour_ferie(jour):
    """Vrai si le jour figure dans JourFerie (jours feries fixes
    alimentes par la commande charger_jours_feries)."""
    return JourFerie.objects.filter(date=jour).exists()


def est_jour_ouvrable(jour):
    """Vrai si le jour n'est ni un samedi, ni un dimanche, ni un
    jour ferie enregistre en base."""
    if jour.weekday() >= 5:
        return False
    return not est_jour_ferie(jour)


def reporter_au_premier_jour_ouvrable(jour):
    """Reporte un jour non ouvrable au premier jour ouvrable
    suivant. Renvoie (jour_retenu, reporte, motifs) ou motifs
    explique chaque etape du report en francais simple."""
    motifs = []
    courant = jour
    while not est_jour_ouvrable(courant):
        if courant.weekday() == 5:
            motifs.append(f"samedi {formater_date_fr(courant)}")
        elif courant.weekday() == 6:
            motifs.append(f"dimanche {formater_date_fr(courant)}")
        else:
            ferie = JourFerie.objects.filter(date=courant).first()
            libelle = ferie.libelle if ferie else "jour ferie"
            motifs.append(
                f"{libelle} ({formater_date_fr(courant)})"
            )
        courant += timedelta(days=1)
    reporte = courant != jour
    return courant, reporte, motifs


def phrase_report(jour_saisi, jour_retenu, motifs):
    """Mention du report, affichee a l'utilisateur (critere 4.3-4)."""
    detail = ", ".join(motifs)
    return (
        f"Date limite tombee un {detail} : reportee au "
        f"{formater_date_fr(jour_retenu)}, premier jour ouvrable "
        "suivant."
    )


def calculer_date_limite(date_depart, duree_jours):
    """Date limite = date de depart plus la duree en jours, puis
    report au premier jour ouvrable suivant si besoin. Renvoie
    (date_calculee, date_retenue, reporte, mention_report) ou
    mention_report vaut None quand il n'y a pas de report."""
    calculee = date_depart + timedelta(days=duree_jours)
    retenue, reporte, motifs = reporter_au_premier_jour_ouvrable(
        calculee
    )
    mention = None
    if reporte:
        mention = phrase_report(calculee, retenue, motifs)
    return calculee, retenue, reporte, mention


def resoudre_date_limite(date_limite_saisie):
    """Applique le report a une date limite saisie directement.
    Renvoie (date_saisie, date_retenue, reporte, mention_report)."""
    retenue, reporte, motifs = reporter_au_premier_jour_ouvrable(
        date_limite_saisie
    )
    mention = None
    if reporte:
        mention = phrase_report(date_limite_saisie, retenue, motifs)
    return date_limite_saisie, retenue, reporte, mention


def couleur_delai(date_limite, maintenant=None):
    """Code couleur F4 pour une date limite (datetime aware).
    Rouge a moins de 48h, orange de 48h a 7 jours, normal
    au-dela, "depasse" si la date est passee. Aucun trou."""
    if maintenant is None:
        maintenant = timezone.now()
    restant = date_limite - maintenant
    if restant < timedelta(0):
        return COULEUR_DEPASSEE
    if restant < timedelta(hours=SEUIL_ROUGE_HEURES):
        return COULEUR_ROUGE
    if restant <= timedelta(days=ORANGE_MAX_JOURS):
        return COULEUR_ORANGE
    return COULEUR_NORMALE


def delai_restant_texte(date_limite, maintenant=None):
    """Temps restant en francais simple, par exemple "5 jours" ou
    "23 heures". Vaut "delai depasse" si la date est passee."""
    if maintenant is None:
        maintenant = timezone.now()
    restant = date_limite - maintenant
    if restant < timedelta(0):
        return "delai depasse"
    jours = restant.days
    if jours >= 1:
        return f"{jours} jour" + ("s" if jours > 1 else "")
    heures = int(restant.total_seconds() // 3600)
    if heures >= 1:
        return f"{heures} heure" + ("s" if heures > 1 else "")
    minutes = int(restant.total_seconds() // 60)
    return f"{minutes} minute" + ("s" if minutes > 1 else "")


def fin_de_journee(jour):
    """Une date saisie par l'utilisateur vaut pour la fin de la
    journee (23h59, fuseau de la plateforme), afin que tout le jour
    de l'echeance compte dans le delai restant."""
    return timezone.make_aware(datetime.combine(jour, time(23, 59)))
