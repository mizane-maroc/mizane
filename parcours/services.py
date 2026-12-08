"""Services du parcours guide F3 et du verificateur F10 (Lot 2).

Regles appliquees (cahier des charges, section 4.3 et Lot 2 ;
architecture, sections 7.4 et 7.11) :
- aucun contenu juridique code en dur : les etapes et les pieces
  viennent des points 4 et 5 des questions verifiees du corpus ;
- le decoupage est deterministe : le meme texte donne toujours la
  meme liste, dans le meme ordre ;
- le parcours aboutit a la reponse en 8 points rendue par le moteur
  deterministe existant (moteur.services.MoteurReponses) ;
- le verificateur F10 ne produit qu'une liste de points a controler,
  jamais une piece, jamais une conclusion sur le fond.

Correspondance des etapes du parcours avec le format 8 points
(architecture, section 6.2 et cahier des charges, Lot 1) :
- Faits : point 1 (explication simple) ;
- Delais : point 6 (ou et quand), qui porte les delais et le lieu ;
- Etapes a suivre : point 4, decoupe en elements cochables ;
- Documents a preparer : point 5, decoupe en elements cochables ;
- Reponse complete : les 8 points, rendus par le moteur.
Le format 8 points n'a pas de point dedie aux delais : les delais
vivent dans le point 6, c'est donc ce point qui est affiche a
l'etape Delais.
"""
import re

from moteur.services import MoteurReponses

# Mots et formes interdits dans le Miroir de l'Adversaire (F9,
# cahier des charges, section 4.14.4) : jamais de prediction de
# l'issue, jamais de probabilite, jamais de date calendaire. Les
# delais legaux ("90 jours", "15 jours") viennent des articles
# et restent autorises : ils ne sont pas des dates.
_MOTIFS_INTERDITS_MIROIR = [
    re.compile(r"\bgagner\w*", re.IGNORECASE),
    re.compile(r"\bperdr\w*", re.IGNORECASE),
    re.compile(r"probabilit\w*", re.IGNORECASE),
    re.compile(r"\bchance\b", re.IGNORECASE),
    re.compile(r"\bcoup s.r\b", re.IGNORECASE),
    re.compile(r"\bcertainement\b", re.IGNORECASE),
    re.compile(r"\d{1,2}/\d{1,2}/\d{4}"),
    re.compile(
        r"\d{1,2}\s+(janvier|février|mars|avril|mai|juin|juillet"
        r"|août|septembre|octobre|novembre|décembre)\s+\d{4}",
        re.IGNORECASE,
    ),
    re.compile(r"\b(19|20)\d{2}\b"),
]


def contenu_miroir_interdit(texte):
    """Motifs interdits trouves dans un texte du Miroir : liste
    des motifs (chaine du motif) trouves, vide si le texte est
    propre."""
    trouves = []
    for motif in _MOTIFS_INTERDITS_MIROIR:
        trouve = motif.search(texte or "")
        if trouve:
            trouves.append(trouve.group(0))
    return trouves


def miroir_pour_question(question):
    """Les 3 arguments du Miroir pour une question verifiee, dans
    l'ordre, ou une liste vide si la question n'a pas encore de
    contenu Miroir. Chaque argument porte sa base legale (article
    BO du corpus)."""
    from parcours.models import ArgumentMiroir

    arguments = (
        ArgumentMiroir.objects.filter(question=question)
        .select_related("article")
        .order_by("ordre")
    )
    return [
        {
            "ordre": argument.ordre,
            "argument": argument.argument,
            "preuve": argument.preuve_a_reunir,
            "article": argument.article,
        }
        for argument in arguments
    ]


# Abréviations dont le point ne termine pas une phrase. Le decoupage
# en phrases ne coupe jamais apres ces formes (par exemple "art. 17"
# ou "p. 600" restent dans la meme phrase).
_ABREVIATIONS = ("art", "Art", "etc", "M", "Dr", "p", "n°")
_MODELE_FIN_PHRASE = re.compile(
    "".join(f"(?<!{abbr})" for abbr in _ABREVIATIONS) + r"\.\s+"
)
_MODELE_NUMERO = re.compile(r"(?:^|\s)(\d{1,2})[.)]\s+")


def decouper_liste(texte):
    """Decoupe le texte d'un point du corpus en elements de liste,
    sans rien ajouter ni reformuler.

    Ordre des regles, deterministe :
    1. liste numerotee ("1. ... 2. ..." ou "1) ... 2) ...") quand
       les numeros forment une suite a partir de 1 ;
    2. phrases separees par un point suivi d'un espace, quand il y
       en a au moins deux ;
    3. elements separes par " ; ", quand il y en a au moins deux ;
    4. sinon, le texte entier forme un seul element.
    Un texte vide donne une liste vide : aucun element n'est invente
    quand le corpus n'en donne pas.
    """
    if texte is None:
        return []
    texte = " ".join(str(texte).split())
    if not texte:
        return []
    numeros = [int(n) for n in _MODELE_NUMERO.findall(texte)]
    if len(numeros) >= 2 and numeros == list(
        range(1, len(numeros) + 1)
    ):
        morceaux = _MODELE_NUMERO.split(texte)
        elements = [
            morceau.strip().rstrip(".")
            for morceau in morceaux
            if morceau.strip() and not morceau.strip().isdigit()
        ]
        if len(elements) >= 2:
            return elements
    phrases = [
        phrase.strip().rstrip(".")
        for phrase in _MODELE_FIN_PHRASE.split(texte)
    ]
    # Un numero seul ("1", "2") n'est jamais un element : il vient
    # du decoupage d'une liste numerotee tombee dans ce repli.
    phrases = [
        phrase for phrase in phrases if phrase and not phrase.isdigit()
    ]
    if len(phrases) >= 2:
        return phrases
    elements = [
        element.strip().rstrip(".")
        for element in texte.split(" ; ")
    ]
    elements = [element for element in elements if element]
    if len(elements) >= 2:
        return elements
    return [texte.rstrip(".")]


def contenu_parcours(question, langue="fr"):
    """Contenu d'un parcours F3 pour une question verifiee.

    Renvoie les faits (point 1), les delais (point 6), les etapes
    cochables (point 4) et les pieces cochables (point 5), plus la
    reponse complete en 8 points rendue par le moteur deterministe.
    """
    faits, _ = question.texte_point(1, langue)
    delais, _ = question.texte_point(6, langue)
    texte_etapes, _ = question.texte_point(4, langue)
    texte_pieces, _ = question.texte_point(5, langue)
    retirer = MoteurReponses._retirer_notes_internes
    return {
        "question": question,
        "faits": retirer(faits),
        "delais": retirer(delais),
        "etapes": decouper_liste(retirer(texte_etapes)),
        "pieces": decouper_liste(retirer(texte_pieces)),
        "reponse": MoteurReponses().rendre(question, langue),
    }


def points_controle(question, langue="fr"):
    """Points de controle F10 pour une question verifiee.

    Chaque point de controle est un element des points 4 et 5 du
    corpus, repris tel quel. La cle est stable ("e" pour une etape
    du point 4, "p" pour une piece du point 5, suivie de son
    numero d'ordre). Aucun point n'est invente.
    """
    contenu = contenu_parcours(question, langue)
    controles = []
    for ordre, texte in enumerate(contenu["etapes"]):
        controles.append(
            {"cle": f"e{ordre}", "origine": "etape", "texte": texte}
        )
    for ordre, texte in enumerate(contenu["pieces"]):
        controles.append(
            {"cle": f"p{ordre}", "origine": "piece", "texte": texte}
        )
    return controles
