"""Traducteur d'actes avant signature (Lot 6, section 4.14.7).

Detection deterministe des clauses risquees dans un texte
extrait. Feu ORANGE ou ROUGE uniquement, JAMAIS de feu VERT.
Mention obligatoire vers un avocat sur chaque analyse.

Les mots-cles sont normalises sans accents avant la recherche :
"solidarite" detecte "solidarité", "renonciation a tout recours"
detecte "renonciation à tout recours".

Deux destinataires sont possibles : "citoyen" (wording a la
2e personne, pour la personne qui signe) et "avocat" (wording
professionnel a la 3e personne, pour l'avocat qui conseille
son client : chaque alerte avocat est fournie dans le champ
"alerte_avocat" et ne s'adresse jamais au lecteur a la 2e
personne). Toutes les alertes francaises sont ecrites avec
les accents corrects.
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
        "alerte_avocat": (
            "Clause critique : la signature d'un reçu pour solde "
            "de tout compte peut limiter les réclamations "
            "salariales du client. Vérifier la clause et "
            "conseiller le client avant signature."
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
        "alerte_avocat": (
            "Clause critique : le client renonce à saisir le "
            "tribunal ultérieurement. Vérifier la clause et "
            "conseiller le client avant signature."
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
        "alerte_avocat": (
            "Clause engageante : la solidarité permet au créancier "
            "de réclamer la totalité de la dette au client. "
            "Vérifier le montant et conseiller le client avant "
            "signature."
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
        "alerte_avocat": (
            "Engagement de garantie : le client se porte garant. "
            "Vérifier le montant maximal et la durée de "
            "l'engagement et conseiller le client avant signature."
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
        "alerte_avocat": (
            "Pénalité de retard prévue : le contrat prévoit une "
            "pénalité en cas de retard. Vérifier le montant, le "
            "délai et les conditions de déclenchement, et "
            "conseiller le client avant signature, notamment si "
            "la pénalité est disproportionnée."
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
        "alerte_avocat": (
            "Pénalité prévue : le contrat prévoit une pénalité. "
            "Vérifier le montant, le délai et les conditions de "
            "déclenchement, et conseiller le client avant "
            "signature, notamment si la pénalité est "
            "disproportionnée."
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
        "alerte_avocat": (
            "Clause critique : le contrat prévoit une expulsion "
            "sans décision de justice. Vérifier la clause et "
            "conseiller le client avant signature."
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
        "alerte_avocat": (
            "Clause critique : le contrat prévoit une mesure prise "
            "sans décision de justice. Vérifier la clause et "
            "conseiller le client avant signature."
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
        "alerte_avocat": (
            "Dépôt de garantie : vérifier le montant. Pour un bail "
            "d'habitation, la loi limite le dépôt de garantie à "
            "deux mois de loyer. Conseiller le client avant "
            "signature."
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
        "alerte_avocat": (
            "Somme jamais remboursée : vérifier les conditions de "
            "restitution du dépôt ou de la garantie. Conseiller "
            "le client avant signature."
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
        "alerte_avocat": (
            "Sans préavis : vérifier le délai de préavis prévu par "
            "la loi pour ce type de contrat. Conseiller le client "
            "avant signature."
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
        "alerte_avocat": (
            "Résiliation immédiate : vérifier les conditions et le "
            "préavis. Une résiliation sans préavis est à examiner "
            "avant signature. Conseiller le client."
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
        "alerte_avocat": (
            "Clause critique : l'autre partie peut modifier seule "
            "le prix ou les conditions du contrat, sans l'accord "
            "du client. Vérifier la clause et conseiller le client "
            "avant signature."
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
        "alerte_avocat": (
            "Clause critique : l'autre partie peut modifier seule "
            "le prix ou les conditions du contrat, sans l'accord "
            "du client. Vérifier la clause et conseiller le client "
            "avant signature."
        ),
    },
    "se reserve le droit de modifier": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie se réserve le droit "
            "de modifier seule le prix ou les conditions."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor 7tafd b 7a9o ybeddel taman "
            "wla chourout bo7do."
        ),
        "alerte_avocat": (
            "Clause critique : l'autre partie se réserve le droit "
            "de modifier seule le prix ou les conditions. Vérifier "
            "la clause et conseiller le client avant signature."
        ),
    },
    "renonce a tout recours": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez à saisir le tribunal "
            "ultérieurement."
        ),
        "alerte_darija": (
            "7di rassek : had l'jomla kat3ni anak katnazel 3la 7a9ek "
            "bach temchi l'ma7kama."
        ),
        "alerte_avocat": (
            "Clause critique : le client renonce à saisir le "
            "tribunal ultérieurement. Vérifier la clause et "
            "conseiller le client avant signature."
        ),
    },
    "renonciation a toute action": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez à toute action en "
            "justice contre l'autre partie."
        ),
        "alerte_darija": (
            "7di rassek : katnazel 3la ay da3wa 9dam l'ma7kama "
            "ded taraf lakhor."
        ),
        "alerte_avocat": (
            "Clause critique : le client renonce à toute action en "
            "justice contre l'autre partie. Vérifier la clause et "
            "conseiller le client avant signature."
        ),
    },
    "renonciation a tout droit": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : vous renoncez à tous vos droits "
            "liés à ce contrat."
        ),
        "alerte_darija": (
            "7di rassek : katnazel 3la ga3 l'7o9o9 dyalek f had "
            "l'3a9d."
        ),
        "alerte_avocat": (
            "Clause critique : le client renonce à tous ses droits "
            "liés à ce contrat. Vérifier la clause et conseiller "
            "le client avant signature."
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
        "alerte_avocat": (
            "Clause critique : aucun recours ne serait possible "
            "pour le client contre l'autre partie. Vérifier la "
            "clause et conseiller le client avant signature."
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
        "alerte_avocat": (
            "Clause critique : aucun recours ne serait possible "
            "pour le client contre l'autre partie. Vérifier la "
            "clause et conseiller le client avant signature."
        ),
    },
    "exoneration de responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie s'exonère de sa "
            "responsabilité, même quand elle est en faute."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor kay7eyyed 3lih l'mas2ouliya, "
            "7ta ila kan ghalet."
        ),
        "alerte_avocat": (
            "Clause critique : l'autre partie s'exonère de sa "
            "responsabilité, même quand elle est en faute. Vérifier "
            "la clause et conseiller le client avant signature."
        ),
    },
    "exonere de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie est exonérée de "
            "toute responsabilité."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor m3fi men ay mas2ouliya."
        ),
        "alerte_avocat": (
            "Clause critique : l'autre partie est exonérée de "
            "toute responsabilité. Vérifier la clause et "
            "conseiller le client avant signature."
        ),
    },
    "exoneree de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie est exonérée de "
            "toute responsabilité."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor m3fi men ay mas2ouliya."
        ),
        "alerte_avocat": (
            "Clause critique : l'autre partie est exonérée de "
            "toute responsabilité. Vérifier la clause et "
            "conseiller le client avant signature."
        ),
    },
    "degage de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie se dégage de toute "
            "responsabilité."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor kaytberre2 men ay "
            "mas2ouliya."
        ),
        "alerte_avocat": (
            "Clause critique : l'autre partie se dégage de toute "
            "responsabilité. Vérifier la clause et conseiller le "
            "client avant signature."
        ),
    },
    "decharge de toute responsabilite": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'autre partie est déchargée de "
            "toute responsabilité."
        ),
        "alerte_darija": (
            "7di rassek : taraf lakhor m3fi men ay mas2ouliya."
        ),
        "alerte_avocat": (
            "Clause critique : l'autre partie est déchargée de "
            "toute responsabilité. Vérifier la clause et "
            "conseiller le client avant signature."
        ),
    },
    "meme en cas de faute grave": {
        "niveau": "ROUGE",
        "alerte_fr": (
            "Clause critique : l'exonération s'applique même en "
            "cas de faute grave de l'autre partie."
        ),
        "alerte_darija": (
            "7di rassek : l'i3fa2 kaytb9a 7ta ila taraf lakhor "
            "dar ghalta kbira."
        ),
        "alerte_avocat": (
            "Clause critique : l'exonération s'applique même en "
            "cas de faute grave de l'autre partie. Vérifier la "
            "clause et conseiller le client avant signature."
        ),
    },
    "limitation de responsabilite": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Limitation de responsabilité : vérifiez le plafond "
            "et ce qu'il couvre vraiment."
        ),
        "alerte_darija": (
            "Red l'bal : ta7did l'mas2ouliya, chouf l'7ed "
            "l'a9sa o ach kayghetti."
        ),
        "alerte_avocat": (
            "Limitation de responsabilité : vérifier le plafond "
            "et ce qu'il couvre vraiment. Conseiller le client "
            "avant signature."
        ),
    },
    "responsabilite est limitee": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Responsabilité limitée : vérifiez le plafond "
            "et ce qu'il couvre vraiment."
        ),
        "alerte_darija": (
            "Red l'bal : l'mas2ouliya m7eddeda, chouf l'7ed "
            "l'a9sa o ach kayghetti."
        ),
        "alerte_avocat": (
            "Responsabilité limitée : vérifier le plafond et ce "
            "qu'il couvre vraiment. Conseiller le client avant "
            "signature."
        ),
    },
    "tacite reconduction": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Reconduction tacite : le contrat se renouvelle "
            "automatiquement si vous ne le dénoncez pas à temps. "
            "Notez la date limite de dénonciation."
        ),
        "alerte_darija": (
            "Red l'bal : l'3a9d kaytjedded bo7do ila ma "
            "l'ghitihch f l'wa9t. 3ellem tarikh l'ilgha2."
        ),
        "alerte_avocat": (
            "Reconduction tacite : le contrat se renouvelle "
            "automatiquement si le client ne le dénonce pas à "
            "temps. Noter la date limite de dénonciation et "
            "conseiller le client avant signature."
        ),
    },
    "resiliation unilaterale": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Résiliation unilatérale : l'autre partie peut mettre "
            "fin au contrat seule. Vérifiez les conditions et le "
            "préavis."
        ),
        "alerte_darija": (
            "Red l'bal : taraf lakhor y9der yfsekh l'3a9d bo7do, "
            "chouf chourout o l'ich3ar."
        ),
        "alerte_avocat": (
            "Résiliation unilatérale : l'autre partie peut mettre "
            "fin au contrat seule. Vérifier les conditions et le "
            "préavis et conseiller le client avant signature."
        ),
    },
    "acompte non remboursable": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Acompte non remboursable : la somme versée ne serait "
            "pas rendue, même en cas d'annulation."
        ),
        "alerte_darija": (
            "Red l'bal : tasbiq ma kayterj3ch, 7ta ila l'gha "
            "l'3a9d."
        ),
        "alerte_avocat": (
            "Acompte non remboursable : la somme versée ne serait "
            "pas rendue, même en cas d'annulation. Vérifier la "
            "clause et conseiller le client avant signature."
        ),
    },
    "arrhes non remboursables": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Arrhes non remboursables : la somme versée ne serait "
            "pas rendue, même en cas d'annulation."
        ),
        "alerte_darija": (
            "Red l'bal : l'3arboun ma kayterj3ch, 7ta ila l'gha "
            "l'3a9d."
        ),
        "alerte_avocat": (
            "Arrhes non remboursables : la somme versée ne serait "
            "pas rendue, même en cas d'annulation. Vérifier la "
            "clause et conseiller le client avant signature."
        ),
    },
    "non remboursable": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Somme non remboursable : la somme versée ne serait "
            "pas rendue, même en cas d'annulation."
        ),
        "alerte_darija": (
            "Red l'bal : flouss ma kayterj3ouch, 7ta ila l'gha "
            "l'3a9d."
        ),
        "alerte_avocat": (
            "Somme non remboursable : la somme versée ne serait "
            "pas rendue, même en cas d'annulation. Vérifier la "
            "clause et conseiller le client avant signature."
        ),
    },
    "aucun droit de retractation": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Aucun droit de rétractation : vérifiez si la loi vous "
            "donne pourtant un délai pour revenir sur votre "
            "engagement."
        ),
        "alerte_darija": (
            "Red l'bal : ma 3andekch 7a9 tteraje3, sewwel wach "
            "l'9anoun kay3tik ajal."
        ),
        "alerte_avocat": (
            "Aucun droit de rétractation : vérifier si la loi "
            "donne pourtant au client un délai pour revenir sur "
            "son engagement. Conseiller le client avant signature."
        ),
    },
    "sans possibilite de retractation": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Sans possibilité de rétractation : vérifiez si la loi "
            "vous donne pourtant un délai pour revenir sur votre "
            "engagement."
        ),
        "alerte_darija": (
            "Red l'bal : bla imkanya tteraje3, sewwel wach "
            "l'9anoun kay3tik ajal."
        ),
        "alerte_avocat": (
            "Sans possibilité de rétractation : vérifier si la loi "
            "donne pourtant au client un délai pour revenir sur "
            "son engagement. Conseiller le client avant signature."
        ),
    },
    "competence exclusive": {
        "niveau": "ORANGE",
        "alerte_fr": (
            "Compétence exclusive : seul un tribunal précis "
            "serait compétent en cas de litige. Vérifiez que ce "
            "tribunal vous convient."
        ),
        "alerte_darija": (
            "Red l'bal : ghir ma7kama wa7da ghadi tkoun "
            "mokhtassa f 7alat niz3, chouf wach mnasba lik."
        ),
        "alerte_avocat": (
            "Compétence exclusive : seul un tribunal précis "
            "serait compétent en cas de litige. Vérifier que ce "
            "tribunal convient au client et conseiller le client "
            "avant signature."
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


def analyser_clauses_avant_signature(texte_extrait, destinataire="citoyen"):
    """Analyse un texte et retourne le feu (ORANGE ou ROUGE),
    les clauses detectees et la mention obligatoire.

    Le feu est ORANGE par defaut, ROUGE des qu'une clause rouge
    est detectee, JAMAIS VERT, meme sur un texte anodin.

    ``destinataire`` vaut "citoyen" (defaut, wording a la 2e
    personne dans "alerte_fr") ou "avocat" : chaque clause
    detectee porte alors en plus un champ "alerte_avocat",
    redige a la 3e personne pour un avocat qui conseille son
    client, avec les accents corrects.
    """
    if destinataire not in ("citoyen", "avocat"):
        raise ValueError("destinataire doit etre 'citoyen' ou 'avocat'.")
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
        alerte = {
            "clause_detectee": mot_cle,
            "feu": info["niveau"],
            "alerte_fr": info["alerte_fr"],
            "alerte_darija": info["alerte_darija"],
        }
        if destinataire == "avocat":
            alerte["alerte_avocat"] = info["alerte_avocat"]
        alertes.append(alerte)
        mots_detectes.append(mot_cle)
        if info["niveau"] == "ROUGE":
            niveau_global = "ROUGE"
    return {
        "feu": niveau_global,
        "clauses_detectees": alertes,
        "mention_obligatoire": MENTION_OBLIGATOIRE,
        "destinataire": destinataire,
    }
