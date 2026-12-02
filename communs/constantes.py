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

# Paliers des avocats (architecture, section 3.3).
PALIER_1 = 1
PALIER_2 = 2
PALIER_3 = 3
PALIERS = [
    (PALIER_1, _("Palier 1")),
    (PALIER_2, _("Palier 2")),
    (PALIER_3, _("Palier 3")),
]

# Specialites des avocats : les 100 domaines Mizane.
SPECIALITES = [
    ('accidents_du_travail_et_maladies_professionnelles', _('Accidents du Travail et Maladies Professionnelles')),
    ('administratif', _('Droit Administratif')),
    ('agriculture_et_monde_rural', _('Agriculture et Monde Rural')),
    ('aides_sociales_et_rsu', _('Aides sociales et RSU')),
    ('animaux_errants', _('Animaux Errants')),
    ('artisanat', _('Artisanat')),
    ('associations', _('Associations')),
    ('assurances', _('Assurances')),
    ('auto_entrepreneur_et_independants', _('Auto-entrepreneur et indépendants')),
    ('aviation', _('Aviation')),
    ('bail_commercial', _('Bail Commercial')),
    ('bail_location_residentielle', _('Bail / Location Résidentielle')),
    ('catastrophes_naturelles_et_indemnisation', _('Catastrophes Naturelles et Indemnisation')),
    ('circulation', _('Circulation et Accidents')),
    ('collectivites_territoriales_et_services_communaux', _('Collectivités territoriales et services communaux')),
    ('commercial', _('Droit Commercial')),
    ('concurrence', _('Concurrence')),
    ('consommation', _('Consommation')),
    ('constitution', _('Constitution')),
    ('construction', _('Construction')),
    ('cooperatives', _('Coopératives')),
    ('copropriete_des_immeubles_batis', _('Copropriété des Immeubles Bâtis')),
    ('banque', _('Crédit et Banque')),
    ('crypto_actifs', _('Crypto-actifs')),
    ('culture', _('Culture')),
    ('cybercriminalite', _('Cybercriminalité')),
    ('deces_et_demarches_apres_un_deces', _('Décès et Démarches Après Un Décès')),
    ('detention_droits_des_detenus_et_apres_la_peine', _('Détention, Droits des Détenus et Après la Peine')),
    ('doc_dahir_des_obligations_et_contrats', _('DOC, Dahir des obligations et contrats')),
    ('douane_changes', _('Douanes et changes')),
    ('droit_des_etrangers', _('Droit des Étrangers')),
    ('foncier', _('Droit foncier')),
    ('international_prive', _('Droit international privé')),
    ('maritime', _('Droit maritime')),
    ('droit_penal_special', _('Droit Pénal Spécial')),
    ('eau_electricite_et_telecoms', _('Eau, Électricité et Télécoms')),
    ('education', _('Éducation')),
    ('droit_electoral', _('Droit électoral')),
    ('energie_et_solaire', _('Énergie et Solaire')),
    ('enseignement_superieur', _('Enseignement Supérieur')),
    ('environnement', _('Environnement')),
    ('etat_civil', _('État civil')),
    ('expropriation', _("Expropriation pour cause d'utilité publique")),
    ('famille', _('Famille')),
    ('finance_participative', _('Finance Participative')),
    ('fiscal', _('Droit Fiscal')),
    ('fonction_publique', _('Fonction publique')),
    ('forets_chasse_et_armes', _('Forêts, chasse et armes')),
    ('handicap', _('Handicap')),
    ('immobilier', _('Immobilier / Achat-vente')),
    ('influenceurs_publicite_et_commerce_en_ligne', _('Influenceurs, Publicité et Commerce en Ligne')),
    ('investissement', _('Investissement')),
    ('jeux_d_argent_loterie_et_paris', _("Jeux D'argent, Loterie et Paris")),
    ('justice_des_mineurs', _('Justice des Mineurs')),
    ('libertes_publiques_manifester_et_petitionner', _('Libertés Publiques : Manifester et Pétitionner')),
    ('marches_de_capitaux', _('Marchés de capitaux')),
    ('marches_publics', _("Marchés publics et appels d'offres")),
    ('arbitrage_mediation', _('Médiation et arbitrage')),
    ('mines_carrieres_et_hydrocarbures', _('Mines, carrières et hydrocarbures')),
    ('mre', _('Droits des MRE')),
    ('nationalite_et_sejour', _('Nationalité et Séjour')),
    ('numerique', _('Droit du Numérique')),
    ('partis_politiques_syndicats_et_greve', _('Partis politiques, syndicats et grève')),
    ('peche_littoral', _('Mer, pêche artisanale et littoral')),
    ('penal', _('Pénal')),
    ('personnes_agees', _('Personnes Âgées')),
    ('citoyen_face_a_la_police_a_la_gendarmerie_et_aux_fonctionnai', _('Citoyen Face À la Police, À la Gendarmerie et aux Fonctionnaires')),
    ('presse_medias_et_liberte_d_expression', _("Presse, Médias et Liberté D'expression")),
    ('prestations_sociales_et_cnss', _('Prestations Sociales et CNSS')),
    ('procedure_civile', _('Procédure Civile')),
    ('procedure_penale', _('Procédure Pénale')),
    ('les_professions_de_la_justice_et_leur_cadre_legal', _('Les Professions de la Justice et Leur Cadre Légal')),
    ('les_professions_reglementees_hors_justice', _('Les Professions Reglementees Hors Justice')),
    ('propriete_intellectuelle', _('Propriété Intellectuelle')),
    ('protection_des_donnees', _('Protection des Données')),
    ('protection_de_l_enfance', _("Protection de L'enfance")),
    ('recouvrement_de_creances', _('Recouvrement de créances')),
    ('la_responsabilite_medicale', _('La Responsabilite Medicale')),
    ('retraite_et_pensions', _('Retraite et pensions')),
    ('sante', _('Santé')),
    ('societes', _('SARL / Associés')),
    ('securite_sanitaire_des_aliments', _('Sécurité sanitaire des aliments')),
    ('service_militaire', _('Service Militaire')),
    ('societes_autres', _('Sociétés autres que SARL')),
    ('sport', _('Sport')),
    ('successions', _('Successions / Héritage')),
    ('surendettement', _('Surendettement et interdit bancaire')),
    ('terres_collectives_melk_et_habous', _('Terres Collectives, Melk et Habous')),
    ('tourisme_et_droits_du_voyageur', _('Tourisme et Droits du Voyageur')),
    ('transparence_corruption_et_lanceurs_d_alerte', _("Transparence, Corruption et Lanceurs D'alerte")),
    ('transport', _('Transports Voyageurs')),
    ('travail', _('Travail')),
    ('travail_domestique', _('Travail Domestique')),
    ('plateformes', _('Travailleurs des Plateformes')),
    ('ce_qui_se_passe_dans_un_tribunal', _('Ce Qui Se Passe dans Un Tribunal')),
    ('urbanisme', _('Urbanisme')),
    ('vefa_et_promoteurs_immobiliers', _('VEFA et promoteurs immobiliers')),
    ('victimes_et_indemnisation', _('Victimes et indemnisation')),
    ('violences_et_protection_des_victimes', _('Violences et Protection des Victimes')),
    ('voisinage', _('Voisinage')),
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
