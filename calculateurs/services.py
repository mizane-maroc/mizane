"""Calculateurs deterministes : delais (liste fermee de 4) et simulateur
d'indemnite de licenciement (bareme Code du travail).

Donnees de la spec seulement (cahier des charges sections 4.4 et 4.5,
architecture section 5) : les 4 delais et leurs references, le bareme
de l'art. 53, le diviseur 190,67 (2 288 heures par an). Le moteur de
calcul (addition de jours, mois et annees, reports, tranches) est du
code, pas du contenu juridique. Aucune IA generative, aucun delai et
aucun bareme invente.

Decisions ouvertes (voir JOURNAL-DECISIONS.md) : le diviseur 190,67
doit etre confirme par l'avocat avant le lancement ; le cumul des
trois montants (art. 59) n'est pas tranche, les montants sont donc
affiches separement, sans total global ; l'indemnite de perte
d'emploi n'est pas calculee.
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

# ---------------------------------------------------------------------------
# Calculateur de delais : liste fermee, exactement 4 delais (critere 4.4-10).
# Aucun delai ne peut etre ajoute sans verification au Bulletin officiel
# et sans decision ecrite.
# ---------------------------------------------------------------------------

DELAI_MISE_EN_DEMEURE = "mise_en_demeure"
DELAI_RECOURS_AG = "recours_ag_copropriete"
DELAI_TRANSPORTEUR = "action_transporteur"
DELAI_PRESCRIPTION_REPARATION = "prescription_reparation"

DELAIS = [
    {
        "id": DELAI_MISE_EN_DEMEURE,
        "libelle": "Mise en demeure",
        "duree_jours": 30,
        "duree": "30 jours",
        "reference": "Code penal, art. 481",
    },
    {
        "id": DELAI_RECOURS_AG,
        "libelle": "Recours contre une decision d'AG de copropriete",
        "duree_mois": 2,
        "duree": "2 mois",
        "reference": "loi 18-00, art. 59 bis 11",
    },
    {
        "id": DELAI_TRANSPORTEUR,
        "libelle": "Action contre le transporteur",
        "duree_annees": 1,
        "duree": "1 an",
        "reference": "DOC, art. 389, point 4",
    },
    {
        "id": DELAI_PRESCRIPTION_REPARATION,
        "libelle": "Prescription de l'action en reparation",
        "duree_annees": 5,
        "duree": "5 ans",
        "reference": "DOC, art. 106",
    },
]

DELAIS_PAR_ID = {delai["id"]: delai for delai in DELAIS}

# Jours feries fixes marocains (cahier des charges, Lot 2 ; architecture
# section 5.1). Liste a verifier chaque annee. Aucune date de fete
# religieuse n'est codee en dur : elles dependent du calendrier lunaire.
JOURS_FERIES_FIXES = {
    (1, 1),
    (1, 11),
    (5, 1),
    (7, 30),
    (8, 14),
    (8, 20),
    (8, 21),
    (11, 6),
    (11, 18),
}

NOTE_FETES_RELIGIEUSES = (
    "Les fêtes religieuses dépendent du calendrier lunaire : "
    "dates à confirmer chaque année."
)

AVERTISSEMENT_DELAI = (
    "Vérifie le point de départ du délai avec ton avocat. "
    "Un délai manqué peut faire perdre le droit."
)

MOIS_FR = (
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

JOURS_FR = (
    "lundi",
    "mardi",
    "mercredi",
    "jeudi",
    "vendredi",
    "samedi",
    "dimanche",
)


def format_date_fr(d):
    """Date en toutes lettres, par exemple '17 decembre 2026'."""
    jour = "1er" if d.day == 1 else str(d.day)
    return f"{jour} {MOIS_FR[d.month - 1]} {d.year}"


def format_date_longue_fr(d):
    """Date en toutes lettres avec le jour de semaine."""
    return f"{JOURS_FR[d.weekday()]} {format_date_fr(d)}"


def ajouter_mois(d, mois):
    """Ajoute des mois calendaires, en limitant au dernier jour du mois
    d'arrivee (exemple : 31 decembre plus 2 mois donne 28 fevrier)."""
    total = (d.year * 12 + (d.month - 1)) + mois
    annee, mois_arrivee = divmod(total, 12)
    mois_arrivee += 1
    jour = min(d.day, monthrange(annee, mois_arrivee)[1])
    return date(annee, mois_arrivee, jour)


def ajouter_annees(d, annees):
    """Ajoute des annees civiles. Regle produit pour le 29 fevrier :
    29 fevrier plus 1 an donne 28 fevrier (dernier jour de fevrier),
    a confirmer par l'avocat."""
    try:
        return d.replace(year=d.year + annees)
    except ValueError:
        # Seul cas possible : 29 fevrier vers une annee non bissextile.
        return date(d.year + annees, 2, 28)


def ajouter_duree(d, delai):
    """Date de depart plus la duree calendaire du delai."""
    if "duree_jours" in delai:
        return d + timedelta(days=delai["duree_jours"])
    if "duree_mois" in delai:
        return ajouter_mois(d, delai["duree_mois"])
    return ajouter_annees(d, delai["duree_annees"])


def _est_jour_ferie_fixe(d):
    return (d.month, d.day) in JOURS_FERIES_FIXES


def reporter_au_jour_ouvrable(d):
    """Reporte une date au premier jour ouvrable suivant.

    Regle : un samedi est reporte au lundi suivant ; un jour ferie
    fixe est reporte au lendemain. La boucle gere les jours feries
    consecutifs (20 et 21 aout) et un lundi ferie apres un samedi.
    Le dimanche n'est jamais decale et le report n'aboutit jamais
    un dimanche : le critere 4.4-2 exige le 17 janvier 2027 comme
    date limite, or ce jour tombe un dimanche. Voir JOURNAL-DECISIONS.md.
    """
    raisons = []
    while True:
        if d.weekday() == 5:  # samedi
            raisons.append("samedi")
            d = d + timedelta(days=2)  # lundi suivant
        elif _est_jour_ferie_fixe(d):
            raisons.append(
                f"jour ferie fixe ({format_date_fr(d)})"
            )
            d = d + timedelta(days=1)
        else:
            break
    return d, raisons


def calculer_delai(date_depart, delai_id, aujourd_hui=None):
    """Calcule la date limite d'un delai de la liste fermee.

    date_depart vide (None) : aucun resultat, aucun plantage (critere
    4.4-9). delai_id inconnu : ValueError. aujourd_hui sert aux tests ;
    par defaut, la date locale du jour.
    """
    if date_depart is None:
        return None
    delai = DELAIS_PAR_ID.get(delai_id)
    if delai is None:
        raise ValueError(f"Delai inconnu : {delai_id}")
    if aujourd_hui is None:
        aujourd_hui = timezone.localdate()

    initiale = ajouter_duree(date_depart, delai)
    finale, raisons = reporter_au_jour_ouvrable(initiale)
    reporte = finale != initiale
    mention_report = None
    if reporte:
        mention_report = (
            f"Date initiale : {format_date_longue_fr(initiale)}, "
            f"reportee au {format_date_longue_fr(finale)} "
            f"car jour non ouvrable ({', puis '.join(raisons)})."
        )
    depasse = finale < aujourd_hui
    mention_depassee = None
    if depasse:
        mention_depassee = (
            f"Delai depasse le {format_date_fr(finale)}"
        )
    mention_depart_passe = None
    if date_depart < aujourd_hui:
        mention_depart_passe = (
            "Date de depart anterieure a aujourd'hui : "
            "verifie qu'elle est correcte."
        )

    return {
        "delai_id": delai["id"],
        "delai_libelle": delai["libelle"],
        "duree": delai["duree"],
        "reference": delai["reference"],
        "date_depart": date_depart.isoformat(),
        "date_depart_texte": format_date_fr(date_depart),
        "date_limite_initiale": initiale.isoformat(),
        "date_limite_initiale_texte": format_date_longue_fr(initiale),
        "date_limite": finale.isoformat(),
        "date_limite_texte": format_date_longue_fr(finale),
        "reporte": reporte,
        "mention_report": mention_report,
        "depasse": depasse,
        "mention_depassee": mention_depassee,
        "mention_depart_passe": mention_depart_passe,
        "note_fetes_religieuses": NOTE_FETES_RELIGIEUSES,
        "avertissement": AVERTISSEMENT_DELAI,
    }


# ---------------------------------------------------------------------------
# Simulateur d'indemnite de licenciement (criteres 4.5-1 a 4.5-12).
# Base : Code du travail, loi 65-99, BO n° 5210 du 6 mai 2004, p. 600.
# ---------------------------------------------------------------------------

HEURES_PAR_AN = 2288
DIVISEUR_MENSUEL = Decimal("190.67")
CONTRAT_CDI = "cdi"
CONTRAT_AUTRE = "autre"
CATEGORIE_CADRE = "cadre"
CATEGORIE_EMPLOYE = "employe"

# Bareme art. 53 : (premiere annee comptee, derniere annee comptee ou
# None pour sans limite, heures de salaire par an).
TRANCHES_ART_53 = [
    (1, 5, 96),
    (6, 10, 144),
    (11, 15, 192),
    (16, None, 240),
]

TAUX_DOMMAGES_PAR_AN = Decimal("1.5")
PLAFOND_DOMMAGES_MOIS = Decimal("36")

MESSAGE_NON_CDI = (
    "Ce bareme vaut pour le CDI. "
    "Pour un autre contrat, consulte un avocat."
)

AVERTISSEMENT_INDEMNITE = (
    "Ce montant est une estimation calculee a partir des informations "
    "saisies. Le salaire pris en compte est la moyenne des 52 semaines "
    "avant la rupture, pas necessairement ton dernier salaire. "
    "Fais verifier le calcul par un avocat avant toute demarche."
)

AVERTISSEMENT_MINIMUM_LEGAL = (
    "Ton contrat, ta convention collective ou ton reglement interieur "
    "peuvent prevoir plus favorable : ce calculateur applique le "
    "minimum legal."
)

AVERTISSEMENT_DIVISEUR = (
    "Le calcul utilise le diviseur 190,67. Fais vérifier le "
    "résultat par un avocat avant toute démarche."
)

AVERTISSEMENT_CUMUL = (
    "Le cumul de l'indemnite de licenciement, des dommages-interets "
    "et du preavis (art. 59) n'est pas tranche : les montants sont "
    "affiches separement, sans total global. Demande a un avocat."
)

AVERTISSEMENT_PERTE_EMPLOI = (
    "L'indemnite de perte d'emploi n'est pas calculee ici : "
    "son regime n'est pas verifie."
)

AVERTISSEMENT_ABUSIF = (
    "Seul le tribunal décide si le licenciement est abusif. "
    "Ce montant est le maximum que le tribunal peut accorder "
    "à ce titre, pas un montant garanti."
)

FORMULE_SALAIRE_HORAIRE = (
    "salaire mensuel x 12 / 2288 (soit divisé par 190,67)"
)

CENTIMES = Decimal("0.01")


def format_montant(montant):
    """Montant en dirhams au format francais : '28 699,30 DH'."""
    texte = f"{montant:,.2f}".replace(",", " ").replace(".", ",")
    return f"{texte} DH"


def format_decimal_fr(valeur):
    """Nombre decimal au format francais : '28 699,30'."""
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")


def salaire_horaire(salaire_mensuel):
    """Salaire horaire exact : salaire mensuel x 12 / 2288.

    La division par 190,67 affichee est un arrondi de 2288 / 12 :
    le calcul utilise 2288 pour garder le cas de reference exact
    (6 000 DH, 8 ans : 28 699,30 DH).
    """
    return Decimal(salaire_mensuel) * 12 / Decimal(HEURES_PAR_AN)


def annees_comptees(annees, mois):
    """Annees prises en compte : une fraction d'annee compte comme
    une annee entiere, au tarif de sa tranche (art. 53)."""
    return annees + (1 if mois > 0 else 0)


def detail_tranches(nombre_annees):
    """Detail par tranche (art. 53) : liste de dicts JSON."""
    detail = []
    for debut, fin, heures_par_an in TRANCHES_ART_53:
        if nombre_annees < debut:
            break
        derniere = nombre_annees if fin is None else min(nombre_annees, fin)
        nombre = derniere - debut + 1
        if nombre <= 0:
            continue
        fin_texte = "au-dela" if fin is None else str(fin)
        detail.append(
            {
                "annees": f"années {debut} à {fin_texte}",
                "nombre_annees": nombre,
                "heures_par_an": heures_par_an,
                "heures": nombre * heures_par_an,
            }
        )
    return detail


def _montant(montant):
    """Arrondit un montant au centime, en Decimal."""
    return montant.quantize(CENTIMES, rounding=ROUND_HALF_UP)


def _preavis(categorie, total_mois):
    """Duree et montant du preavis (art. 43, 44, 51 et decret
    n° 2-04-469 du 29 decembre 2004). Minimum de 8 jours (art. 43)."""
    if categorie == CATEGORIE_CADRE:
        if total_mois < 12:
            return {"duree_mois": 1, "duree_jours": None}
        if total_mois <= 60:
            return {"duree_mois": 2, "duree_jours": None}
        return {"duree_mois": 3, "duree_jours": None}
    # Employe ou ouvrier.
    if total_mois < 12:
        return {"duree_mois": None, "duree_jours": 8}
    if total_mois <= 60:
        return {"duree_mois": 1, "duree_jours": None}
    return {"duree_mois": 2, "duree_jours": None}


def calculer_indemnite(
    salaire_mensuel,
    anciennete_annees,
    anciennete_mois=0,
    contrat=CONTRAT_CDI,
    faute_grave=False,
    delegue=False,
    abusif=False,
    categorie=None,
):
    """Simule l'indemnite de licenciement et ses modules lies.

    Retourne un dict JSON (chaines, entiers, booleens, listes, None).
    Les montants sont des chaines a deux decimales ('28699.30'),
    avec leur texte francais ('28 699,30 DH').
    """
    salaire = Decimal(salaire_mensuel)
    if salaire <= 0:
        raise ValueError("Le salaire mensuel doit etre superieur a 0.")
    if anciennete_annees < 0:
        raise ValueError("L'anciennete ne peut pas etre negative.")
    if anciennete_mois < 0 or anciennete_mois > 11:
        raise ValueError("Les mois d'anciennete vont de 0 a 11.")
    if contrat not in (CONTRAT_CDI, CONTRAT_AUTRE):
        raise ValueError(f"Contrat inconnu : {contrat}")
    if categorie not in (None, CATEGORIE_CADRE, CATEGORIE_EMPLOYE):
        raise ValueError(f"Catégorie inconnue : {categorie}")

    references = [
        "Code du travail, art. 52",
        "Code du travail, art. 53",
        "Code du travail, art. 55",
        "Code du travail, art. 56",
        "Code du travail, art. 57",
    ]
    avertissements = [
        AVERTISSEMENT_INDEMNITE,
        AVERTISSEMENT_MINIMUM_LEGAL,
        AVERTISSEMENT_DIVISEUR,
        AVERTISSEMENT_PERTE_EMPLOI,
    ]
    entrees = {
        "salaire_mensuel": str(_montant(salaire)),
        "anciennete_annees": anciennete_annees,
        "anciennete_mois": anciennete_mois,
        "contrat": contrat,
        "faute_grave": bool(faute_grave),
        "delegue": bool(delegue),
        "abusif": bool(abusif),
        "categorie": categorie,
    }

    if contrat != CONTRAT_CDI:
        return {
            **entrees,
            "applicable": False,
            "message": MESSAGE_NON_CDI,
            "references": references,
            "avertissements": avertissements,
        }

    nombre_annees = annees_comptees(anciennete_annees, anciennete_mois)
    tranches = detail_tranches(nombre_annees)
    total_heures = sum(tranche["heures"] for tranche in tranches)
    horaire = salaire_horaire(salaire)
    horaire_arrondi = _montant(horaire)
    total_mois = anciennete_annees * 12 + anciennete_mois

    explication_zero = None
    montant_base = _montant(Decimal(total_heures) * horaire)
    if total_mois < 6:
        # Art. 52 : droit a l'indemnite apres six mois de travail
        # dans la meme entreprise, en CDI.
        montant_base = Decimal("0.00")
        explication_zero = (
            "Ancienneté inférieure à 6 mois : aucune indemnité de "
            "licenciement n'est due (Code du travail, art. 52)."
        )
    elif faute_grave:
        # Art. 61 : licenciement sans preavis, sans indemnite de
        # licenciement et sans dommages-interets.
        montant_base = Decimal("0.00")
        explication_zero = (
            "Faute grave retenue : licenciement sans preavis, sans "
            "indemnite de licenciement et sans dommages-interets "
            "(Code du travail, art. 61)."
        )
        references.append("Code du travail, art. 61")

    majoration = None
    total_indemnite = montant_base
    if delegue:
        references.append("Code du travail, art. 58")
        # Art. 58 : majoration de 100 pour cent de l'indemnite de
        # licenciement seulement (ni les dommages-interets, ni le
        # preavis). Le total de l'indemnite est double.
        majoration_montant = montant_base
        total_indemnite = _montant(montant_base * 2)
        majoration = {
            "reference": "Code du travail, art. 58",
            "montant": str(majoration_montant),
            "montant_texte": format_montant(majoration_montant),
            "explication": (
                "Majoration de 100 pour cent : le salarie est "
                "delegue des salaries ou representant syndical "
                "licencie pendant son mandat."
            ),
        }

    dommages = None
    if abusif:
        references.append("Code du travail, art. 41")
        if faute_grave:
            dommages = {
                "mois": "0",
                "montant": "0.00",
                "montant_texte": format_montant(Decimal("0.00")),
                "plafonne": False,
                "reference": "Code du travail, art. 41",
                "explication": (
                    "Aucun dommages-interets en cas de faute grave "
                    "(Code du travail, art. 61)."
                ),
            }
        else:
            mois_bruts = TAUX_DOMMAGES_PAR_AN * nombre_annees
            plafonne = mois_bruts > PLAFOND_DOMMAGES_MOIS
            mois = min(mois_bruts, PLAFOND_DOMMAGES_MOIS)
            mois_texte = str(mois).rstrip("0").rstrip(".")
            montant_dommages = _montant(mois * salaire)
            dommages = {
                "mois": mois_texte,
                "montant": str(montant_dommages),
                "montant_texte": format_montant(montant_dommages),
                "plafonne": plafonne,
                "reference": "Code du travail, art. 41",
                "avertissement": AVERTISSEMENT_ABUSIF,
            }

    preavis = None
    if categorie is not None:
        references.append(
            "Code du travail, art. 43, 44, 51 et "
            "decret n° 2-04-469 du 29 decembre 2004"
        )
        duree = _preavis(categorie, total_mois)
        if faute_grave:
            preavis = {
                "duree_texte": "0 jour",
                "montant": "0.00",
                "montant_texte": format_montant(Decimal("0.00")),
                "reference": (
                    "Code du travail, art. 43, 44, 51 et "
                    "decret n° 2-04-469 du 29 decembre 2004"
                ),
                "explication": (
                    "Aucun preavis en cas de faute grave "
                    "(Code du travail, art. 61)."
                ),
            }
        else:
            if duree["duree_mois"] is not None:
                nombre = duree["duree_mois"]
                duree_texte = (
                    f"{nombre} mois" if nombre > 1 else "1 mois"
                )
                montant_preavis = _montant(salaire * nombre)
            else:
                nombre = duree["duree_jours"]
                duree_texte = (
                    f"{nombre} jours" if nombre > 1 else "1 jour"
                )
                montant_preavis = _montant(salaire / 30 * nombre)
            preavis = {
                "duree_texte": duree_texte,
                "montant": str(montant_preavis),
                "montant_texte": format_montant(montant_preavis),
                "reference": (
                    "Code du travail, art. 43, 44, 51 et "
                    "decret n° 2-04-469 du 29 decembre 2004"
                ),
                "note": (
                    "Le preavis court a compter du lendemain de la "
                    "notification de la decision (art. 44)."
                ),
            }

    if (dommages is not None or preavis is not None) and montant_base > 0:
        avertissements.append(AVERTISSEMENT_CUMUL)

    return {
        **entrees,
        "applicable": True,
        "annees_comptees": nombre_annees,
        "tranches": tranches,
        "total_heures": total_heures,
        "salaire_horaire": str(horaire_arrondi),
        "salaire_horaire_texte": format_montant(horaire_arrondi),
        "formule_salaire_horaire": FORMULE_SALAIRE_HORAIRE,
        "montant_indemnite": str(montant_base),
        "montant_indemnite_texte": format_montant(montant_base),
        "explication_zero": explication_zero,
        "majoration": majoration,
        "total_indemnite": str(total_indemnite),
        "total_indemnite_texte": format_montant(total_indemnite),
        "dommages_interets": dommages,
        "preavis": preavis,
        "references": references,
        "avertissements": avertissements,
    }
