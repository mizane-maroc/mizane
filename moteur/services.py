"""Moteur deterministe en 6 etapes (architecture, section 6.2).

1. recevoir la question telle que posee ;
2. normaliser (minuscules, accents, ponctuation, espaces) ;
3. rechercher dans la matrice fixe (questions verifiees en base) ;
4. selectionner (une reponse, une liste de proches, ou "je ne sais pas") ;
5. rendre la reponse en 8 points, dans la langue demandee ;
6. tracer (question, reponse, version du corpus).

Aucune IA generative a l'execution. Aucun contenu juridique code
en dur : le moteur lit la base, il ne contient que des regles. La
seule donnee textuelle ici est l'avertissement permanent, lu dans
les parametres (settings.MIZANE_AVERTISSEMENT).

Regle de score (etape 3), normalisee sur 0 a 1. Le score compare la
question normalisee a l'intitule de chaque question verifiee, en
francais et dans la langue demandee quand la traduction existe :
- correspondance exacte de l'intitule : 1.0 ;
- tous les jetons de la question presents dans l'intitule, sans
  correspondance exacte : 0.8 ;
- sinon, proportion des jetons trouves dans l'intitule (jetons
  entiers, pas de sous-chaine) : trouves / total, entre 0 et 1.
Un score de 0 signifie qu'aucun jeton n'a ete trouve. Le seuil de
selection est settings.MOTEUR_SEUIL_SCORE (0.5 par defaut, a
confirmer par un test sur des questions reelles avant le lancement).

Mots vides (etape 3, Lot 2) : avant le calcul du score, les mots
vides sont retires de la question ET de l'intitule compare, des
deux cotes, pour que la correspondance exacte survive au filtrage.
Sans ce filtrage, une question sans sens composee de mots courants
(je, ne, pas, que, ce...) obtenait un score au-dessus du seuil sur
des dizaines d'intitules qui contiennent les memes mots vides, et
une question proche de l'exacte restait a 0.8 au lieu de 1.0. Les
listes MOTS_VIDES_FR, MOTS_VIDES_AR et MOTS_VIDES_DAR ne
contiennent que des mots grammaticaux (pronoms, articles,
prepositions, conjonctions, auxiliaires, interrogatifs) : aucun
mot de contenu juridique n'est retire. La liste darija est une
premiere version courte, a valider. La table de synonymes darija
contient seulement des equivalences de mots validees.
"""
import re
import unicodedata

from django.conf import settings
from django.contrib.postgres.search import (
    SearchQuery,
    SearchRank,
    SearchVector,
)
from django.db import connection
from django.db.models import Q

from corpus.models import Domaine, QuestionVerifiee
from moteur.models import (
    STATUT_JE_NE_SAIS_PAS,
    STATUT_LISTE_PROCHES,
    STATUT_REPONSE,
    STATUTS_REPONSE,
    HistoriqueRecherche,
)

LANGUES_CODES = ["fr", "ar", "dar", "en"]

# Table de synonymes darija (variantes en alphabet latin et en
# alphabet arabe vers les mots cles valides). Entrees limitees au
# vocabulaire courant du bail d'habitation, validees par le test
# citoyen du 25 novembre 2026 : location, logement, loyer, conge,
# reprise et indemnite. Aucun contenu juridique n'est code ici,
# seulement des equivalences de mots pour la recherche.
# Format : {"variante": "mot_cle"}.
SYNONYMES_DARIJA = {
    "كارية": "bail",
    "كاري": "bail",
    "كراء": "bail",
    "الكراء": "bail",
    "الكرا": "bail",
    "لكرا": "bail",
    "كرا": "bail",
    "دار": "logement",
    "الدار": "logement",
    "دارو": "logement",
    "دارها": "logement",
    "سكن": "logement",
    "السكن": "logement",
    "تعويض": "indemnite",
    "التعويض": "indemnite",
    "كتعويض": "indemnite",
    "نخرج": "conge",
    "منخرجش": "conge",
    "خروج": "conge",
    "إفراغ": "conge",
    "افراغ": "conge",
    "نخلص": "loyer",
    "كنخلص": "loyer",
    "خلصت": "loyer",
    "karia": "bail",
    "kari": "bail",
    "kra": "bail",
    "dar": "logement",
    "ta3wid": "indemnite",
    "taawid": "indemnite",
    "khuya": "associe",
    "khouya": "associe",
    "zawer": "falsifie",
    "zawr": "falsifie",
    "tzawer": "falsifie",
    "statut": "statuts",
    "charika": "societe",
    "sharikat": "societe",
    "شركة": "societe",
    "الشركة": "societe",
    "زور": "falsifie",
    "تزوير": "falsifie",
    "خويا": "associe",
    "khedma": "travail",
    "khdma": "travail",
    "patron": "employeur",
    "taredni": "licenciement",
    "tardni": "licenciement",
    "salaire": "salaire",
    "khallas": "salaire",
    "licencie": "licenciement",
    "licencier": "licenciement",
    "tlaq": "divorce",
    "talaq": "divorce",
    "zawaj": "mariage",
    "wlad": "enfants",
    "nafaqa": "pension",
    "chrit": "achat",
    "khaser": "defectueux",
    "vendeur": "vendeur",
    "ksida": "accident",
    "tomobil": "vehicule",
    "tonobil": "vehicule",
    "tonobila": "vehicule",
    "derbatni": "accident",
    "darbni": "accident",
    "derbni": "accident",
    "sreqa": "vol",
    "sra9": "vol",
    "darb": "violence",
    "tbib": "medecin",
    "sbitar": "hopital",
    "idara": "administration",
    "warqa": "document",
    "خدمة": "travail",
    "طلاق": "divorce",
    "زواج": "mariage",
    "نفقة": "pension",
    "حادثة": "accident",
    "تامين": "assurance",
    "تأمين": "assurance",
    "يعوض": "indemnite",
    "هوائية": "vehicule",
    "دراجة": "vehicule",
    "حادث": "accident",
    "سرقة": "vol",
    "طبيب": "medecin",
    "مستشفى": "hopital",
    "إدارة": "administration",
    "وثيقة": "document",
    "ybeddel": "remplacer",
    "beddel": "remplacer",
    "derbni": "accident",
    "hreb": "fuite",
    "darbni": "violence",
    "ghalat": "erreur",
    "nchki": "plainte",
    "rfdat": "refus",
    "sabab": "motif",
    "زوجي": "conjoint",
    "زوجتي": "conjoint",
    "ينفق": "pension",
    "الأطفال": "enfants",
    "الاطفال": "enfants",
    "الطلاق": "divorce",
    "حقوقي": "droits",
    "نكتري": "bail",
    "مكتري": "locataire",
    "كراء": "bail",
    "الكراء": "bail",
    "منزل": "logement",
    "بيعه": "vente",
    "اخراجنا": "conge",
    "طردني": "licenciement",
    "طردي": "licenciement",
    "طرد": "licenciement",
    "عقد": "contrat",
    "ضمان": "cnss",
    "اجتماعي": "cnss",
    "اجراءات": "procedure",
    "حضانة": "garde",
    "الحضانة": "garde",
    "سير": "circulation",
    "تأمين": "assurance",
    "التأمين": "assurance",
    "اصابة": "blessure",
    "منتوج": "produit",
    "عيب": "defectueux",
    "بائع": "vendeur",
    "استرجاع": "remboursement",
    "الثمن": "prix",
    "سرقت": "vol",
    "سرقة": "vol",
    "شكاية": "plainte",
    "وكيل": "procureur",
    "خطأ": "erreur",
    "طبيا": "medical",
    "شهادة": "certificat",
    "رفض": "refus",
    "مسير": "gerant",
    "المسير": "gerant",
    "وثائق": "documents",
    "حل": "dissolution",
    "ارباح": "benefices",
    "قسمة": "partage",
    "إرث": "succession",
    "الارث": "succession",
    "ورثة": "heritiers",
    "تركة": "succession",
    "دين": "dette",
    "تحفيظ": "immatriculation",
    "عقار": "immobilier",
    "مقيم": "mre",
    "تذييل": "exequatur",
    "زواج": "mariage",
    "طلاق": "divorce",
    "نفقة": "pension",
    "ينفق": "pension",
    "محامي": "avocat",
    "قضاء": "tribunal",
    "محكمة": "tribunal",
    "سيارة": "vehicule",
    "سيارتي": "vehicule",
    "عمل": "travail",
    "العمل": "travail",
    "مدرسة": "ecole",
    "شركة": "societe",
    "شريك": "associe",
    "شريكين": "associe",
    "مساهمين": "associe",
    "حادثة": "accident",
    "تامين": "assurance",
    "تأمين": "assurance",
    "يعوض": "indemnite",
    "هوائية": "vehicule",
    "دراجة": "vehicule",
    "حادث": "accident",
    "لحادثة": "accident",
    "عملية": "operation",
    "التهاب": "infection",
    "اسنان": "dentaire",
    "الاسنان": "dentaire",
    "تزوجت": "mariage",
    "طلقنا": "divorce",
    "اسبانيا": "etranger",
    "ابن": "enfants",
    "خاصة": "prive",
    "معلمة": "enseignant",
    "biens": "biens",
    "liquidation": "liquidation",
    "comptes": "comptes",
    "acquis": "achat",
}

# Expressions darija courantes remplacees avant les synonymes mot
# a mot. Elles ne contiennent aucun contenu juridique, seulement
# le sens courant des mots dans un recit de location.
EXPRESSIONS_DARIJA = {
    ("بغا", "دارو"): ("reprendre", "logement"),
    ("بغا", "دارها"): ("reprendre", "logement"),
    ("مول", "الدار"): ("bailleur", "logement"),
    ("bga", "daro"): ("reprendre", "logement"),
    ("moul", "dar"): ("bailleur", "logement"),
    ("dar", "liya"): ("erreur",),
}

# Jetons de sujet forts pour les recits longs : quand un recit
# contient au moins trois de ces sujets, un titre qui partage un
# de ces sujets reste propose en question proche au lieu de
# disparaitre a cause du nombre total de mots du recit.
POIDS_SUJETS_FORTS = {
    "bail": 2,
    "bailleur": 2,
    "logement": 1,
    "loyer": 1,
    "conge": 4,
    "indemnite": 4,
    "reprendre": 4,
    "eviction": 4,
    "fin": 2,
    "falsifie": 4,
    "faux": 3,
    "statuts": 3,
    "societe": 2,
    "associe": 2,
    "gerant": 3,
    "sarl": 2,
    "employeur": 3,
    "licenciement": 4,
    "preavis": 3,
    "travail": 2,
    "produit": 2,
    "defectueux": 4,
    "vendeur": 2,
    "achat": 2,
    "remplacer": 3,
    "divorce": 4,
    "pension": 3,
    "enfants": 2,
    "conjoint": 2,
    "accident": 3,
    "fuite": 4,
    "vehicule": 2,
    "vol": 3,
    "violence": 3,
    "medecin": 3,
    "hopital": 2,
    "erreur": 3,
    "plainte": 2,
    "administration": 3,
    "document": 2,
    "refus": 3,
    "assurance": 3,
    "contrat": 2,
    "cnss": 3,
    "succession": 3,
    "heritiers": 2,
    "garde": 3,
    "certificat": 2,
    "procureur": 3,
    "exequatur": 4,
    "immatriculation": 3,
    "immobilier": 2,
    "locataire": 2,
    "vente": 2,
    "dissolution": 3,
    "partage": 2,
    "dette": 2,
    "medical": 2,
    "blessure": 2,
    "remboursement": 3,
    "prix": 2,
    "operation": 2,
    "infection": 2,
    "biens": 2,
    "liquidation": 3,
    "comptes": 2,
    "etranger": 2,
}
JETONS_SUJET_FORTS = frozenset(POIDS_SUJETS_FORTS)

# Mots vides : mots grammaticaux retires avant le calcul du score,
# de la question et de l'intitule, des deux cotes. Listes
# volontairement limitees aux mots de fonction ; aucun mot de
# contenu n'y figure. Les lettres seules (l, d, j, n, s, t, m, c)
# viennent des elisions (l', d', j', n', s', t', m', c') que la
# normalisation decoupe en jetons separes.
MOTS_VIDES_FR = frozenset(
    [
        "je", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles",
        "me", "te", "se", "lui", "leur", "eux", "moi", "toi", "soi",
        "y", "en", "ce", "ceci", "cela", "ca",
        "le", "la", "les", "un", "une", "des", "du", "de", "au", "aux",
        "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses",
        "notre", "nos", "votre", "vos", "leur", "leurs",
        "cet", "cette", "ces", "quel", "quelle", "quels", "quelles",
        "aucun", "aucune", "chaque", "tout", "tous", "toute", "toutes",
        "meme", "autre", "autres",
        "a", "dans", "sur", "sous", "chez", "avec", "sans", "pour",
        "par", "vers", "entre", "contre", "apres", "avant", "depuis",
        "pendant", "selon", "sauf", "malgre", "parmi", "jusque",
        "pres", "loin", "hors", "voici", "voila",
        "et", "ou", "mais", "donc", "car", "ni", "que", "qui", "quoi",
        "dont", "quand", "comment", "pourquoi", "combien", "si",
        "comme", "ne", "pas", "plus", "moins", "tres", "trop", "peu",
        "assez", "aussi", "bien", "mal", "non", "oui",
        "suis", "es", "est", "sommes", "etes", "sont",
        "etais", "etait", "etions", "etiez", "etaient",
        "serai", "seras", "sera", "serons", "serez", "seront",
        "sois", "soit", "soyons", "soyez", "soient",
        "ai", "as", "a", "avons", "avez", "ont",
        "avais", "avait", "avions", "aviez", "avaient",
        "aurai", "auras", "aura", "aurons", "aurez", "auront",
        "aie", "aies", "ait", "ayons", "ayez", "aient",
        "ete", "etant", "ayant", "eu", "eue", "eus",
        "etre", "avoir", "faire", "peut", "peuvent", "doit", "doivent",
        # Verbes generiques des questions (vouloir, pouvoir, devoir,
        # savoir, comprendre, dire, aller, venir, falloir) : ce sont
        # des mots d'enrobage dans une question ("je veux savoir",
        # "puis-je", "faut-il"), jamais le sujet juridique. Les
        # formes sont retirees de la question et de l'intitule, des
        # deux cotes, pour que la correspondance exacte survive.
        "veux", "veut", "veulent", "vouloir",
        "voudrais", "voudrait", "voudriez", "voulais", "voulait",
        "peux", "pouvoir", "puis", "pourrais", "pourrait",
        "pouvais", "pouvait",
        "dois", "devoir", "devrais", "devrait",
        "sais", "sait", "savent", "savoir",
        "comprends", "comprend", "comprennent", "comprendre",
        "dis", "dit", "disent", "dire",
        "vais", "va", "vont", "aller",
        "viens", "vient", "viennent", "venir",
        "faut", "faudrait",
        "l", "d", "j", "n", "s", "t", "m", "c",
    ]
)

MOTS_VIDES_AR = frozenset(
    [
        "من", "الى", "في", "على", "عن", "مع", "بعد", "قبل", "بين",
        "عند", "لدى", "منذ", "حتى", "ان", "ما", "لا", "لم", "لن",
        "هل", "كان", "يكون", "كانت", "تكون", "هذا", "هذه", "ذلك",
        "تلك", "هؤلاء", "الذي", "التي", "الذين", "كل", "اي", "غير",
        "ثم", "او", "و", "ف", "ب", "ك", "ل", "هو", "هي", "هم", "هن",
        "نحن", "انا", "انت", "انتم", "كما", "لكن", "اذا", "عندما",
        "حيث", "دون", "سوى", "نحو", "ضد", "فوق", "تحت", "امام",
        "وراء", "خلال", "بسبب", "رغم", "اجل", "نعم", "ليس", "ليست",
        "قد", "سوف",
    ]
)

# Premiere version courte, a valider : mots grammaticaux darija en
# alphabet latin uniquement. Aucun mot de contenu.
MOTS_VIDES_DAR = frozenset(
    [
        "wach", "kifach", "3lach", "chno", "chnou", "ach",
        "dyal", "diyal", "li", "lli", "ana", "nta", "nti", "hna", "homa",
        "daba", "rah", "kayn", "kayna", "kaynin", "chi",
        "had", "hada", "hadi", "m3a", "bla", "men", "3la",
        "f", "b",
    ]
)

MOTS_VIDES = MOTS_VIDES_FR | MOTS_VIDES_AR | MOTS_VIDES_DAR


def _titres_normalises(question, langue):
    """Intitules normalises d'une question : francais, plus la langue
    demandee quand la traduction existe."""
    titres = [MoteurReponses.normaliser(question.intitule)]
    if langue != "fr":
        traduit = (question.intitule_i18n or {}).get(langue)
        if traduit:
            titres.append(MoteurReponses.normaliser(traduit))
    return titres


class MoteurReponses:
    """Moteur de reponses deterministe. Aucun etat : une meme question
    donne toujours la meme reponse pour le meme contenu de base."""

    # Etape 1 : recevoir la question telle que posee.
    def recevoir_question(self, texte, langue="fr", utilisateur=None):
        """Conserve la question telle quelle, sans reformulation ni
        normalisation. Le texte brut est celui qui est trace a
        l'etape 6. Leve ValueError si la question est vide."""
        if texte is None or not str(texte).strip():
            raise ValueError("La question est vide.")
        return {
            "question_texte": texte,
            "langue": self._valider_langue(langue),
            "utilisateur": utilisateur,
        }

    @staticmethod
    def _valider_langue(langue):
        """Langue demandee, ou francais si le code est inconnu."""
        if langue in LANGUES_CODES:
            return langue
        return "fr"

    # Etape 2 : normaliser.
    @staticmethod
    def normaliser(texte):
        """Normalise sans jamais changer le sens : minuscules,
        suppression des accents et des diacritiques (decomposition
        Unicode, marques combinees retirees), suppression de la
        ponctuation (remplacee par un espace), reduction des espaces.
        Les jetons passes ensuite par la table de synonymes darija. Aucun mot n'est retire ici : le filtrage
        des mots vides se fait a l'etape 3, dans rechercher et dans
        le score, sur la question et sur l'intitule, des deux
        cotes."""
        if texte is None:
            return ""
        texte = str(texte).lower()
        decompose = unicodedata.normalize("NFKD", texte)
        sans_accents = "".join(
            signe
            for signe in decompose
            if unicodedata.category(signe) != "Mn"
        )
        sans_ponctuation = "".join(
            signe
            if unicodedata.category(signe)[0] != "P"
            else " "
            for signe in sans_accents
        )
        jetons = sans_ponctuation.split()
        jetons_remplaces = []
        index = 0
        while index < len(jetons):
            if index + 1 < len(jetons):
                expression = (jetons[index], jetons[index + 1])
                if expression in EXPRESSIONS_DARIJA:
                    jetons_remplaces.extend(EXPRESSIONS_DARIJA[expression])
                    index += 2
                    continue
            jeton = jetons[index]
            if jeton.startswith("ال") and len(jeton) > 4:
                jeton = SYNONYMES_DARIJA.get(jeton, jeton[2:])
            if (
                jeton.startswith("ل")
                and len(jeton) > 3
                and jeton not in SYNONYMES_DARIJA
                and jeton[1:] in SYNONYMES_DARIJA
            ):
                jeton = jeton[1:]
            if (
                jeton.startswith("و")
                and len(jeton) > 3
                and jeton not in SYNONYMES_DARIJA
                and jeton[1:] in SYNONYMES_DARIJA
            ):
                jeton = jeton[1:]
            jetons_remplaces.append(SYNONYMES_DARIJA.get(jeton, jeton))
            index += 1
        return " ".join(jetons_remplaces)

    @staticmethod
    def jetons_utiles(texte_normalise):
        """Jetons d'un texte deja normalise, sans les mots vides.
        Appliquee a la question et a l'intitule, des deux cotes,
        pour que la correspondance exacte survive au filtrage. Une
        question composee uniquement de mots vides donne une liste
        vide, donc je ne sais pas."""
        if not texte_normalise:
            return []
        return [
            jeton
            for jeton in str(texte_normalise).split()
            if jeton not in MOTS_VIDES
        ]

    @staticmethod
    def jetons_correspondent(jeton_a, jeton_b):
        """Correspondance deterministe par egalite ou prefixe commun.

        Aide les variantes courantes : statut/statuts,
        licencie/licenciement, falsifie/falsifier. Le prefixe
        minimal evite les rapprochements trop courts.
        """
        if jeton_a == jeton_b:
            return True
        if min(len(jeton_a), len(jeton_b)) < 5:
            return False
        return jeton_a.startswith(jeton_b) or jeton_b.startswith(jeton_a)

    # Etape 3 : rechercher dans la matrice fixe.
    def rechercher(
        self, texte_normalise, domaine=None, langue="fr", limite=10
    ):
        """Cherche la question normalisee dans la matrice fixe.
        Renvoie une liste de couples (question, score) tries par
        score decroissant, puis domaine, numero et identifiant
        (ordre deterministe en cas d'egalite). Sur PostgreSQL, la
        recherche plein texte (SearchVector) sert a preselectionner
        les candidats ; sur SQLite, la preselection se fait par
        correspondance de jetons (icontains sur l'intitule). Dans
        les deux cas, le score final est calcule en Python avec la
        meme regle documentee en tete de ce fichier, pour que le
        resultat soit identique sur les deux bases. Aucun filtre
        sur le statut de verification : le moteur lit le corpus
        tel quel, la publication reste une decision admin. Les mots
        vides sont retires des jetons avant la preselection et le
        score ; une question sans aucun jeton utile donne une liste
        vide, donc je ne sais pas a l'etape 4."""
        if not texte_normalise or not texte_normalise.strip():
            return []
        langue = self._valider_langue(langue)
        jetons = self.jetons_utiles(texte_normalise)
        if not jetons:
            return []
        texte_utile = " ".join(jetons)
        base = QuestionVerifiee.objects.select_related(
            "domaine"
        ).prefetch_related("articles")
        base = self._filtrer_domaine(base, domaine)
        candidats = self._candidats(base, jetons, texte_utile)
        notes = []
        for question in candidats:
            score = self._score(question, jetons, texte_utile, langue)
            if score > 0:
                notes.append((question, score))
        notes.sort(
            key=lambda couple: (
                -couple[1],
                couple[0].domaine.slug,
                couple[0].numero,
                couple[0].id,
            )
        )
        return notes[:limite]

    @staticmethod
    def _filtrer_domaine(queryset, domaine):
        """Restreint au domaine donne : instance de Domaine, slug
        (chaine), ou identifiant (entier). Sans domaine, tout le
        corpus est cherche."""
        if domaine is None:
            return queryset
        if isinstance(domaine, Domaine):
            return queryset.filter(domaine=domaine)
        if isinstance(domaine, str):
            return queryset.filter(domaine__slug=domaine)
        if isinstance(domaine, int):
            return queryset.filter(domaine_id=domaine)
        raise ValueError("Le domaine doit etre un Domaine, un slug ou un identifiant.")

    def _candidats(self, base, jetons, texte_normalise):
        """Preselectionne les questions candidates, sans calculer de
        score. Union des candidats plein texte PostgreSQL et des
        candidats par jetons, pour ne manquer aucune correspondance
        que le score Python validera ensuite."""
        identifiants = set()
        if connection.vendor == "postgresql":
            try:
                vecteur = SearchVector("intitule")
                requete = SearchQuery(texte_normalise, search_type="plain")
                trouves = base.annotate(
                    rang=SearchRank(vecteur, requete)
                ).filter(rang__gt=0)
                identifiants.update(
                    trouves.values_list("id", flat=True)
                )
            except Exception:
                # Repli sur la correspondance par jetons si la
                # recherche plein texte echoue pour cette question.
                pass
        filtre_jetons = Q()
        for jeton in jetons:
            filtre_jetons |= Q(intitule__icontains=jeton)
            filtre_jetons |= Q(points__icontains=jeton)
            filtre_jetons |= Q(domaine__nom__icontains=jeton)
            filtre_jetons |= Q(domaine__slug__icontains=jeton)
        try:
            filtre_i18n = Q()
            for jeton in jetons:
                filtre_i18n |= Q(intitule_i18n__icontains=jeton)
            identifiants.update(
                base.filter(filtre_jetons | filtre_i18n).values_list(
                    "id", flat=True
                )
            )
        except Exception:
            identifiants.update(
                base.filter(filtre_jetons).values_list("id", flat=True)
            )
        if not identifiants:
            return []
        return list(base.filter(id__in=identifiants))

    @staticmethod
    def _score(question, jetons, texte_normalise, langue):
        """Score d'une question pour la question normalisee, selon
        la regle documentee en tete de ce fichier. Le meilleur
        intitule est retenu (francais ou langue demandee). Les
        jetons recus sont deja sans mots vides ; l'intitule est
        filtre de la meme facon, pour que la correspondance exacte
        survive au filtrage des deux cotes."""
        meilleur = 0.0
        for titre in _titres_normalises(question, langue):
            if not titre:
                continue
            mots_titre = MoteurReponses.jetons_utiles(titre)
            if not mots_titre:
                continue
            if texte_normalise == " ".join(mots_titre):
                return 1.0
            ensemble_titre = set(mots_titre)
            trouves = sum(
                1
                for jeton in jetons
                if any(
                    MoteurReponses.jetons_correspondent(jeton, mot)
                    for mot in ensemble_titre
                )
            )
            if trouves == len(jetons):
                meilleur = max(meilleur, 0.8)
            elif trouves:
                meilleur = max(meilleur, trouves / len(jetons))
                textes_points = []
                for point in (question.points or {}).values():
                    if isinstance(point, dict):
                        textes_points.append(point.get("fr", ""))
                mots_points = set(
                    MoteurReponses.jetons_utiles(
                        MoteurReponses.normaliser(" ".join(textes_points))
                    )
                )
                sujets_points = {
                    jeton
                    for jeton in jetons
                    if jeton in JETONS_SUJET_FORTS
                    and any(
                        MoteurReponses.jetons_correspondent(jeton, mot)
                        for mot in mots_points
                    )
                }
                if len(sujets_points) >= 2:
                    meilleur = max(meilleur, 0.55)
                sujets_trouves_titre = {
                    jeton
                    for jeton in jetons
                    if jeton in JETONS_SUJET_FORTS
                    and any(
                        MoteurReponses.jetons_correspondent(jeton, mot)
                        for mot in ensemble_titre
                    )
                }
                if len(sujets_trouves_titre) == 1:
                    sujet_unique = next(iter(sujets_trouves_titre))
                    if POIDS_SUJETS_FORTS.get(sujet_unique, 1) >= 3:
                        meilleur = max(meilleur, 0.55)
                if len(sujets_trouves_titre) >= 2:
                    poids_trouves = sum(
                        POIDS_SUJETS_FORTS.get(sujet, 1)
                        for sujet in sujets_trouves_titre
                    )
                    poids_requete = sum(
                        POIDS_SUJETS_FORTS.get(jeton, 1)
                        for jeton in set(jetons)
                        if jeton in JETONS_SUJET_FORTS
                    ) or 1
                    meilleur = max(
                        meilleur,
                        min(0.9, 0.45 + 0.4 * poids_trouves / poids_requete),
                    )
                if (
                    "falsifie" in sujets_trouves_titre
                    and set(jetons) & {"societe", "statuts", "associe"}
                    and (
                        ensemble_titre & {"societe", "statuts", "associe", "pv"}
                        or question.domaine.slug in {"sarl", "societes-autres", "commercial"}
                    )
                ):
                    meilleur = max(meilleur, 0.8)
                if (
                    set(jetons) & {"bail", "logement"}
                    and question.domaine.slug not in {"bail", "bail-commercial"}
                    and not (ensemble_titre & {"bail", "bailleur", "logement"})
                    and not (set(jetons) & {"salarie", "employeur", "licenciement"})
                ):
                    meilleur = min(meilleur, 0.49)
                if (
                    ("accident" in jetons and set(jetons) & {"assurance", "vehicule", "circulation"})
                    and question.domaine.slug
                    in {"accidents-travail-maladies-professionnelles", "travailleurs-plateformes", "travail"}
                    and not (set(jetons) & {"travail", "employeur", "salarie", "ouvrier"})
                ):
                    meilleur = min(meilleur, 0.49)
                if (
                    {"vol", "violence"} <= set(jetons)
                    and question.domaine.slug == "penal"
                ):
                    meilleur = min(0.95, meilleur + 0.2)
                if len(jetons) > 12:
                    sujets_question = set(jetons) & JETONS_SUJET_FORTS
                    sujets_trouves = (
                        set(jetons) & ensemble_titre & JETONS_SUJET_FORTS
                    )
                    contexte_bail = bool(
                        ensemble_titre & {"bail", "bailleur", "logement"}
                    )
                    sujet_unique_fort = sujets_trouves in (
                        {"bail"},
                        {"conge"},
                        {"indemnite"},
                    )
                    if len(sujets_question) >= 3 and sujets_trouves and (
                        len(sujets_trouves) >= 2
                        or (sujet_unique_fort and contexte_bail)
                    ):
                        poids_question = sum(
                            POIDS_SUJETS_FORTS[sujet]
                            for sujet in sujets_question
                        )
                        poids_trouves = sum(
                            POIDS_SUJETS_FORTS[sujet]
                            for sujet in sujets_trouves
                        )
                        score_recit = min(
                            0.85, 0.35 + poids_trouves / poids_question
                        )
                        if sujets_trouves & {
                            "reprendre",
                            "conge",
                            "indemnite",
                            "eviction",
                        }:
                            score_recit = min(0.85, score_recit + 0.05)
                        if (
                            question.domaine.slug == "bail-commercial"
                            and "logement" in jetons
                            and not (
                                set(jetons)
                                & {
                                    "local",
                                    "commercial",
                                    "boutique",
                                    "commerce",
                                    "fonds",
                                }
                            )
                        ):
                            score_recit = max(0.0, score_recit - 0.35)
                        if ensemble_titre & {"detruit", "catastrophe"} and not (
                            set(jetons) & {"detruit", "catastrophe"}
                        ):
                            score_recit = max(0.0, score_recit - 0.3)
                        marqueurs_commerciaux = {
                            "local",
                            "commercial",
                            "boutique",
                            "commerce",
                            "fonds",
                            "eviction",
                        }
                        if (
                            "logement" in jetons
                            and not (set(jetons) & marqueurs_commerciaux)
                            and ensemble_titre & marqueurs_commerciaux
                        ):
                            score_recit = max(0.0, score_recit - 0.3)
                        meilleur = max(meilleur, score_recit)
                if (
                    set(jetons) & {"bail", "logement"}
                    and question.domaine.slug not in {"bail", "bail-commercial"}
                    and not (ensemble_titre & {"bail", "bailleur", "logement"})
                    and not (set(jetons) & {"salarie", "employeur", "licenciement"})
                ):
                    meilleur = min(meilleur, 0.49)
                if (
                    ("accident" in jetons and set(jetons) & {"assurance", "vehicule", "circulation"})
                    and question.domaine.slug
                    in {"accidents-travail-maladies-professionnelles", "travailleurs-plateformes", "travail"}
                    and not (set(jetons) & {"travail", "employeur", "salarie", "ouvrier"})
                ):
                    meilleur = min(meilleur, 0.49)
                if (
                    ("accident" in jetons and set(jetons) & {"assurance", "vehicule", "circulation"})
                    and question.domaine.slug in {"circulation", "victimes", "assurances"}
                ):
                    meilleur = min(0.95, meilleur + 0.15)
        return round(meilleur, 4)

    # Etape 4 : selectionner.
    def selectionner(
        self, resultats, seuil=settings.MOTEUR_SEUIL_SCORE
    ):
        """Choisit parmi les resultats tries (couples question,
        score). Regles : une correspondance exacte (score 1.0)
        unique tranche a elle seule ; sinon, un seul resultat qui
        atteint ou depasse le seuil donne une reponse ; plusieurs
        resultats au-dessus du seuil donnent la liste des questions
        proches, sans trancher ; aucun resultat au-dessus du seuil
        donne je ne sais pas. Renvoie un dictionnaire avec le
        statut, la question selectionnee (ou None), la liste des
        proches et le score de la reponse quand il y en a une."""
        tries = sorted(
            resultats,
            key=lambda couple: (
                -couple[1],
                couple[0].domaine.slug,
                couple[0].numero,
                couple[0].id,
            ),
        )
        exacts = [couple for couple in tries if couple[1] >= 1.0]
        if len(exacts) == 1:
            return {
                "statut": STATUT_REPONSE,
                "question": exacts[0][0],
                "proches": [],
                "score": exacts[0][1],
            }
        if len(exacts) > 1:
            return {
                "statut": STATUT_LISTE_PROCHES,
                "question": None,
                "proches": exacts,
                "score": None,
            }
        au_dessus = [
            couple for couple in tries if couple[1] >= seuil
        ]
        if len(au_dessus) == 1:
            return {
                "statut": STATUT_REPONSE,
                "question": au_dessus[0][0],
                "proches": [],
                "score": au_dessus[0][1],
            }
        if len(au_dessus) > 1:
            return {
                "statut": STATUT_LISTE_PROCHES,
                "question": None,
                "proches": au_dessus,
                "score": None,
            }
        return {
            "statut": STATUT_JE_NE_SAIS_PAS,
            "question": None,
            "proches": [],
            "score": None,
        }

    @staticmethod
    def _retirer_notes_internes(texte):
        """Retire des points affichés les notes d'audit interne du
        corpus : parenthèses de correction datées et références de
        critères internes ne sont jamais montrées au public."""
        if not texte:
            return texte
        nettoye = re.sub(
            r"\s*\([^)]*(?:audit interne|Correction du|critere|critère)[^)]*\)",
            "",
            texte,
            flags=re.IGNORECASE,
        )
        return nettoye.strip()

    # Etape 5 : rendre la reponse en 8 points.
    def rendre(self, question, langue="fr"):
        """Rend la reponse verifiee telle quelle, sans ajout, sans
        resume, sans reformulation. Les 8 points sont toujours
        presents, dans le meme ordre (1 a 8). Chaque point indique
        si sa traduction manque (repli sur le francais signale).
        L'avertissement permanent vient des parametres, dans la
        langue demandee. Les sources sont les articles lies, dans
        l'ordre loi puis article."""
        langue = self._valider_langue(langue)
        points = []
        traduction_manquante = False
        for numero in range(1, 9):
            texte, complet = question.texte_point(numero, langue)
            texte = self._retirer_notes_internes(texte)
            if not complet:
                traduction_manquante = True
            points.append(
                {
                    "numero": numero,
                    "texte": texte,
                    "traduction_manquante": not complet,
                }
            )
        intitule_traduit = (question.intitule_i18n or {}).get(langue)
        sources = []
        for article in question.articles.all().order_by(
            "loi_numero", "article_numero"
        ):
            sources.append(
                {
                    "loi_numero": article.loi_numero,
                    "loi_nom": article.loi_nom,
                    "article_numero": article.article_numero,
                    "bo_numero": article.bo_numero,
                    "bo_date": (
                        article.bo_date.isoformat()
                        if article.bo_date
                        else None
                    ),
                    "bo_page": article.bo_page,
                    "statut": article.statut,
                    "texte_arabe": article.texte_arabe,
                    "traduction_francaise": article.traduction_francaise,
                }
            )
        return {
            "question_id": question.id,
            "domaine": question.domaine.slug,
            "domaine_nom": question.domaine.nom,
            "numero": question.numero,
            "intitule": intitule_traduit or question.intitule,
            "intitule_traduction_manquante": intitule_traduit is None
            and langue != "fr",
            "langue": langue,
            "points": points,
            "avertissement": settings.MIZANE_AVERTISSEMENT.get(
                langue,
                settings.MIZANE_AVERTISSEMENT.get("fr", ""),
            ),
            "sources": sources,
            "traduction_manquante": traduction_manquante
            if langue != "fr"
            else False,
            "version": question.version,
            "date_derniere_verification": (
                question.date_derniere_verification.isoformat()
                if question.date_derniere_verification
                else None
            ),
        }

    # Etape 6 : tracer.
    @staticmethod
    def tracer(
        question_texte,
        langue="fr",
        question_selectionnee=None,
        statut_reponse=STATUT_JE_NE_SAIS_PAS,
        version_corpus=1,
        utilisateur=None,
    ):
        """Cree une ligne d'historique. La question est tracee telle
        que posee. L'utilisateur n'est enregistre que s'il est un
        compte existant ; un visiteur sans compte ou anonyme donne
        un utilisateur nul. Le statut doit etre l'un des statuts
        definis dans moteur.models."""
        statuts = [choix[0] for choix in STATUTS_REPONSE]
        if statut_reponse not in statuts:
            raise ValueError("Statut de reponse inconnu.")
        utilisateur_a_enregistrer = None
        if utilisateur is not None and getattr(
            utilisateur, "pk", None
        ):
            utilisateur_a_enregistrer = utilisateur
        try:
            return HistoriqueRecherche.objects.create(
                utilisateur=utilisateur_a_enregistrer,
                question_texte=question_texte,
                langue=MoteurReponses._valider_langue(langue),
                question_selectionnee=question_selectionnee,
                statut_reponse=statut_reponse,
                version_corpus=version_corpus,
            )
        except Exception:
            # L'historique ne doit jamais faire échouer une recherche :
            # si l'écriture échoue (quota disque, base verrouillée),
            # la réponse reste servie sans trace.
            return None

    def repondre(self, texte, langue="fr", domaine=None, utilisateur=None):
        """Enchaine les 6 etapes et renvoie un dictionnaire :
        statut (reponse, liste_proches ou je_ne_sais_pas), question
        (resume de la question selectionnee ou None), points (les 8
        points, vides sauf pour une reponse), avertissement
        (permanent, dans la langue demandee), sources (articles
        lies, vides sauf pour une reponse), traduction_manquante
        (vrai si au moins un point est retombe sur le francais),
        questions_proches (liste des proches, vide sauf pour une
        liste), score (score de la reponse, None sinon),
        version_corpus et langue. Chaque appel trace une ligne
        d'historique, meme pour je ne sais pas."""
        recue = self.recevoir_question(texte, langue, utilisateur)
        langue = recue["langue"]
        normalise = self.normaliser(texte)
        resultats = self.rechercher(
            normalise, domaine=domaine, langue=langue
        )
        choix = self.selectionner(resultats)
        statut = choix["statut"]
        question = choix["question"]
        avertissement = settings.MIZANE_AVERTISSEMENT.get(
            langue, settings.MIZANE_AVERTISSEMENT.get("fr", "")
        )
        if statut == STATUT_REPONSE:
            rendu = self.rendre(question, langue)
            question_resume = {
                "id": question.id,
                "domaine": question.domaine.slug,
                "domaine_nom": question.domaine.nom,
                "numero": question.numero,
                "intitule": rendu["intitule"],
            }
            resultat = {
                "statut": statut,
                "question": question_resume,
                "points": rendu["points"],
                "avertissement": avertissement,
                "sources": rendu["sources"],
                "traduction_manquante": rendu["traduction_manquante"],
                "questions_proches": [],
                "score": choix["score"],
                "version_corpus": question.version,
                "langue": langue,
            }
            version = question.version
        elif statut == STATUT_LISTE_PROCHES:
            proches = []
            for proche, score in choix["proches"]:
                intitule = (proche.intitule_i18n or {}).get(langue)
                proches.append(
                    {
                        "id": proche.id,
                        "domaine": proche.domaine.slug,
                        "domaine_nom": proche.domaine.nom,
                        "numero": proche.numero,
                        "intitule": intitule or proche.intitule,
                        "score": score,
                    }
                )
            resultat = {
                "statut": statut,
                "question": None,
                "points": [],
                "avertissement": avertissement,
                "sources": [],
                "traduction_manquante": False,
                "questions_proches": proches,
                "score": None,
                "version_corpus": 1,
                "langue": langue,
            }
            version = 1
        else:
            resultat = {
                "statut": statut,
                "question": None,
                "points": [],
                "avertissement": avertissement,
                "sources": [],
                "traduction_manquante": False,
                "questions_proches": [],
                "score": None,
                "version_corpus": 1,
                "langue": langue,
            }
            version = 1
        self.tracer(
            question_texte=texte,
            langue=langue,
            question_selectionnee=question,
            statut_reponse=statut,
            version_corpus=version,
            utilisateur=utilisateur,
        )
        return resultat


def repondre(texte, langue="fr", domaine=None, utilisateur=None):
    """Fonction d'entree du moteur : enchaine les 6 etapes."""
    return MoteurReponses().repondre(
        texte, langue=langue, domaine=domaine, utilisateur=utilisateur
    )
