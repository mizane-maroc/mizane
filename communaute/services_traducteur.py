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
    for mot_cle, info in CLAUSES_A_RISQUE.items():
        if mot_cle in texte_normalise:
            alertes.append(
                {
                    "clause_detectee": mot_cle,
                    "feu": info["niveau"],
                    "alerte_fr": info["alerte_fr"],
                    "alerte_darija": info["alerte_darija"],
                }
            )
            if info["niveau"] == "ROUGE":
                niveau_global = "ROUGE"
    return {
        "feu": niveau_global,
        "clauses_detectees": alertes,
        "mention_obligatoire": MENTION_OBLIGATOIRE,
    }
