"""Import du corpus juridique Mizane (fichiers phase0-*-corpus.md).

La commande lit les fichiers Markdown du corpus, en extrait les
domaines et les questions (reponse en 8 points), puis cree ou met a
jour les lignes Domaine et QuestionVerifiee. L'import est idempotent :
un deuxieme passage met a jour sans dupliquer.

Regles appliquees :
- le texte verifie est copie tel quel, sans reformulation ni
  modification (y compris les tirets presents dans le contenu) ;
- un article BO n'est cree que si le numero de loi et le numero
  d'article sont identifiables sans ambiguite dans le point 2 ;
- tout ce qui n'est pas identifiable est compte comme ecart, jamais
  devine ;
- les blocs de doctrine rediges en prose (sans les 8 points) ne sont
  pas importes comme questions, ils sont comptes comme ecarts ;
- les codes nommes sont rattaches a leur loi verifiee au BO
  (table des 20 codes) ; un code reconnu mais non mappe
  reinitialise la loi courante au lieu d'etre ignore ;
- un article hors plage pour sa loi n'est pas lie (ecart) ;
- les articles DOC abroges sont marques "abroge" (fichier
  corpus/data/doc_abroges.json, absent = aucun) ;
- les mentions "Code de procedure civile" suivent la decision
  par question (fichier corpus/data/cpc_decisions.json,
  absent = loi 58-25 par defaut). Decision "41-90" = ancien
  CPC, lie vers le dahir 1-74-447 (jamais vers la loi 41-90,
  qui est la loi sur les tribunaux administratifs).
- les re-attributions decidees par question (fichier
  corpus/data/attributions_hors_plage.json, absent = aucune)
  rattachent un article a la loi indiquee quand la loi
  courante est absente ou hors plage pour lui : elles
  corrigent une attribution, jamais un numero.
"""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from communs.constantes import ARTICLE_ABROGE, ARTICLE_EN_VIGUEUR
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from corpus.services_import_correctif import (
    synchroniser_liaisons_question_protegees,
)

STATUT_PUBLIE = "publie"

# Correspondances maquette vers slug pour les noms qui ne se
# retrouvent pas par normalisation automatique.
SURCHARGES_MAQUETTE = {
    "societesarl": "sarl",
    "policeetgendarmerie": "police-gendarmerie-fonctionnaires",
    "prestationscnss": "prestations-sociales-cnss",
    "contratsetobligationsdoc": "doc",
    "collectivitesetcommunes": "collectivites",
    "detentionetapreslapeine": "detention-apres-peine",
    "transparenceetcorruption": "transparence-corruption",
    "presseetmedias": "presse-medias-liberte-expression",
    "tourismeetvoyageur": "tourisme-droits-voyageur",
    "terresmelkethabous": "terres-collectives-melk-habous",
    "meretpeche": "peche",
    "violencesetvictimes": "violences-protection-victimes",
    "partissyndicatsgreve": "partis-syndicats-greve",
    "aidessocialesrsu": "aides-sociales",
}

# Petits mots qui restent en minuscules dans un titre francais.
MOTS_MINUSCULES = {
    "de", "des", "du", "et", "a", "la", "le", "les", "en", "pour",
    "sur", "au", "aux", "ou", "dans", "par",
}

# Sigles a garder en capitales dans un titre.
SIGLES = {
    "MRE", "RSU", "CNSS", "SARL", "DOC", "VEFA", "ACAPS", "Moudawana",
}

MOIS_FR = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10,
    "novembre": 11, "decembre": 12,
}

# Table des 20 codes nommes, verifiee au Bulletin officiel
# (preparation-d3-table.md, sections 1, 3.5, 5.3, 5.4, 5.5).
# Chaque entree : motifs tolerants aux accents et aux variantes,
# numero de loi tel qu'il figure dans la table, libelle canonique.
# Le numero est normalise par normaliser_numero_loi avant usage,
# comme les numeros cites explicitement ("70-03" devient "70-3",
# "22-01" devient "22-1") : une meme loi donne une seule ligne
# ArticleBO, qu'elle soit citee par son numero ou par son nom.
# "loi" None = code reconnu mais non mappe : il reinitialise la
# loi courante (reset + ecart, pas de lien) au lieu d'etre ignore.
# "cpc" True = Code de procedure civile : la loi appliquee depend
# de la decision par question (fichier cpc_decisions.json).
ENTREES_CODES = [
    {"motifs": [r"code\s+du\s+travail"], "loi": "65-99",
     "nom": "Code du travail"},
    {"motifs": [r"code\s+(?:de|du)\s+commerce(?!\s+maritime)"],
     "loi": "15-95", "nom": "Code de commerce"},
    {"motifs": [r"code\s+de\s+la\s+famille", r"moudawana"],
     "loi": "70-03", "nom": "Code de la famille"},
    {"motifs": [r"code\s+de\s+(?:la\s+)?proc[ée]dure\s+civile"],
     "loi": "58-25",
     "nom": "Code de procédure civile", "cpc": True},
    {"motifs": [r"code\s+de\s+(?:la\s+)?proc[ée]dure\s+p[ée]nale"
                r"(?!\s+alg[ée]rien)"],
     "loi": "22-01", "nom": "Code de procédure pénale"},
    {"motifs": [r"code\s+p[ée]nal"], "loi": "1-59-413",
     "nom": "Code pénal"},
    {"motifs": [
        r"code\s+des\s+obligations\s+et\s+des\s+contrats",
        r"code\s+des\s+obligations\s+et\s+contrats",
        r"dahir\s+des\s+obligations\s+et\s+des\s+contrats",
        r"dahir\s+des\s+obligations\s+et\s+contrats",
     ], "loi": "DOC", "nom": "DOC"},
    {"motifs": [r"code\s+de\s+la\s+route"], "loi": "52-05",
     "nom": "Code de la route"},
    {"motifs": [r"code\s+de\s+la\s+nationalit[ée]"], "loi": "1-58-250",
     "nom": "Code de la nationalité"},
    {"motifs": [r"code\s+des\s+douanes"], "loi": "1-77-339",
     "nom": "Code des douanes"},
    {"motifs": [r"code\s+des\s+assurances"], "loi": "17-99",
     "nom": "Code des assurances"},
    {"motifs": [r"code\s+des\s+droits\s+r[ée]els"], "loi": "39-08",
     "nom": "Code des droits réels"},
    {"motifs": [r"code\s+des\s+habous"], "loi": "1-09-236",
     "nom": "Code des habous"},
    {"motifs": [r"code\s+de\s+la\s+s[ée]curit[ée]\s+sociale"],
     "loi": "1-72-184", "nom": "Code de la sécurité sociale"},
    {"motifs": [r"code\s+de\s+la\s+couverture\s+m[ée]dicale"],
     "loi": "65-00", "nom": "Code de la couverture médicale"},
    {"motifs": [r"code\s+de\s+recouvrement"], "loi": "15-97",
     "nom": "Code de recouvrement"},
    {"motifs": [r"code\s+de\s+la\s+presse"], "loi": "88-13",
     "nom": "Code de la presse"},
    {"motifs": [r"code\s+des\s+juridictions\s+financi[èe]res"],
     "loi": "62-99", "nom": "Code des juridictions financières"},
    {"motifs": [r"code\s+du\s+m[ée]dicament"], "loi": "17-04",
     "nom": "Code du médicament"},
    {"motifs": [r"code\s+g[ée]n[ée]ral\s+des\s+imp[ôo]ts"],
     "loi": "CGI", "nom": "CGI"},
    # Codes reconnus mais non mappes : ils reinitialisent la loi
    # courante (reset + ecart, pas de lien).
    {"motifs": [r"code\s+(?:de|du)\s+commerce\s+maritime"],
     "loi": None,
     "nom": "Code de commerce maritime"},
    {"motifs": [r"code\s+civil"], "loi": None, "nom": "Code civil"},
    {"motifs": [r"code\s+[ée]lectoral"], "loi": None,
     "nom": "Code électoral"},
    {"motifs": [
        r"code\s+de\s+d[ée]ontologie\s+m[ée]dicale",
        r"code\s+de\s+d[ée]ontologie\s+des\s+m[ée]decins",
     ], "loi": None, "nom": "Code de déontologie médicale"},
    {"motifs": [r"code\s+des\s+investissements\s+agricoles"],
     "loi": None, "nom": "Code des investissements agricoles"},
    {"motifs": [r"code\s+des\s+devoirs\s+professionnels"],
     "loi": None, "nom": "Code des devoirs professionnels"},
    # Code etranger : le Code de procedure penale algerien n'est
    # pas le Code de procedure penale marocain (loi 22-01).
    {"motifs": [r"code\s+de\s+proc[ée]dure\s+p[ée]nale\s+alg[ée]rien"],
     "loi": None, "nom": "Code de procédure pénale algérien"},
]
RE_CODE_NOMME = re.compile(
    "|".join(
        "(?P<c{0}>{1})".format(i, "|".join(entree["motifs"]))
        for i, entree in enumerate(ENTREES_CODES)
    ),
    re.IGNORECASE,
)
# Sigles usuels en capitales seulement : "doc" minuscule
# apparait dans des URL et des noms de fichiers, jamais comme
# sigle du DOC. "CPC" = Code de procedure civile (decision par
# question, voir loi_pour_cpc), "CPP" = Code de procedure penale
# (loi 22-01), "CP" = Code penal (dahir 1-59-413). Le sigle nu
# "CPP" vise toujours le code marocain dans ce corpus ; le code
# algerien est toujours ecrit en toutes lettres (entree non
# mappee).
SIGLES_CODES = {
    "DOC": {"motifs": [], "loi": "DOC", "nom": "DOC"},
    "CGI": {"motifs": [], "loi": "CGI", "nom": "CGI"},
    "CPC": {
        "motifs": [], "cpc": True, "loi": "CPC",
        "nom": "Code de procédure civile",
    },
    "CPP": {
        "motifs": [], "loi": "22-01",
        "nom": "Code de procédure pénale",
    },
    "CP": {
        "motifs": [], "loi": "1-59-413", "nom": "Code pénal",
    },
}
RE_SIGLE_CODE = re.compile(r"\b(CPC|CPP|CP|DOC|CGI)\b")
# Mention de code generique ("Code des valeurs mobilieres", ...):
# tout code nomme fixe la loi courante, meme non mappe. Le
# generique ne retient que les mentions sans chevauchement avec
# un motif explicite (voir evenements_code).
RE_CODE_GENERIQUE = re.compile(
    r"\bcode\s+(?:du\s+|de\s+la\s+|de\s+|des\s+)"
    r"[a-zàâéèêëîïôöùûüç]+(?:['’][a-zàâéèêëîïôöùûüç]+)?"
    r"(?:\s+[a-zàâéèêëîïôöùûüç]+"
    r"(?:['’][a-zàâéèêëîïôöùûüç]+)?){0,3}",
    re.IGNORECASE,
)


def evenements_code(ligne):
    """Mentions de codes dans une ligne.

    Renvoie une liste de (debut, fin, texte, entree) ou entree est
    un dict de ENTREES_CODES, un dict {"loi": "DOC"/"CGI", ...}
    pour un sigle, ou None pour un code generique non mappe. Les
    motifs explicites priment ; le generique et les sigles ne
    retiennent que les mentions sans chevauchement avec un motif
    explicite deja trouve.
    """
    trouves = []
    for trouve in RE_CODE_NOMME.finditer(ligne):
        numero = int(trouve.lastgroup[1:])
        trouves.append((
            trouve.start(), trouve.end(), trouve.group(0),
            ENTREES_CODES[numero],
        ))
    for trouve in RE_SIGLE_CODE.finditer(ligne):
        sigle = trouve.group(1)
        if any(trouve.start() < fin and debut < trouve.end()
               for debut, fin, _, _ in trouves):
            continue
        trouves.append((
            trouve.start(), trouve.end(), trouve.group(0),
            dict(SIGLES_CODES[sigle]),
        ))
    for trouve in RE_CODE_GENERIQUE.finditer(ligne):
        if any(trouve.start() < fin and debut < trouve.end()
               for debut, fin, _, _ in trouves):
            continue
        trouves.append((
            trouve.start(), trouve.end(), trouve.group(0), None,
        ))
    trouves.sort(key=lambda e: e[0])
    return trouves

RE_LOI = re.compile(
    r"\b(loi organique|loi|d[ée]cret|dahir|arr[êe]t[ée])\s+"
    r"(?:n[°o]\s*)?([0-9][0-9.\-]*)",
    re.IGNORECASE,
)
RE_CONSTITUTION = re.compile(
    r"\bconstitution\s+de\s+(\d{4})", re.IGNORECASE
)
# "Constitution" nue (majuscule, sans "de 2011") : vise la
# Constitution de 2011. La minuscule ne compte pas
# ("constitution de partie civile", "constitution du dossier").
# Ne se declenche pas quand "de 2011" suit (la forme avec
# annee prime, un seul evenement).
RE_CONSTITUTION_NUE = re.compile(
    r"\bConstitution\b(?!\s+de\s+\d{4})"
)
# Marqueur d'article : "article(s)" ou "art." (avec ou sans
# point). Le segment capture est tempere : il s'arrete avant un
# autre marqueur "art." / "article" sur la meme ligne, pour ne
# pas avaler la reference suivante.
RE_ARTICLE = re.compile(
    r"\b(?:articles?|art\.?)\s+"
    r"([0-9](?:(?!\b(?:articles?|art\.?)\b)[^.;\n]){0,99})",
    re.IGNORECASE,
)
# Loi citee juste apres un numero d'article : "article 19 de la
# loi n° 70-03", "article 19 du dahir n° 1-59-413", "article 19
# du décret n° 2-22-431", "article 140 de la Constitution".
# Groupe 1 = type (dont "constitution"), groupe 2 = numero.
RE_LOI_APRES_ARTICLE = re.compile(
    r"\s*(de\s+la\s+loi\s+organique|de\s+la\s+loi|du\s+d[ée]cret|"
    r"du\s+dahir(?:-loi)?|de\s+la\s+constitution)"
    r"(?:\s+(?:n[°o]\s*)?([0-9][0-9.\-]*)?)?",
    re.IGNORECASE,
)
# Preposition avant un code nomme qui suit des numeros
# d'article ("art. 79 et 80 du DOC", "article 609 du Code
# pénal"). Sert a _code_apres_article. "et suivants" peut
# s'intercaler entre les numeros et la preposition ("art. 37
# et suivants du Code de procedure civile") ; le "et" est
# souvent deja consomme par l'analyse des numeros, le reste
# commence alors par "suivants".
RE_PREPOSITION_CODE = re.compile(
    r"^\s*(?:(?:et\s+)?suivants?\s+)?(du|de\s+la|des|de)\s+",
    re.IGNORECASE,
)


def loi_pour_cpc(decision_cpc):
    """Loi d'une mention "Code de procedure civile" selon la
    decision par question. "41-90" = ancien CPC : on lie vers le
    dahir 1-74-447, jamais vers la loi 41-90 (loi sur les
    tribunaux administratifs, dahir 1-91-225 ; administratif Q15,
    correction du 2026-11-17). Defaut et "58-25" = loi 58-25."""
    if decision_cpc == "41-90":
        return (
            "1-74-447",
            "Ancien Code de procédure civile (dahir 1-74-447)",
        )
    return (
        "58-25",
        "Code de procédure civile (loi 58-25)",
    )


def _code_apres_article(reste):
    """Code nomme qui suit directement des numeros d'article.

    Renvoie (texte, entree) comme evenements_code, ou None si le
    reste ne commence pas par une preposition suivie d'un code
    explicite, ni par un sigle nu ("art. 89 CPC", "art. 5 CPP").
    Le generique est ignore ici : "art. 5 du Code de conduite"
    ne doit pas ecraser une loi citee avant. Un code explicite
    non mappe (ex. Code civil) renvoie bien une entree a loi
    None : il annule le lien, comme dans la branche code.
    """
    preposition = RE_PREPOSITION_CODE.match(reste)
    if preposition:
        trouves = evenements_code(reste[preposition.end():])
        if trouves:
            debut, _fin, texte, entree = trouves[0]
            if debut == 0 and entree is not None:
                return texte, entree
    sigle = re.match(r"\s*(CPC|CPP|CP|DOC|CGI)\b", reste)
    if sigle is not None:
        return sigle.group(0).strip(), dict(SIGLES_CODES[sigle.group(1)])
    return None
RE_BO = re.compile(
    r"BO\s*(?:\([^)]*\))?\s*n[°o]\s*([0-9]+(?:\s*(?:bis|ter))?)"
    r"\s+du\s+(\d{1,2})\s+([a-zàâéèêëîïôöùûüç]+)\s+(\d{4})",
    re.IGNORECASE,
)
RE_BO_PAGE = re.compile(r",\s*p\.\s*([0-9]+)")
RE_DATE_CONSTITUTION = re.compile(
    r"Date de constitution[^0-9]*(\d{4})-(\d{2})-(\d{2})"
)
RE_ENTETE_QUESTION = re.compile(r"^###\s+(Q[A-C]?\d+|D[A-C]?\d+)\.\s*(.*)$")
RE_MARQUEUR_POINT = re.compile(r"^\*\*(\d)\.\s*(.*?)\*\*\s*(.*)$")
RE_TITRE = re.compile(r"^#\s+(.*)$", re.MULTILINE)


def normaliser_texte(cle):
    """Minuscules, sans accents, sans caracteres non alphanumeriques."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFD", cle)
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", sans_accents.lower())


def normaliser_numero_loi(numero):
    """Normalise un numero de loi : separateurs unifies, zeros
    initiaux supprimes par segment. Ex : 07-03 devient 7-3,
    1.26.64 devient 1-26-64."""
    segments = [s for s in re.split(r"[-.]", numero.strip()) if s != ""]
    try:
        return "-".join(str(int(s)) for s in segments)
    except ValueError:
        return "-".join(segments)


# Nombre maximal d'articles par loi, verifie contre
# preparation-d3-travail/articles_codes.json et
# preparation-d3-table.md (section 4). Au-dela, ou numero 0 :
# article hors plage, non lie. Les cles sont normalisees comme
# les numeros cites (voir normaliser_numero_loi).
_MAX_ARTICLES_BRUT = {
    "65-99": 589, "15-95": 798, "70-03": 400, "58-25": 644,
    "22-01": 757, "1-59-413": 612, "DOC": 1250, "52-05": 318,
    "1-58-250": 46, "1-77-339": 306, "17-99": 339, "39-08": 334,
    "1-09-236": 170, "1-72-184": 86, "65-00": 149, "15-97": 164,
    "88-13": 126, "62-99": 249, "17-04": 159,
}
MAX_ARTICLES = {
    normaliser_numero_loi(k): v for k, v in _MAX_ARTICLES_BRUT.items()
}


def numero_base_article(article_numero):
    """Numero de base d'un article : "429" pour "429-1", "66"
    pour "66-2". Renvoie None si illisible."""
    try:
        return int(str(article_numero).split("-")[0])
    except (ValueError, IndexError):
        return None


def article_hors_plage(loi_numero, article_numero):
    """Vrai si le numero est hors plage pour sa loi : numero 0,
    ou numero de base superieur au maximum connu. Les lois sans
    maximum connu (ex. loi 41-90, Constitution) ne sont pas
    controlees."""
    base = numero_base_article(article_numero)
    if base is None:
        return False
    if base == 0:
        return True
    maximum = MAX_ARTICLES.get(loi_numero)
    if maximum is None:
        return False
    return base > maximum


# Donnees d'import : corpus/data/ (a cote de l'application corpus).
CHEMIN_DONNEES_CORPUS = Path(__file__).resolve().parents[2] / "data"


def _lire_json_donnees(chemin):
    """Contenu JSON d'un fichier de donnees, ou None si absent ou
    illisible. L'absence d'un fichier de donnees n'est pas une
    erreur : l'import continue avec des donnees vides."""
    try:
        return json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def charger_doc_abroges(chemin=None):
    """Numeros des articles DOC abroges, depuis
    corpus/data/doc_abroges.json (cle "abroges", liste de numeros
    en chaines). Ensemble vide si le fichier est absent."""
    donnees = _lire_json_donnees(
        chemin or CHEMIN_DONNEES_CORPUS / "doc_abroges.json"
    )
    if not isinstance(donnees, dict):
        return set()
    abroges = donnees.get("abroges")
    if not isinstance(abroges, list):
        return set()
    return {str(n).strip() for n in abroges if str(n).strip()}


def charger_cpc_decisions(chemin=None):
    """Decisions CPC par question, depuis
    corpus/data/cpc_decisions.json (cle "decisions", liste
    d'objets {domaine, numero, decision, motif}). Renvoie un dict
    (slug de domaine, numero de question) vers decision
    ("41-90", "58-25" ou "ambigu"). Dict vide si absent."""
    donnees = _lire_json_donnees(
        chemin or CHEMIN_DONNEES_CORPUS / "cpc_decisions.json"
    )
    if not isinstance(donnees, dict):
        return {}
    decisions = donnees.get("decisions")
    if not isinstance(decisions, list):
        return {}
    resultat = {}
    for entree in decisions:
        if not isinstance(entree, dict):
            continue
        domaine = entree.get("domaine")
        decision = entree.get("decision")
        if not domaine or decision not in ("41-90", "58-25", "ambigu"):
            continue
        try:
            numero = int(entree.get("numero"))
        except (TypeError, ValueError):
            continue
        resultat[(str(domaine), numero)] = decision
    return resultat


def charger_attributions_hors_plage(chemin=None):
    """Re-attributions decidees par question, depuis
    corpus/data/attributions_hors_plage.json (cle
    "attributions", liste d'objets {domaine, numero, article,
    loi_numero, loi_nom, motif}). Renvoie un dict (slug de
    domaine, numero de question, numero d'article) vers
    (numero de loi normalise, nom de loi). Dict vide si le
    fichier est absent."""
    donnees = _lire_json_donnees(
        chemin or CHEMIN_DONNEES_CORPUS / "attributions_hors_plage.json"
    )
    if not isinstance(donnees, dict):
        return {}
    entrees = donnees.get("attributions")
    if not isinstance(entrees, list):
        return {}
    resultat = {}
    for entree in entrees:
        if not isinstance(entree, dict):
            continue
        domaine = entree.get("domaine")
        loi_numero = entree.get("loi_numero")
        loi_nom = entree.get("loi_nom")
        article = entree.get("article")
        if not domaine or not loi_numero or not loi_nom or not article:
            continue
        try:
            numero = int(entree.get("numero"))
        except (TypeError, ValueError):
            continue
        resultat[(str(domaine), numero, str(article).strip())] = (
            normaliser_numero_loi(str(loi_numero)),
            str(loi_nom),
        )
    return resultat


def titre_fr(nom):
    """Casse de titre francaise : premiere lettre de chaque mot en
    capitale, sauf les petits mots, sigles conserves."""
    if not nom:
        return nom
    if not nom.isupper():
        return nom
    mots = nom.lower().split(" ")
    resultat = []
    for i, mot in enumerate(mots):
        haut = mot.upper()
        if haut in SIGLES:
            resultat.append(haut)
        elif i > 0 and mot in MOTS_MINUSCULES:
            resultat.append(mot)
        else:
            resultat.append(mot[:1].upper() + mot[1:])
    return " ".join(resultat)


def extraire_nom_domaine(premiere_ligne, slug):
    """Nom du domaine tire du titre du fichier."""
    titre = premiere_ligne.strip().lstrip("#").strip()
    titre = re.sub(r"^Mizane\s*[,:\-]\s*", "", titre, flags=re.IGNORECASE)
    titre = re.sub(r"^Phase\s+0[a-e]?\s*[:,\-]?\s*", "", titre,
                   flags=re.IGNORECASE)
    titre = re.sub(r"^Corpus\s*", "", titre, flags=re.IGNORECASE)
    titre = re.split(r"\s*\(\s*", titre, maxsplit=1)[0]
    titre = re.sub(r"\s*:\s*\d+\s+questions?\s*$", "", titre,
                   flags=re.IGNORECASE)
    titre = titre.strip(" :,-")
    if not titre:
        return slug.replace("-", " ").title()
    return titre_fr(titre)


def extraire_date_constitution(texte):
    """Date de constitution du fichier, ou None si illisible."""
    trouve = RE_DATE_CONSTITUTION.search(texte)
    if not trouve:
        return None
    try:
        return date(
            int(trouve.group(1)), int(trouve.group(2)), int(trouve.group(3))
        )
    except ValueError:
        return None


def decouper_questions(texte):
    """Decoupe un fichier en blocs de questions.

    Renvoie une liste de dictionnaires : etiquette (Qn ou Dn),
    intitule, points (dict numero de point vers texte), numeros
    (ensemble des numeros de points presents). Les blocs sans
    point 1 (notes de doctrine en prose) sont renvoyes aussi, avec
    un dictionnaire de points vide : c'est l'appelant qui decide
    de ne pas les importer.
    """
    lignes = texte.split("\n")
    blocs = []
    courant = None

    def clore():
        nonlocal courant
        if courant is not None:
            blocs.append(courant)
            courant = None

    for ligne in lignes:
        entete = RE_ENTETE_QUESTION.match(ligne)
        if entete:
            clore()
            intitule = entete.group(2).strip()
            intitule = re.sub(r"^\[DOCTRINE\]\s*", "", intitule)
            courant = {
                "etiquette": entete.group(1),
                "intitule": intitule,
                "lignes": [],
            }
            continue
        if ligne.startswith("## ") and courant is not None:
            clore()
            continue
        if ligne.startswith("### ") and courant is not None:
            # Sous-section (inventaire, ecarts, ...) : elle clot la
            # question courante et n'est pas une question.
            clore()
            continue
        if courant is not None:
            courant["lignes"].append(ligne)
    clore()

    for bloc in blocs:
        points = {}
        numero_courant = None
        tampon = []
        for ligne in bloc["lignes"]:
            marqueur = RE_MARQUEUR_POINT.match(ligne)
            if marqueur:
                if numero_courant is not None:
                    texte_point = "\n".join(tampon).strip()
                    if numero_courant not in points:
                        points[numero_courant] = texte_point
                    else:
                        points["__duplique_" + numero_courant] = texte_point
                numero_courant = marqueur.group(1)
                tampon = []
                reste = marqueur.group(3).strip()
                if reste:
                    tampon.append(reste)
            elif numero_courant is not None:
                tampon.append(ligne)
        if numero_courant is not None:
            texte_point = "\n".join(tampon).strip()
            if numero_courant not in points:
                points[numero_courant] = texte_point
            else:
                points["__duplique_" + numero_courant] = texte_point
        bloc["points"] = {
            k: v for k, v in points.items() if not k.startswith("__duplique_")
        }
        bloc["points_dupliques"] = [
            k.replace("__duplique_", "") for k in points
            if k.startswith("__duplique_")
        ]
        bloc["numeros"] = set(bloc["points"].keys())
        del bloc["lignes"]
    return blocs


def numeros_apres_art(segment):
    """Extrait les numeros d'article qui suivent un "art.".

    Gere les listes (135 et 136), les enumerations (77, 78, 79), les
    plages (1 a 4, 607-3 a 607-11) et les precisions entre
    parentheses entre deux numeros. S'arrete au premier mot qui
    n'est ni un nombre, ni une virgule, ni "et", ni "a". Deux
    nombres ne sont pas des articles : une annee citee apres un
    numero ("art. 141, 1959", arret de l'enumeration) et un
    montant ecrit avec des espaces de milliers ("200 a 1 000
    dirhams", "5 000 a 50 000 dirhams"). Un montant participe a
    l'analyse des plages (pour ne pas couper "200 a 1 000" en
    "200 a 1" puis "0") mais n'est jamais lie : une plage dont
    une borne est un montant est une plage de montants, pas une
    plage d'articles. Renvoie (numeros, plage_trop_large, fin)
    ou numeros est une liste de chaines normalisees,
    plage_trop_large un booleen et fin la position ou l'analyse
    s'est arretee dans le segment.
    """
    numeros = []
    plage_trop_large = False
    position = 0
    longueur = len(segment)
    en_attente_plage = False
    # Dernier nombre analyse : (valeur, reel). Un montant
    # (espaces de milliers) a reel False : il sert de borne de
    # plage mais n'est jamais ajoute a numeros.
    precedent = None

    def ajouter(numero):
        nonlocal precedent
        numeros.append(numero)
        precedent = (numero, True)

    def ajouter_plage(debut, fin):
        nonlocal plage_trop_large
        prefixe_debut, _, suffixe_debut = debut.partition("-")
        prefixe_fin, _, suffixe_fin = fin.partition("-")
        if suffixe_debut and suffixe_fin and prefixe_debut == prefixe_fin:
            try:
                bas, haut = int(suffixe_debut), int(suffixe_fin)
            except ValueError:
                ajouter(fin)
                return
            if haut - bas > 200:
                plage_trop_large = True
                return
            for n in range(bas, haut + 1):
                numeros.append(prefixe_debut + "-" + str(n))
            return
        if not suffixe_debut and not suffixe_fin:
            try:
                bas, haut = int(debut), int(fin)
            except ValueError:
                ajouter(fin)
                return
            if haut - bas > 200:
                plage_trop_large = True
                return
            for n in range(bas, haut + 1):
                numeros.append(str(n))
            return
        ajouter(fin)

    while position < longueur:
        parenthese = re.match(r"\s*\([^)]*\)\s*", segment[position:])
        if parenthese:
            position += parenthese.end()
            continue
        separateur = re.match(r"\s*(?:,|et|à|a)\s*", segment[position:])
        if separateur:
            texte_sep = separateur.group(0)
            if "à" in texte_sep or re.search(r"\ba\b", texte_sep):
                en_attente_plage = True
            position += separateur.end()
            continue
        nombre = re.match(
            r"\s*(\d+(?:-\d+)?)(?:er|e|ème|eme)?\b", segment[position:]
        )
        if not nombre:
            break
        brut = nombre.group(1)
        avance = nombre.end()
        est_montant = False
        if "-" not in brut:
            # Espaces de milliers : "1 000", "50 000", "2 000 000".
            # Un numero d'article ne s'ecrit jamais avec un espace
            # a l'interieur ; un tel nombre est un montant.
            while True:
                milliers = re.match(
                    r" (\d{3})(?!\d)", segment[position + avance:]
                )
                if not milliers:
                    break
                brut = str(
                    int(brut) * 1000 + int(milliers.group(1))
                )
                avance += milliers.end()
                est_montant = True
        if "-" in brut:
            debut, _, fin = brut.partition("-")
            numero = str(int(debut)) + "-" + str(int(fin))
        else:
            numero = str(int(brut))
        if (
            not est_montant
            and "-" not in brut
            and len(brut) == 4
            and 1500 <= int(brut) <= 2999
            and precedent is not None
        ):
            # Annee citee apres un numero d'article ("art. 141,
            # 1959") : ce n'est pas un article, fin de
            # l'enumeration. Un numero a quatre chiffres sous 1500
            # reste un article possible (DOC, max 1250).
            break
        if en_attente_plage and precedent is not None:
            precedent_valeur, precedent_reel = precedent
            if precedent_reel:
                numeros.pop()
            if est_montant or not precedent_reel:
                # Plage de montants, pas une plage d'articles :
                # rien a lier, pas d'ecart de plage trop large.
                pass
            else:
                ajouter_plage(precedent_valeur, numero)
            precedent = (
                (numeros[-1], True) if numeros else None
            )
            en_attente_plage = False
        elif est_montant:
            precedent = (numero, False)
        else:
            ajouter(numero)
        position += avance
    return numeros, plage_trop_large, position


def extraire_references_point2(
    texte_point2, domaine_slug=None, numero_question=None,
    cpc_decisions=None, attributions=None,
):
    """Extrait les references loi + article du point 2.

    Renvoie (articles, ecarts) ou articles est une liste de
    dictionnaires (loi_numero, loi_nom, article_numero, bo_numero,
    bo_date, bo_page) et ecarts une liste de paires
    (categorie, detail). domaine_slug et numero_question servent
    aux decisions CPC par question (cpc_decisions : dict
    (slug, numero) vers "41-90", "58-25" ou "ambigu") et aux
    re-attributions par question (attributions : dict
    (slug, numero, article) vers (loi_numero, loi_nom)) ; sans
    decision, une mention "Code de procedure civile" donne la
    loi 58-25 par defaut. Une re-attribution ne s'applique que
    si la loi courante est absente ou hors plage pour le numero :
    elle ne redirige jamais une attribution correcte.
    """
    articles = []
    vus = set()
    ecarts = []
    loi_courante = None
    loi_courante_via_cpc = False
    bo_par_loi = {}
    cpc_decisions = cpc_decisions or {}
    attributions = attributions or {}
    decision_cpc = None
    numero_question_int = None
    if domaine_slug is not None and numero_question is not None:
        try:
            numero_question_int = int(numero_question)
        except (TypeError, ValueError):
            numero_question_int = None
        decision_cpc = cpc_decisions.get(
            (domaine_slug, numero_question_int)
        )
    cpc_ambigu = decision_cpc == "ambigu"

    def lier_article(loi_numero, loi_nom, numero_article):
        """Lie un article sauf s'il est hors plage pour sa loi
        (ecart) ou deja lie. Renvoie True si l'article est lie."""
        if article_hors_plage(loi_numero, numero_article):
            ecarts.append((
                "article hors plage, non lie",
                "loi " + loi_numero + ", art. " + numero_article,
            ))
            return False
        cle = (loi_numero, numero_article)
        if cle in vus:
            return False
        vus.add(cle)
        bo = bo_par_loi.get(loi_numero, {})
        articles.append({
            "loi_numero": loi_numero,
            "loi_nom": loi_nom,
            "article_numero": numero_article,
            "bo_numero": bo.get("bo_numero", ""),
            "bo_date": bo.get("bo_date"),
            "bo_page": bo.get("bo_page", ""),
        })
        return True

    for ligne in texte_point2.split("\n"):
        if not ligne.strip():
            loi_courante = None
            loi_courante_via_cpc = False
            continue
        evenements = []
        for trouve in RE_LOI.finditer(ligne):
            evenements.append((trouve.start(), "loi", trouve))
        for trouve in RE_CONSTITUTION.finditer(ligne):
            evenements.append((trouve.start(), "constitution", trouve))
        for trouve in RE_CONSTITUTION_NUE.finditer(ligne):
            evenements.append(
                (trouve.start(), "constitution_nue", trouve)
            )
        for debut, _fin, texte_code, entree in evenements_code(ligne):
            evenements.append((debut, "code", (texte_code, entree)))
        for trouve in RE_ARTICLE.finditer(ligne):
            evenements.append((trouve.start(), "article", trouve))
        evenements.sort(key=lambda e: e[0])

        for _, nature, trouve in evenements:
            if nature == "loi":
                type_loi = trouve.group(1).lower()
                numero = normaliser_numero_loi(trouve.group(2))
                affichage = trouve.group(0).strip()
                if type_loi in ("dahir", "arrêté", "arrete"):
                    if loi_courante is None:
                        loi_courante = (numero, affichage)
                        loi_courante_via_cpc = False
                else:
                    loi_courante = (numero, affichage)
                    loi_courante_via_cpc = False
                bo = RE_BO.search(ligne)
                if bo and loi_courante is not None:
                    bo_par_loi[loi_courante[0]] = (
                        _extraire_bo(bo, ligne)
                    )
            elif nature == "constitution":
                annee = trouve.group(1)
                loi_courante = (
                    "Constitution " + annee,
                    "Constitution de " + annee,
                )
                loi_courante_via_cpc = False
                bo = RE_BO.search(ligne)
                if bo:
                    bo_par_loi[loi_courante[0]] = _extraire_bo(bo, ligne)
            elif nature == "constitution_nue":
                loi_courante = (
                    "Constitution 2011",
                    "Constitution de 2011",
                )
                loi_courante_via_cpc = False
                bo = RE_BO.search(ligne)
                if bo:
                    bo_par_loi[loi_courante[0]] = _extraire_bo(bo, ligne)
            elif nature == "code":
                texte_code, entree = trouve
                if entree is None or entree["loi"] is None:
                    loi_courante = None
                    loi_courante_via_cpc = False
                    ecarts.append((
                        "code nomme sans numero de loi",
                        texte_code,
                    ))
                    continue
                if entree.get("cpc"):
                    # Decision "41-90" = ancien CPC. La loi 41-90
                    # est la loi sur les tribunaux administratifs
                    # (dahir 1-91-225) ; l'ancien CPC est le
                    # dahir 1-74-447 du 28 septembre 1974
                    # (administratif Q15, correction du
                    # 2026-11-17). On ne lie jamais vers "41-90".
                    loi_courante = loi_pour_cpc(decision_cpc)
                    loi_courante_via_cpc = True
                else:
                    loi_courante = (
                        normaliser_numero_loi(entree["loi"]),
                        entree["nom"],
                    )
                    loi_courante_via_cpc = False
            elif nature == "article":
                segment = trouve.group(1)
                numeros, trop_large, fin = numeros_apres_art(segment)
                if trop_large:
                    ecarts.append((
                        "plage d'articles trop large, non developpee",
                        segment[:60],
                    ))
                loi_cible = loi_courante
                via_cpc = loi_courante_via_cpc
                apres = RE_LOI_APRES_ARTICLE.match(segment[fin:fin + 60])
                if apres:
                    type_loi = apres.group(1).lower()
                    numero_loi = apres.group(2)
                    if "constitution" in type_loi:
                        loi_cible = ("Constitution 2011", "Constitution")
                        via_cpc = False
                    elif numero_loi:
                        loi_cible = (
                            normaliser_numero_loi(numero_loi),
                            apres.group(0).strip(),
                        )
                        via_cpc = False
                    if loi_cible is not None:
                        loi_courante = loi_cible
                        loi_courante_via_cpc = via_cpc
                else:
                    code_apres = _code_apres_article(
                        segment[fin:fin + 60]
                    )
                    if code_apres is not None:
                        _texte_code, entree = code_apres
                        if entree["loi"] is None:
                            loi_cible = None
                            via_cpc = False
                        elif entree.get("cpc"):
                            loi_cible = loi_pour_cpc(decision_cpc)
                            via_cpc = True
                        else:
                            loi_cible = (
                                normaliser_numero_loi(entree["loi"]),
                                entree["nom"],
                            )
                            via_cpc = False
                        loi_courante = loi_cible
                        loi_courante_via_cpc = via_cpc
                # Re-attributions decidees par question : un
                # numero re-attribue est lie a la loi indiquee
                # quand la loi courante est absente ou hors plage
                # pour lui ; les autres numeros suivent le chemin
                # normal, sans changer les categories d'ecart.
                attribues = []
                restants = []
                for numero_article in numeros:
                    attribution = None
                    if numero_question_int is not None:
                        attribution = attributions.get(
                            (domaine_slug, numero_question_int,
                             numero_article)
                        )
                    if attribution is not None and (
                        loi_cible is None
                        or article_hors_plage(
                            loi_cible[0], numero_article
                        )
                    ):
                        attribues.append(
                            (numero_article, attribution)
                        )
                    else:
                        restants.append(numero_article)
                for numero_article, attribution in attribues:
                    lier_article(
                        attribution[0], attribution[1],
                        numero_article,
                    )
                numeros = restants
                if loi_cible is None:
                    if numeros:
                        ecarts.append((
                            "article sans loi identifiable",
                            "art. " + ", ".join(numeros[:5]),
                        ))
                    continue
                if cpc_ambigu and via_cpc:
                    if numeros:
                        ecarts.append((
                            "CPC ambigu, en attente avocat",
                            "art. " + ", ".join(numeros[:5]),
                        ))
                    continue
                for numero_article in numeros:
                    lier_article(
                        loi_cible[0], loi_cible[1], numero_article
                    )
    return articles, ecarts


def synchroniser_question_depuis_articles_extraits(question, articles_extraits):
    """Applique la synchronisation protegee directement sur les ArticleBO (ou ids)
    produits par extraire_references_point2 + resolution/creation d'ArticleBO."""
    return synchroniser_liaisons_question_protegees(question, articles_extraits)


def _extraire_bo(trouve, ligne):
    """BO numero, date et page a partir d'une correspondance RE_BO."""
    mois = MOIS_FR.get(
        unicodedata.normalize(
            "NFD", trouve.group(3).lower()
        ).encode("ascii", "ignore").decode("ascii")
    )
    bo_date = None
    if mois:
        try:
            bo_date = date(
                int(trouve.group(4)), mois, int(trouve.group(2))
            )
        except ValueError:
            bo_date = None
    page = ""
    apres = RE_BO_PAGE.search(ligne, trouve.end())
    if apres:
        page = apres.group(1)
    return {
        "bo_numero": trouve.group(1).strip(),
        "bo_date": bo_date,
        "bo_page": page,
    }


def lire_attendus_maquette(chemin_maquette):
    """Effectifs attendus par domaine d'apres la maquette.

    Renvoie un dict nom de domaine vers nombre de questions, ou un
    dict vide si la maquette est absente ou illisible.
    """
    if not chemin_maquette or not chemin_maquette.exists():
        return {}
    import html as module_html

    texte = chemin_maquette.read_text(encoding="utf-8")
    cartes = re.findall(
        r'class="domain-card"[^>]*>.*?<h3[^>]*>(.*?)</h3>'
        r'.*?<span class="domain-count"[^>]*>(\d+) questions',
        texte, re.S,
    )
    return {
        module_html.unescape(nom): int(total) for nom, total in cartes
    }


# Mots vides retires avant de comparer deux noms de domaine.
MOTS_VIDES_JETONS = {
    "de", "des", "du", "et", "a", "la", "le", "les", "en", "pour",
    "sur", "au", "aux", "ou", "dans", "par", "ce", "qui", "se",
    "un", "une", "que", "d", "l", "et",
}


def jetons(nom):
    """Jeu de mots significatifs d'un nom de domaine."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFD", nom)
        if unicodedata.category(c) != "Mn"
    )
    mots = re.split(r"[^a-z0-9]+", sans_accents.lower())
    return {mot for mot in mots if mot and mot not in MOTS_VIDES_JETONS}


def attendu_pour_domaine(nom_domaine, slug, attendus):
    """Nombre de questions attendu pour un domaine, ou None.

    Comparaison par jeux de mots significatifs : egalite exacte
    d'abord, puis inclusion (le jeu le plus precis gagne), puis
    surcharges manuelles pour les noms trop differents.
    """
    if not attendus:
        return None
    jetons_domaine = jetons(nom_domaine)
    for nom, total in attendus.items():
        if jetons(nom) == jetons_domaine:
            return total
    candidats = []
    for nom, total in attendus.items():
        jetons_maquette = jetons(nom)
        if not jetons_maquette or not jetons_domaine:
            continue
        if jetons_maquette <= jetons_domaine:
            taille = len(jetons_maquette)
        elif jetons_domaine <= jetons_maquette:
            taille = len(jetons_domaine)
        else:
            continue
        import difflib

        ratio = difflib.SequenceMatcher(
            None, normaliser_texte(nom), normaliser_texte(nom_domaine)
        ).ratio()
        candidats.append((taille, ratio, total))
    if candidats:
        candidats.sort(key=lambda c: (-c[0], -c[1]))
        return candidats[0][2]
    for nom, total in attendus.items():
        if SURCHARGES_MAQUETTE.get(normaliser_texte(nom)) == slug:
            return total
    return None


def nouvelles_stats():
    return {
        "fichiers_lus": 0,
        "domaines_crees": 0,
        "domaines_maj": 0,
        "questions_creees": 0,
        "questions_maj": 0,
        "articles_crees": 0,
        "articles_existants": 0,
        "articles_distincts_trouves": 0,
        "articles_orphelins_supprimes": 0,
        "questions_sans_article": 0,
        "questions_sans_point8": [],
        "blocs_sans_point1": [],
        "tirets_cadratins": 0,
        "tirets_demi_cadratins": 0,
        "ecarts_categories": Counter(),
        "ecarts_exemples": [],
        "par_domaine": [],
    }


def noter_ecart(stats, categorie, exemple=None):
    stats["ecarts_categories"][categorie] += 1
    if exemple is None:
        return
    par_categorie = stats.setdefault("ecarts_exemples_par_categorie", Counter())
    if par_categorie[categorie] >= 15:
        return
    par_categorie[categorie] += 1
    if len(stats["ecarts_exemples"]) < 100:
        stats["ecarts_exemples"].append(categorie + " : " + exemple)


def executer_import(
    chemins, dry_run=False, chemin_maquette=None,
    chemin_doc_abroges=None, chemin_cpc_decisions=None,
    chemin_attributions=None,
):
    """Importe les fichiers donnes. Renvoie le dictionnaire de stats."""
    stats = nouvelles_stats()
    attendus = lire_attendus_maquette(chemin_maquette)
    doc_abroges = charger_doc_abroges(chemin_doc_abroges)
    decisions_cpc = charger_cpc_decisions(chemin_cpc_decisions)
    attributions = charger_attributions_hors_plage(chemin_attributions)
    cache_articles = {}
    paires_distinctes = set()

    for chemin in chemins:
        texte = chemin.read_text(encoding="utf-8")
        stats["fichiers_lus"] += 1
        slug = chemin.name[len("phase0-"):-len("-corpus.md")]
        premiere_ligne = texte.split("\n", 1)[0]
        nom_domaine = extraire_nom_domaine(premiere_ligne, slug)
        date_constitution = extraire_date_constitution(texte)
        if date_constitution is None:
            noter_ecart(stats, "date de constitution illisible", slug)
        blocs = decouper_questions(texte)

        questions_importees = 0
        with transaction.atomic():
            domaine = None
            if not dry_run:
                domaine, cree = Domaine.objects.update_or_create(
                    slug=slug,
                    defaults={
                        "nom": nom_domaine,
                        "nombre_questions": 0,
                        "statut": STATUT_PUBLIE,
                    },
                )
                if cree:
                    stats["domaines_crees"] += 1
                else:
                    stats["domaines_maj"] += 1

            numero_courant = 0
            for bloc in blocs:
                if "1" not in bloc["points"]:
                    stats["blocs_sans_point1"].append(
                        slug + " " + bloc["etiquette"] + " : "
                        + bloc["intitule"][:80]
                    )
                    noter_ecart(
                        stats, "bloc sans les 8 points (non importe)",
                        slug + " " + bloc["etiquette"],
                    )
                    continue
                numero_courant += 1
                questions_importees += 1
                points = {}
                for numero_point in "12345678":
                    points[numero_point] = {
                        "fr": bloc["points"].get(numero_point, ""),
                        "ar": None,
                        "dar": None,
                        "en": None,
                    }
                if "8" not in bloc["points"]:
                    stats["questions_sans_point8"].append(
                        slug + " Q" + str(numero_courant)
                    )
                    noter_ecart(
                        stats, "question sans point 8",
                        slug + " Q" + str(numero_courant),
                    )
                for numero_point in "1234567":
                    if numero_point not in bloc["points"]:
                        noter_ecart(
                            stats,
                            "question sans point " + numero_point,
                            slug + " Q" + str(numero_courant),
                        )
                for numero_point in bloc["points_dupliques"]:
                    noter_ecart(
                        stats, "point duplique (premiere occurrence gardee)",
                        slug + " Q" + str(numero_courant)
                        + " point " + numero_point,
                    )
                texte_importe = bloc["intitule"] + "\n" + "\n".join(
                    bloc["points"].values()
                )
                stats["tirets_cadratins"] += texte_importe.count("\u2014")
                stats["tirets_demi_cadratins"] += texte_importe.count("\u2013")

                articles, ecarts_point2 = extraire_references_point2(
                    bloc["points"].get("2", ""),
                    domaine_slug=slug,
                    numero_question=numero_courant,
                    cpc_decisions=decisions_cpc,
                    attributions=attributions,
                )
                for categorie, detail in ecarts_point2:
                    noter_ecart(
                        stats, categorie,
                        slug + " Q" + str(numero_courant) + " : " + detail,
                    )
                for article in articles:
                    paires_distinctes.add(
                        (article["loi_numero"], article["article_numero"])
                    )

                if dry_run:
                    if not articles:
                        stats["questions_sans_article"] += 1
                    continue

                valeurs = {
                    "intitule": bloc["intitule"],
                    "points": points,
                    "statut_verification": STATUT_PUBLIE,
                    "date_derniere_verification": date_constitution,
                }
                existante = QuestionVerifiee.objects.filter(
                    domaine=domaine, numero=numero_courant
                ).first()
                if existante is not None and (
                    existante.intitule != bloc["intitule"]
                    or existante.points != points
                ):
                    valeurs["version"] = existante.version + 1
                question, cree = QuestionVerifiee.objects.update_or_create(
                    domaine=domaine, numero=numero_courant,
                    defaults=valeurs,
                )
                if cree:
                    stats["questions_creees"] += 1
                else:
                    stats["questions_maj"] += 1

                ids_articles = []
                for article in articles:
                    cle = (article["loi_numero"], article["article_numero"])
                    if cle in cache_articles:
                        ids_articles.append(cache_articles[cle])
                        stats["articles_existants"] += 1
                        continue
                    statut_attendu = (
                        ARTICLE_ABROGE
                        if article["loi_numero"] == "DOC"
                        and article["article_numero"] in doc_abroges
                        else ARTICLE_EN_VIGUEUR
                    )
                    objet, cree = ArticleBO.objects.get_or_create(
                        loi_numero=article["loi_numero"],
                        article_numero=article["article_numero"],
                        defaults={
                            "loi_nom": article["loi_nom"],
                            "bo_numero": article["bo_numero"],
                            "bo_date": article["bo_date"],
                            "bo_page": article["bo_page"],
                            "domaine": domaine,
                            "statut": statut_attendu,
                        },
                    )
                    if cree:
                        stats["articles_crees"] += 1
                    else:
                        stats["articles_existants"] += 1
                        champs_maj = []
                        if not objet.domaine_id:
                            objet.domaine = domaine
                            champs_maj.append("domaine")
                        if (statut_attendu == ARTICLE_ABROGE
                                and objet.statut != ARTICLE_ABROGE):
                            objet.statut = ARTICLE_ABROGE
                            champs_maj.append("statut")
                        if champs_maj:
                            objet.save(update_fields=champs_maj)
                    cache_articles[cle] = objet.pk
                    ids_articles.append(objet.pk)
                synchroniser_question_depuis_articles_extraits(
                    question, ids_articles
                )
                if not ids_articles:
                    stats["questions_sans_article"] += 1

            if not dry_run:
                domaine.nombre_questions = questions_importees
                domaine.save(update_fields=["nombre_questions"])

        attendu = attendu_pour_domaine(nom_domaine, slug, attendus)
        stats["par_domaine"].append({
            "slug": slug,
            "nom": nom_domaine,
            "importees": questions_importees,
            "attendues": attendu,
            "date_constitution": (
                date_constitution.isoformat() if date_constitution else ""
            ),
        })

    if not dry_run:
        # Lignes ArticleBO sans aucune question liee (creees par
        # un import anterieur puis deliees, ex. articles hors
        # plage) : elles n'ont plus de sens, on les supprime.
        supprimes, _details = ArticleBO.objects.filter(
            questions__isnull=True
        ).delete()
        stats["articles_orphelins_supprimes"] = supprimes
    stats["articles_distincts_trouves"] = len(paires_distinctes)
    stats["par_domaine"].sort(key=lambda d: d["slug"])
    return stats


def generer_rapport_markdown(stats, dry_run=False):
    """Rapport d'import au format Markdown."""
    lignes = []
    lignes.append("# Rapport d'import du corpus Mizane")
    lignes.append("")
    lignes.append(
        "Mode : " + ("simulation (dry-run, rien ecrit en base)" if dry_run
                      else "import reel")
    )
    total_questions = sum(d["importees"] for d in stats["par_domaine"])
    total_attendu = sum(
        d["attendues"] for d in stats["par_domaine"]
        if d["attendues"] is not None
    )
    lignes.append("")
    lignes.append("## Totaux")
    lignes.append("")
    lignes.append("- Fichiers lus : " + str(stats["fichiers_lus"]))
    lignes.append("- Domaines importes : " + str(len(stats["par_domaine"])))
    lignes.append("- Domaines crees : " + str(stats["domaines_crees"]))
    lignes.append("- Domaines mis a jour : " + str(stats["domaines_maj"]))
    lignes.append("- Questions importees : " + str(total_questions))
    lignes.append("- Questions attendues (maquette) : " + str(total_attendu))
    lignes.append(
        "- Ecart total questions : "
        + str(total_questions - total_attendu)
    )
    lignes.append("- Questions creees : " + str(stats["questions_creees"]))
    lignes.append(
        "- Questions mises a jour : " + str(stats["questions_maj"])
    )
    lignes.append(
        "Note : les nombres crees et mis a jour decrivent la "
        "derniere execution ; l'import est idempotent, un deuxieme "
        "passage met a jour sans creer de doublon."
    )
    lignes.append("- Articles BO crees : " + str(stats["articles_crees"]))
    lignes.append(
        "- Articles BO deja presents : "
        + str(stats["articles_existants"])
    )
    lignes.append(
        "- Articles BO orphelins supprimes (sans question liee) : "
        + str(stats["articles_orphelins_supprimes"])
    )
    lignes.append(
        "- References loi + article distinctes trouvees dans les "
        "points 2 : " + str(stats["articles_distincts_trouves"])
    )
    lignes.append(
        "- Questions sans aucun article lie : "
        + str(stats["questions_sans_article"])
    )
    lignes.append(
        "- Questions sans point 8 : "
        + str(len(stats["questions_sans_point8"]))
    )
    lignes.append(
        "- Blocs sans les 8 points (non importes) : "
        + str(len(stats["blocs_sans_point1"]))
    )
    lignes.append(
        "- Tirets cadratins trouves dans le contenu importe "
        "(comptes seulement, texte non modifie) : "
        + str(stats["tirets_cadratins"])
    )
    lignes.append(
        "- Tirets demi-cadratins trouves dans le contenu importe "
        "(comptes seulement, texte non modifie) : "
        + str(stats["tirets_demi_cadratins"])
    )
    lignes.append("")
    lignes.append("## Tableau par domaine")
    lignes.append("")
    lignes.append(
        "Colonnes : slug, nom, questions importees, questions "
        "attendues (maquette), ecart."
    )
    lignes.append("")
    for domaine in stats["par_domaine"]:
        attendu = domaine["attendues"]
        ecart = (
            str(domaine["importees"] - attendu)
            if attendu is not None else "n/a"
        )
        lignes.append(
            "- " + domaine["slug"] + " : " + domaine["nom"] + " : "
            + str(domaine["importees"]) + " importees, "
            + (str(attendu) if attendu is not None else "n/a")
            + " attendues, ecart " + ecart
        )
    lignes.append("")
    lignes.append("## Ecarts par categorie")
    lignes.append("")
    for categorie, total in sorted(
        stats["ecarts_categories"].items(), key=lambda kv: -kv[1]
    ):
        lignes.append("- " + categorie + " : " + str(total))
    lignes.append("")
    lignes.append("## Exemples d'ecarts (100 premiers)")
    lignes.append("")
    for exemple in stats["ecarts_exemples"]:
        lignes.append("- " + exemple)
    lignes.append("")
    lignes.append("## Questions sans point 8")
    lignes.append("")
    for reference in stats["questions_sans_point8"]:
        lignes.append("- " + reference)
    lignes.append("")
    lignes.append("## Blocs sans les 8 points (non importes)")
    lignes.append("")
    for reference in stats["blocs_sans_point1"]:
        lignes.append("- " + reference)
    lignes.append("")
    return "\n".join(lignes) + "\n"


class Command(BaseCommand):
    help = "Importe le corpus juridique Mizane (phase0-*-corpus.md)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Analyse sans rien ecrire en base.",
        )
        parser.add_argument(
            "--fichier", type=str, default=None,
            help="Importer un seul fichier au lieu de tout le corpus.",
        )
        parser.add_argument(
            "--rapport", type=str, default=None,
            help="Chemin du rapport Markdown a ecrire.",
        )

    def handle(self, *args, **options):
        racine_projet = Path(__file__).resolve().parents[4]
        if options["fichier"]:
            chemins = [Path(options["fichier"])]
        else:
            chemins = sorted(racine_projet.glob("phase0-*-corpus.md"))
        chemin_maquette = racine_projet / "maquette" / "index.html"
        chemin_rapport = Path(options["rapport"]) if options["rapport"] else (
            Path(__file__).resolve().parents[3]
            / "RAPPORT-IMPORT-CORPUS.md"
        )
        dry_run = options["dry_run"]
        stats = executer_import(
            chemins, dry_run=dry_run, chemin_maquette=chemin_maquette
        )
        rapport = generer_rapport_markdown(stats, dry_run=dry_run)
        chemin_rapport.write_text(rapport, encoding="utf-8")

        total_questions = sum(d["importees"] for d in stats["par_domaine"])
        self.stdout.write("Import du corpus Mizane termine.")
        self.stdout.write(
            "Fichiers lus : " + str(stats["fichiers_lus"])
        )
        self.stdout.write(
            "Domaines : " + str(len(stats["par_domaine"]))
        )
        self.stdout.write(
            "Questions importees : " + str(total_questions)
        )
        self.stdout.write(
            "Questions creees : " + str(stats["questions_creees"])
            + ", mises a jour : " + str(stats["questions_maj"])
        )
        self.stdout.write(
            "Articles BO crees : " + str(stats["articles_crees"])
            + ", deja presents : " + str(stats["articles_existants"])
        )
        self.stdout.write(
            "Articles BO orphelins supprimes : "
            + str(stats["articles_orphelins_supprimes"])
        )
        self.stdout.write(
            "Questions sans article lie : "
            + str(stats["questions_sans_article"])
        )
        self.stdout.write(
            "Questions sans point 8 : "
            + str(len(stats["questions_sans_point8"]))
        )
        self.stdout.write(
            "Blocs sans les 8 points (non importes) : "
            + str(len(stats["blocs_sans_point1"]))
        )
        self.stdout.write(
            "Tirets cadratins dans le contenu importe : "
            + str(stats["tirets_cadratins"])
        )
        self.stdout.write(
            "Tirets demi-cadratins dans le contenu importe : "
            + str(stats["tirets_demi_cadratins"])
        )
        self.stdout.write("Rapport ecrit : " + str(chemin_rapport))
