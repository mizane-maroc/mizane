"""Constantes partagees par toutes les applications Mizane.

Aucune valeur juridique ici : seulement des listes fermees de choix
techniques (roles, langues, paliers, statuts) issues de l'architecture.
"""
from django.utils.translation import gettext_lazy as _

# Roles (architecture, section 5.1). Le MRE n'est pas un role technique
# separe : c'est un profil de citoyen, marque par Citoyen.est_mre.
ROLE_CITOYEN = "citoyen"
ROLE_AVOCAT = "avocat"
ROLE_ADMIN = "admin"
ROLES = [
    (ROLE_CITOYEN, _("Citoyen")),
    (ROLE_AVOCAT, _("Avocat")),
    (ROLE_ADMIN, _("Admin")),
]

# Langues de la plateforme : francais, arabe, darija, anglais.
LANGUE_FR = "fr"
LANGUE_AR = "ar"
LANGUE_DARIJA = "dar"
LANGUE_EN = "en"
LANGUES = [
    (LANGUE_FR, _("Francais")),
    (LANGUE_AR, _("Arabe")),
    (LANGUE_DARIJA, _("Darija")),
    (LANGUE_EN, _("English")),
]

# Lot 1 (2026-12-07) : langue a poser sur les champs de saisie de
# date, pour que le navigateur affiche la date dans la langue du
# site au lieu de son propre format (mm/dd/yyyy). La darija
# utilise l'arabe, comme pour le reste de l'interface.
LANGUES_CHAMP_DATE = {
    LANGUE_FR: "fr-FR",
    LANGUE_EN: "en-GB",
    LANGUE_AR: "ar",
    LANGUE_DARIJA: "ar",
}

# Paliers des avocats (architecture, section 3.3).
PALIER_1 = 1
PALIER_2 = 2
PALIER_3 = 3
PALIERS = [
    (PALIER_1, _("Palier 1")),
    (PALIER_2, _("Palier 2")),
    (PALIER_3, _("Palier 3")),
]

# Specialites des avocats : grands domaines de pratique au Maroc.
SPECIALITES = [
    ('famille', _('Droit de la famille')),
    ('penal', _('Droit pénal')),
    ('affaires', _('Droit des affaires et droit commercial')),
    ('travail', _('Droit du travail et droit social')),
    ('immobilier', _('Droit immobilier et foncier')),
    ('civil_assurances', _('Droit civil et des assurances')),
    ('administratif_fiscal', _('Droit administratif et fiscal')),
    ('etrangers', _('Droit des étrangers')),
    ('propriete_intellectuelle', _('Propriété intellectuelle et numérique')),
    ('arbitrage_mediation', _('Arbitrage et médiation')),
]

# Statuts de verification d'un contenu juridique.
STATUT_PUBLIE = "publie"
STATUT_EN_VERIFICATION = "en_verification"
STATUT_A_REVERIFIER = "a_reverifier"
STATUTS_VERIFICATION = [
    (STATUT_PUBLIE, _("Publie")),
    (STATUT_EN_VERIFICATION, _("En verification")),
    (STATUT_A_REVERIFIER, _("A re-verifier")),
]

# Statuts d'un article du Bulletin officiel.
ARTICLE_EN_VIGUEUR = "en_vigueur"
ARTICLE_MODIFIE = "modifie"
ARTICLE_ABROGE = "abroge"
STATUTS_ARTICLE = [
    (ARTICLE_EN_VIGUEUR, _("En vigueur")),
    (ARTICLE_MODIFIE, _("Modifie")),
    (ARTICLE_ABROGE, _("Abroge")),
]

# Statuts d'un dossier F8.
DOSSIER_NOUVEAU = "nouveau"
DOSSIER_ACCEPTE = "accepte"
DOSSIER_REFUSE = "refuse"
DOSSIER_EXPIRE = "expire"
DOSSIER_LIBERE = "libere"
STATUTS_DOSSIER = [
    (DOSSIER_NOUVEAU, _("Nouveau")),
    (DOSSIER_ACCEPTE, _("Accepte")),
    (DOSSIER_REFUSE, _("Refuse")),
    (DOSSIER_EXPIRE, _("Expire")),
    (DOSSIER_LIBERE, _("Libere")),
]

# Statuts d'un abonnement.
ABONNEMENT_ACTIF = "actif"
ABONNEMENT_EN_ATTENTE = "en_attente"
ABONNEMENT_EXPIRE = "expire"
ABONNEMENT_ANNULE = "annule"
ABONNEMENT_EN_PAUSE = "en_pause"
STATUTS_ABONNEMENT = [
    (ABONNEMENT_ACTIF, _("Actif")),
    (ABONNEMENT_EN_ATTENTE, _("En attente de paiement")),
    (ABONNEMENT_EXPIRE, _("Expire")),
    (ABONNEMENT_ANNULE, _("Annule")),
    (ABONNEMENT_EN_PAUSE, _("En pause")),
]

# Statuts d'un paiement.
PAIEMENT_EN_ATTENTE = "en_attente"
PAIEMENT_CONFIRME = "confirme"
PAIEMENT_ECHOUE = "echoue"
PAIEMENT_REMBOURSE = "rembourse"
STATUTS_PAIEMENT = [
    (PAIEMENT_EN_ATTENTE, _("En attente")),
    (PAIEMENT_CONFIRME, _("Confirme")),
    (PAIEMENT_ECHOUE, _("Echoue")),
    (PAIEMENT_REMBOURSE, _("Rembourse")),
]

# Moyens de paiement (lot 5, section 4.13). Aucun numero de carte
# n'est jamais stocke, quel que soit le moyen.
MOYEN_CMI = "CMI"
MOYEN_MOBILE_MONEY = "mobile_money"
MOYEN_ESPECES = "especes"
MOYEN_BON_PREPAYE = "bon_prepaye"
MOYENS_PAIEMENT = [
    (MOYEN_CMI, _("Carte bancaire CMI / Virement")),
    (MOYEN_MOBILE_MONEY, _("Mobile Money")),
    (MOYEN_ESPECES, _("Especes chez un agent")),
    (MOYEN_BON_PREPAYE, _("Bon prepaye")),
]

SPECIALITES_DOMAINES = {'famille': ['famille', 'successions', 'etat-civil', 'deces', 'protection-enfance', 'personnes-agees'], 'penal': ['penal', 'droit-penal-special', 'procedure-penale', 'detention-apres-peine', 'police-gendarmerie-fonctionnaires', 'cybercriminalite', 'violences-protection-victimes', 'victimes', 'justice-mineurs', 'forets-chasse-armes', 'jeux-argent', 'transparence-corruption'], 'affaires': ['commercial', 'sarl', 'societes-autres', 'concurrence', 'consommation', 'credit-banque', 'recouvrement', 'surendettement', 'investissement', 'marches-capitaux', 'finance-participative', 'crypto-actifs', 'auto-entrepreneur', 'cooperatives', 'artisanat', 'agriculture-monde-rural', 'mines', 'peche', 'influenceurs', 'professions-reglementees', 'douanes-changes', 'droit-maritime', 'aviation', 'tourisme-droits-voyageur', 'transports-voyageurs'], 'travail': ['travail', 'travail-domestique', 'travailleurs-plateformes', 'accidents-travail-maladies-professionnelles', 'prestations-sociales-cnss', 'retraite', 'partis-syndicats-greve', 'aides-sociales', 'handicap'], 'immobilier': ['immobilier', 'droit-foncier', 'bail', 'bail-commercial', 'copropriete', 'construction', 'urbanisme', 'vefa', 'expropriation', 'terres-collectives-melk-habous', 'voisinage'], 'civil_assurances': ['doc', 'assurances', 'circulation', 'catastrophes-naturelles-indemnisation', 'responsabilite-medicale', 'procedure-civile', 'tribunal', 'associations', 'culture', 'sport', 'animaux-errants', 'securite-sanitaire-aliments', 'sante', 'energie-solaire', 'eau-electricite-telecoms', 'environnement'], 'administratif_fiscal': ['administratif', 'fiscal', 'collectivites', 'marches-publics', 'constitution', 'electoral', 'libertes-publiques', 'service-militaire', 'education', 'enseignement-superieur', 'professions-justice', 'fonction-publique'], 'etrangers': ['droit-etrangers', 'nationalite-sejour', 'mre', 'droit-international-prive'], 'propriete_intellectuelle': ['propriete-intellectuelle', 'numerique', 'protection-donnees', 'presse-medias-liberte-expression'], 'arbitrage_mediation': ['mediation-arbitrage']}
