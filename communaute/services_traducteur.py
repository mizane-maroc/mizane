"""Traducteur d'actes avant signature (Lot 6, section 4.14.7).

Detection deterministe des clauses risquees dans un texte
extrait. Feu ORANGE ou ROUGE uniquement, JAMAIS de feu VERT.
Mention obligatoire vers un avocat sur chaque analyse.

Les mots-cles sont normalises sans accents avant la recherche :
"solidarite" detecte "solidarité", "renonciation a tout recours"
detecte "renonciation à tout recours".
"""
import unicodedata

MENTION_OBLIGATOIRE = (
    "Demande à un avocat avant de signer. "
    "Mizane ne valide jamais un document."
)

CLAUSES_A_RISQUE = {
    "solde de tout compte": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : signer un reçu pour solde de tout "
            "compte peut limiter vos réclamations salariales."
        ),
        "alerte_darija": (
            "7di rassek : ila seniti 3la tasfiyat 7isab "
            "(solde de tout compte), t9der tdaye3 7a9ek f ta3widat."
        ),
    },
    "renonciation a tout recours": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez à saisir le tribunal "
            "ultérieurement."
        ),
        "alerte_darija": (
            "7di rassek : had l'jomla kat3ni anak katnazel 3la 7a9ek "
            "bach temchi l'ma7kama."
        ),
    },
    "solidarite": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Clause engageante : la solidarité permet au créancier de "
            "vous réclamer la totalité de la dette."
        ),
        "alerte_darija": (
            "Red l'bal : had l'iltizam kaykhalli mol l'flouss ytalbek "
            "b ddin kamel bo7dek."
        ),
    },
    "caution": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Engagement de garantie : vérifiez le montant maximal et "
            "la durée de votre engagement."
        ),
        "alerte_darija": (
            "Red l'bal : nta katdamen chi wahed akhor, chouf mzyan "
            "l'mablagh o l'modda 9bel ma tseni."
        ),
    },
    "penalite de retard": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Pénalité de retard prévue : vérifiez le montant, le "
            "délai et les conditions de déclenchement. Une pénalité "
            "disproportionnée est à faire vérifier par un avocat."
        ),
        "alerte_darija": (
            "Red l'bal : gharama 3la ta2khir, chouf l'mablagh o "
            "l'ajal, ila kant kbira bzaf sewwel mohami."
        ),
    },
    "penalite": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Pénalité prévue : vérifiez le montant, le délai et les "
            "conditions de déclenchement. Une pénalité "
            "disproportionnée est à faire vérifier par un avocat."
        ),
        "alerte_darija": (
            "Red l'bal : gharama m7eddeda f l'3a9d, chouf l'mablagh "
            "o chourout, ila kant kbira bzaf sewwel mohami."
        ),
    },
    "expulsion sans decision de justice": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : une expulsion sans décision de "
            "justice est à faire vérifier par un avocat avant de "
            "signer."
        ),
        "alerte_darija": (
            "7di rassek : l'ikhraj bla 7okm dyal l'ma7kama, "
            "sewwel mohami 9bel ma tseni."
        ),
    },
    "sans decision de justice": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : une mesure prise sans décision de "
            "justice est à faire vérifier par un avocat avant de "
            "signer."
        ),
        "alerte_darija": (
            "7di rassek : chi ijra2 bla 7okm dyal l'ma7kama, "
            "sewwel mohami 9bel ma tseni."
        ),
    },
    "depot de garantie": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Dépôt de garantie : vérifiez le montant. Pour un bail "
            "d'habitation, la loi limite le dépôt de garantie à "
            "deux mois de loyer."
        ),
        "alerte_darija": (
            "Red l'bal : damana, chouf l'mablagh. F l'kra dyal "
            "soukna, l'9anoun kay7edded damana f 2 chhour dyal l'kra."
        ),
    },
    "jamais rembourse": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Somme jamais remboursée : vérifiez les conditions de "
            "restitution du dépôt ou de la garantie avant de signer."
        ),
        "alerte_darija": (
            "Red l'bal : flouss ma kayterj3ouch, chouf chourout "
            "l'istirja3 9bel ma tseni."
        ),
    },
    "sans preavis": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Sans préavis : vérifiez le délai de préavis prévu par "
            "la loi pour ce type de contrat."
        ),
        "alerte_darija": (
            "Red l'bal : bla ich3ar, chouf l'ajal dyal l'ich3ar "
            "lli kay7edded l'9anoun."
        ),
    },
    "resiliation immediate": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Résiliation immédiate : vérifiez les conditions et le "
            "préavis. Une résiliation sans préavis est à faire "
            "vérifier par un avocat."
        ),
        "alerte_darija": (
            "Red l'bal : faskh fawri, chouf chourout o l'ich3ar, "
            "sewwel mohami 9bel ma tseni."
        ),
    },
}


def _normaliser(texte):
    """Minuscules sans accents : decompose les caracteres et
    retire les signes diacritiques."""
    decompose = unicodedata.normalize("NFD", (texte or "").lower())
    return "".join(
        caractere
        for caractere in decompose
        if unicodedata.category(caractere) != "Mn"
    )


def analyser_clauses_avant_signature(texte_extrait):
    """Analyse un texte et retourne le feu (ORANGE ou ROUGE),
    les clauses detectees et la mention obligatoire.

    Le feu est ORANGE par defaut, ROUGE des qu'une clause rouge
    est detectee, JAMAIS VERT, meme sur un texte anodin.
    """
    texte_normalise = _normaliser(texte_extrait)
    alertes = []
    niveau_global = "ORANGE"
    mots_detectes = []
    for mot_cle, info in CLAUSES_A_RISQUE.items():
        if mot_cle not in texte_normalise:
            continue
        # Une formule courte incluse dans une formule longue deja
        # detectee ne cree pas une deuxieme alerte (ex. "sans
        # decision de justice" dans "expulsion sans decision de
        # justice").
        if any(mot_cle in mot for mot in mots_detectes):
            continue
        alertes.append(
            {
                "clause_detectee": mot_cle,
                "feu": info["niveau"],
                "alerte_fr": info["alerte_fr"],
                "alerte_darija": info["alerte_darija"],
            }
        )
        mots_detectes.append(mot_cle)
        if info["niveau"] == "ROUGE":
            niveau_global = "ROUGE"
    return {
        "feu": niveau_global,
        "clauses_detectees": alertes,
        "mention_obligatoire": MENTION_OBLIGATOIRE,
    }
