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
    # Angles morts releves au test avocat live du 8 decembre 2026 :
    # modification unilaterale, renonciation formulee autrement
    # que "renonciation a tout recours", exoneration de
    # responsabilite, et autres clauses abusives evidentes.
    "modification unilaterale": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie peut modifier seule "
            "le prix ou les conditions du contrat, sans votre accord."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor y9der ybeddel taman wla "
            "chourout bo7do, bla l'mouwafa9a dyalek."
        ),
    },
    "modifier unilateralement": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie peut modifier seule "
            "le prix ou les conditions du contrat, sans votre accord."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor y9der ybeddel taman wla "
            "chourout bo7do, bla l'mouwafa9a dyalek."
        ),
    },
    "se reserve le droit de modifier": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie se reserve le droit "
            "de modifier seule le prix ou les conditions."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor 7tafd b 7a9o ybeddel taman "
            "wla chourout bo7do."
        ),
    },
    "renonce a tout recours": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez a saisir le tribunal "
            "ulterieurement."
        ),
        "alerte_darija": (
            "7di rassek : had l'jomla kat3ni anak katnazel 3la 7a9ek "
            "bach temchi l'ma7kama."
        ),
    },
    "renonciation a toute action": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez a toute action en "
            "justice contre l'autre partie."
        ),
        "alerte_darija": (
            "7di rassek : katnazel 3la ay da3wa 9dam l'ma7kama "
            "ded taraf lakhor."
        ),
    },
    "renonciation a tout droit": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez a tous vos droits "
            "lies a ce contrat."
        ),
        "alerte_darija": (
            "7di rassek : katnazel 3la ga3 l'7o9o9 dyalek f had "
            "l'3a9d."
        ),
    },
    "sans recours possible": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : aucun recours ne serait possible "
            "contre l'autre partie."
        ),
        "alerte_darija": (
            "7di rassek : ma ghadi yb9a 3andek 7ta tri9 bach "
            "t3tared 3la taraf lakhor."
        ),
    },
    "aucun recours possible": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : aucun recours ne serait possible "
            "contre l'autre partie."
        ),
        "alerte_darija": (
            "7di rassek : ma ghadi yb9a 3andek 7ta tri9 bach "
            "t3tared 3la taraf lakhor."
        ),
    },
    "exoneration de responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie s'exonere de sa "
            "responsabilite, meme quand elle est en faute."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor kay7eyyed 3lih l'mas2ouliya, "
            "7ta ila kan ghalet."
        ),
    },
    "exonere de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie est exoneree de "
            "toute responsabilite."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor m3fi men ay mas2ouliya."
        ),
    },
    "exoneree de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie est exoneree de "
            "toute responsabilite."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor m3fi men ay mas2ouliya."
        ),
    },
    "degage de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie se degage de toute "
            "responsabilite."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor kaytberre2 men ay "
            "mas2ouliya."
        ),
    },
    "decharge de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie est dechargee de "
            "toute responsabilite."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor m3fi men ay mas2ouliya."
        ),
    },
    "meme en cas de faute grave": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'exoneration s'applique meme en "
            "cas de faute grave de l'autre partie."
        ),
        "alerte_darija": (
            "7di rassek : l'i3fa2 kaytb9a 7ta ila taraf lakhor "
            "dar ghalta kbira."
        ),
    },
    "limitation de responsabilite": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Limitation de responsabilite : verifiez le plafond "
            "et ce qu'il couvre vraiment."
        ),
        "alerte_darija": (
            "Red l'bal : ta7did l'mas2ouliya, chouf l'7ed "
            "l'a9sa o ach kayghetti."
        ),
    },
    "responsabilite est limitee": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Responsabilite limitee : verifiez le plafond "
            "et ce qu'il couvre vraiment."
        ),
        "alerte_darija": (
            "Red l'bal : l'mas2ouliya m7eddeda, chouf l'7ed "
            "l'a9sa o ach kayghetti."
        ),
    },
    "tacite reconduction": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Reconduction tacite : le contrat se renouvelle "
            "automatiquement si vous ne le denoncez pas a temps. "
            "Notez la date limite de denonciation."
        ),
        "alerte_darija": (
            "Red l'bal : l'3a9d kaytjedded bo7do ila ma "
            "l'ghitihch f l'wa9t. 3ellem tarikh l'ilgha2."
        ),
    },
    "resiliation unilaterale": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Resiliation unilaterale : l'autre partie peut mettre "
            "fin au contrat seule. Verifiez les conditions et le "
            "preavis."
        ),
        "alerte_darija": (
            "Red l'bal : taraf lakhor y9der yfsekh l'3a9d bo7do, "
            "chouf chourout o l'ich3ar."
        ),
    },
    "acompte non remboursable": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Acompte non remboursable : la somme versee ne serait "
            "pas rendue, meme en cas d'annulation."
        ),
        "alerte_darija": (
            "Red l'bal : tasbiq ma kayterj3ch, 7ta ila l'gha "
            "l'3a9d."
        ),
    },
    "arrhes non remboursables": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Arrhes non remboursables : la somme versee ne serait "
            "pas rendue, meme en cas d'annulation."
        ),
        "alerte_darija": (
            "Red l'bal : l'3arboun ma kayterj3ch, 7ta ila l'gha "
            "l'3a9d."
        ),
    },
    "non remboursable": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Somme non remboursable : la somme versee ne serait "
            "pas rendue, meme en cas d'annulation."
        ),
        "alerte_darija": (
            "Red l'bal : flouss ma kayterj3ouch, 7ta ila l'gha "
            "l'3a9d."
        ),
    },
    "aucun droit de retractation": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Aucun droit de retractation : verifiez si la loi vous "
            "donne pourtant un delai pour revenir sur votre "
            "engagement."
        ),
        "alerte_darija": (
            "Red l'bal : ma 3andekch 7a9 tteraje3, sewwel wach "
            "l'9anoun kay3tik ajal."
        ),
    },
    "sans possibilite de retractation": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Sans possibilite de retractation : verifiez si la loi "
            "vous donne pourtant un delai pour revenir sur votre "
            "engagement."
        ),
        "alerte_darija": (
            "Red l'bal : bla imkanya tteraje3, sewwel wach "
            "l'9anoun kay3tik ajal."
        ),
    },
    "competence exclusive": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Competence exclusive : seul un tribunal precise "
            "serait competent en cas de litige. Verifiez que ce "
            "tribunal vous convient."
        ),
        "alerte_darija": (
            "Red l'bal : ghir ma7kama wa7da ghadi tkoun "
            "mokhtassa f 7alat niz3, chouf wach mnasba lik."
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
