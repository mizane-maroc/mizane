# Journal des decisions techniques (Lot 1)

Chaque decision technique, chaque divergence avec la maquette ou le
cahier des charges, chaque chiffre reel constate est ecrit ici, date,
avec son motif. Le journal est relu a chaque recette.

## 2026-11-18 : stack

Decision : Python 3.12, Django 5.1.15 LTS, PostgreSQL en production,
SQLite en developpement local.
Motif : stack recommandee par l'architecture (section 2.1), confirmee
par le feu vert de Moulay ("daba bda chantier"). L'alternative Node.js
est documentee dans l'architecture mais n'a pas ete retenue.
Django 5.1 est la version LTS en cours, compatible Python 3.12.

## 2026-11-18 : base de donnees de developpement

Decision : SQLite en developpement local, PostgreSQL en production
via DATABASE_URL.
Motif : aucun serveur PostgreSQL disponible dans l'environnement de
construction. Le code de recherche gere les deux moteurs : recherche
plein texte PostgreSQL en production, correspondance par jetons sur
SQLite en developpement et en test. La production exige PostgreSQL.

## 2026-11-18 : modele utilisateur

Decision : modele Utilisateur personnalise, identifiant = courriel
(USERNAME_FIELD = email, champ username retire), telephone unique
optionnel, connexion par courriel ou telephone (backend
EmailOrPhoneBackend).
Motif : cahier des charges, Lot 1 : inscription et connexion par
courriel et par telephone.

## 2026-11-18 : MRE

Decision : le MRE est un profil de citoyen (Citoyen.est_mre), pas un
role technique separe.
Motif : architecture, section 5.1.

## 2026-11-18 : nombre d'entites

Ecart constate : la mission parle de 24 entites, mais le tableau de
l'architecture (section 3.2) liste 26 lignes. Les 26 entites sont
toutes modelisees : Utilisateur, Citoyen, Avocat, Domaine, Question
verifiee, Article BO, Dossier F8, Piece, Alerte delai, Abonnement,
Paiement, Idee, Vote, Note Bourse, Acte, Calcul, Coffre, Passeport,
Journal horodate, Convention pilote, Specialite, Jour ferie, Veille
BO, Notification, Session, Modele d'acte. A confirmer avec Moulay si
les 2 lignes supplementaires (Session, Modele d'acte) sont bien
attendues, ou si 2 entites doivent fusionner.

## 2026-11-18 : marquage loi 09-08

Decision : chaque modele declare l'attribut de classe
DONNEES_PERSONNELLES listant ses champs de donnees personnelles,
ou une liste vide pour les donnees publiques.
Motif : architecture, section 3.1 : les donnees personnelles sont
marquees comme telles. Le marquage sert l'audit loi 09-08 du Lot 7.

## 2026-11-18 : tarifs en configuration

Decision : les tarifs verifies (149 DH, 1 499 DH, 499, 999 et 1 999 DH
HT, etc.) sont stockes dans settings.MIZANE_TARIFS, pas en dur dans
le code.
Motif : architecture, section 3.3. Un lot ulterieur les deplacera
vers une configuration en base modifiable depuis le back-office.

## 2026-11-18 : seuil du moteur

Decision : MOTEUR_SEUIL_SCORE = 0.5 par defaut, en configuration.
Motif : architecture, section 6.2, etape 4 : le seuil est un
parametre a confirmer par un test sur des questions reelles avant le
lancement. Valeur par defaut seulement, a valider.

## 2026-11-18 : code langue darija

Decision : code de langue "dar" pour la darija dans LANGUAGES et dans
langue_preferee.
Motif : Django ne fournit pas de locale darija standard. Les
traductions darija sont a fournir par le circuit de traduction
valide ; en leur absence, l'interface retombe sur le francais.

## 2026-11-18 : double authentification

Decision : pas de double authentification (2FA) dans le Lot 1.
Motif : l'architecture la recommande (obligatoire admin, obligatoire
paliers 2 et 3) mais le choix de la methode et l'obligation exacte
sont des points a trancher par Moulay (cahier des charges, section 8,
points 5 et 6). A traiter dans un lot ulterieur.

## 2026-11-18 : API sans framework REST externe

Decision : API en vues Django classiques (JsonResponse), sans
Django REST Framework dans le Lot 1.
Motif : dependances minimales pour le socle. DRF pourra etre ajoute
si le volume d'endpoints le justifie aux lots suivants.

## 2026-11-18 : fenetre d'alerte 48h-72h

Constat : le cahier des charges dit rouge moins de 48h, orange 3 a 7
jours, normal au-dela. La fenetre 48h-72h (2 a 3 jours) n'est couverte
par aucune regle.
Decision appliquee dans le Lot 1 : orange de 48h a 7 jours (rouge
moins de 48h, orange 48h a 7 jours, normal au-dela). A confirmer par
Moulay : l'orange commence-t-il a 48h ou a 72h.

## 2026-11-18 : migration comptes 0002 (manager personnalise)

Constat : l'ajout du manager personnalise UtilisateurManager change
la serialisation du modele Utilisateur. Django veut generer
comptes/migrations/0002_alter_utilisateur_managers.py. L'agent MODELS
l'a supprimee en pensant a une derive, et a epingle ses migrations
sur comptes 0001_initial.
Decision : la 0002 doit etre generee et conservee a l'integration,
car elle enregistre le changement de manager. Les migrations des
autres applications dependent de comptes 0001, elles restent valides.

## 2026-11-18 : statuts du Passeport

Decision : statuts brouillon, pret, transmis (valeurs de structure).
A valider par Moulay avec le workflow exact du Passeport.

## 2026-11-18 : erreur transitoire NodeNotFoundError

Constat : une erreur de graphe de migrations est apparue brievement
pendant la verification du moteur, puis a disparu au lancement
suivant. Cause : l'agent MODELS venait de generer la migration
comptes 0002 (dependance resolue vers cette feuille), puis l'a
supprimee. Lecon : ne pas verifier pendant qu'un agent ecrit des
migrations ; toujours relancer la verification apres.


Constat : le contenu verifie du corpus contient des tirets cadratins
dans certains textes. L'import copie le texte tel quel, sans
modification (regle d'import sans perte). Le nombre exact est compte
dans le rapport d'import. La regle 0 tiret s'applique a l'interface,
aux documents generes et au code ecrit par l'equipe, pas a la
reescriture d'un texte verifie. Decision a trancher par Moulay :
faut-il normaliser les tirets du corpus a la relecture, ou les
conserver tels que verifies.
Precision (integration 2026-11-18) : comptage exact sur le contenu
importe : 0 tiret cadratin, 221 tirets demi-cadratins. Le code du
projet lui-meme contient 0 tiret litteral (verifie par script
Python, pas par grep shell : le shell d'execution n'interprete pas
$'\u2014', la commande de verification du README utilise donc les
echappements unicode, valables en bash).

## 2026-11-18 : import du corpus, totaux reels

Constat : l'import reel des 100 fichiers phase0 donne 100 domaines
et 10 214 questions, 3 757 articles BO distincts (303 lois
distinctes, 230 articles avec numero BO), 6 435 liens
question-article. Toutes les questions sont au statut publie.
Ecart avec la maquette (10 151 questions attendues) : +63,
entierement explique. 12 domaines a +8 (questions doctrine a 8
points comptees par l'import, pas par la maquette : Aviation,
Crypto-actifs, Culture, Deces, Enseignement superieur, Finance
participative, Jeux d'argent, Marches publics, Protection des
donnees, Securite sanitaire, Surendettement, Travailleurs des
plateformes). 3 domaines a -8 (blocs doctrine en prose non
importes : MRE, Professions de la justice, Tribunal). Police -10
(10 blocs prose), Penal +1 (47 questions au lieu de 46). Detail par
domaine dans RAPPORT-IMPORT-CORPUS.md. Decision a trancher par
Moulay : mettre a jour les effectifs de la maquette, ou accepter
l'ecart. La maquette n'a pas ete touchee au Lot 1.

## 2026-11-18 : questions sans article BO lie

Constat : 8 008 questions sur 10 214 n'ont aucun article BO lie.
Cause principale : 1 589 citations de codes nommes sans numero de
loi dans le point 2 (Code du travail, Code de la famille, Code de
commerce, Moudawana, DOC, Code penal), plus 1 311 articles cites
sans loi identifiable. L'import n'a jamais devine : aucune liaison
inventee. Decision a trancher par Moulay : valider une table de
correspondance codes vers numeros de loi verifiee au BO (par
exemple Code du travail = 65-99, Code de commerce = 15-95,
Moudawana = 70-03), ou accepter le taux de liaison actuel (2 206
questions liees sur 10 214).

## 2026-11-18 : doctrine en prose non importee

Constat : 186 blocs doctrine (D1-D8) sont rediges en prose, sans
les 8 points, et ne sont pas importes. La doctrine n'est donc pas
consultable dans la plateforme au Lot 1. Decision a trancher par
Moulay : les laisser hors corpus, ou les importer autrement (autre
modele, ou questions avec points vides).

## 2026-11-18 : points 8 vides et dates manquantes

Constat : 6 questions ont un point 8 present mais vide (Assurances
Q46-Q50, Retraite Q82). 5 questions ont un point 7 vide (les memes
Assurances Q46-Q50). 590 questions n'ont pas de date de derniere
verification (5 fichiers sans date de constitution lisible :
auto-entrepreneur, collectivites, electoral, mediation-arbitrage,
victimes). Decision a trancher par Moulay : completer les sources
manquantes dans les corpus, ou accepter ; attribuer une date aux 5
fichiers, ou laisser vide.

## 2026-11-18 : integration, base dev reconstruite

Decision : base de developpement reconstruite de zero a
l'integration (db.sqlite3 supprime, makemigrations puis migrate).
La migration comptes 0002 est generee et appliquee ; 26 migrations
appliquees, 0 erreur. L'import a ete rejoue sur la base propre :
10 214 questions creees, 3 757 articles crees, chiffres identiques
au premier passage. HistoriqueRecherche est enregistre dans
l'administration Django (moteur/admin.py). Le compte admin de test
cree pendant la verification a disparu avec l'ancien fichier de
base ; le compte de test du test de fumee a ete supprime.

## 2026-11-18 : Lot 2, module calculateurs (delais et indemnite)

Decision : application `calculateurs` livree seule, sans toucher aux
autres applications ni a config/settings_*.py ni a config/urls.py.
Logique pure dans `calculateurs/services.py`, ecrans HTML et API JSON
dans `calculateurs/views.py`, formulaires dans `calculateurs/forms.py`,
gabarits dans `calculateurs/templates/calculateurs/`, 53 tests dans
`calculateurs/tests/` (delais, indemnite, vues et enregistrement).

Decision : avertissement permanent repris de settings
MIZANE_AVERTISSEMENT (defini au Lot 1), affiche sur chaque ecran et
dans chaque reponse JSON, pas de deuxieme texte en dur.

Decision : decalage des delais. Constat : le critere 4.4-2 exige le
17 janvier 2027 comme date limite du recours AG, or ce jour tombe un
dimanche ; la regle d'architecture (reporter samedi, dimanche et jour
ferie) deplacerait ce cas de reference au lundi 18 janvier. Regle
appliquee : samedi reporte au lundi suivant, jour ferie fixe reporte
au lendemain, boucle qui gere les feries consecutifs (20 et 21 aout)
et un lundi ferie apres un samedi ; le dimanche n'est jamais decale
et le report n'aboutit jamais un dimanche. Exemple : 1er janvier 2027
(vendredi, ferie) reporte au lundi 4 janvier 2027 (2 janvier samedi).
Point ouvert pour l'avocat : confirmer si le dimanche doit aussi
decaler, et la base juridique du report (cahier des charges,
question 10).

Decision : 29 fevrier. Regle produit : 29 fevrier 2028 plus 1 an
donne 28 fevrier 2029 (dernier jour de fevrier). A confirmer par
l'avocat (cahier des charges, question 10).

Decision : diviseur 190,67. Formule exacte appliquee : salaire
horaire egal au salaire mensuel x 12 / 2288, la division par 190,67
affichee etant l'arrondi de 2288 / 12. Verifie : 6 000 DH et 8 ans
donnent 28 699,30 DH (912 heures x 31,4685... DH). Le diviseur reste
une decision ouverte, a confirmer par l'avocat avant le lancement
(critere 4.5-12) ; si le diviseur change, les montants attendus sont
recalcules et les criteres mis a jour. Documente dans le code et dans
les avertissements affiches.

Decision : majoration art. 58. Le total double est celui de
l'indemnite de licenciement seulement (ni les dommages-interets, ni
le preavis). Exemple : 6 000 DH, 8 ans, delegue : 57 398,60 DH.

Decision : cumul art. 59. Non tranche : l'indemnite, les
dommages-interets et le preavis sont affiches separement, sans total
global, avec un avertissement explicite. A trancher par l'avocat
(cahier des charges, question 12 et architecture section 5.2).

Decision : indemnite de perte d'emploi hors perimetre, non calculee,
mention affichee dans les avertissements (cahier des charges,
question 11).

Decision : enregistrement. Un calcul n'est enregistre dans
dossiers.Calcul que si l'utilisateur est connecte ET le demande
(case ou champ 'enregistrer'). Sans compte, rien n'est envoye ni
stocke. dossiers/models.py n'a pas ete modifie.

Decision : verification 0 tiret. Constat : dans ce shell, le grep du
README avec l'echappement unicode du tiret cadratin n'etend pas
l'echappement et cherche la sequence litterale, ce qui donne un faux
positif sur un test qui ecrivait l'echappement en source. Le test
0 tiret du module construit donc les caracteres a l'execution avec
chr(0x2014) et chr(0x2013), sans sequence d'echappement ni caractere
litteral dans le source. La verification de reference reste le script
Python du Lot 1, pas le grep shell.

## 2026-11-18 : moteur, observations du test de fumee

Constat (test en direct avec le corpus importe) : la recherche
exacte avec accents rend la reponse complete en 8 points avec
sources. Deux limites observees, a regler au Lot 2 : (1) sans
accents, la meme question ne donne qu'une liste de questions
proches au lieu de la reponse directe (score 0.8) ; (2) une question
sans sens avec des mots courants (je, ne, pas) rend aussi une liste
de proches au lieu de "je ne sais pas" (les mots vides ne sont pas
filtres). Le seuil 0.5, la tolerance aux accents et aux fautes, et
le filtrage des mots vides restent a valider sur des questions
reelles avant le lancement.

## 2026-11-18 : Lot 2, module F2 voix

Decision : la reponse vocale passe par le moteur deterministe
existant, a partir du texte corrige par l'utilisateur uniquement.
Le champ transcription_brute est accepte puis ignore, et la
reponse porte source_reponse = "texte_corrige". Un appel sans
texte corrige est refuse (400), meme avec une transcription.
Motif : critere 4.2-2 du cahier des charges. Test dedie dans
voix/tests/test_voix.py (transcription volontairement fausse,
corrigee, reponse correcte).

Decision : interface fournisseur TTS interchangeable
(voix/tts.py, classe abstraite FournisseurTTS, registre
FOURNISSEURS_TTS, reglages MIZANE_TTS_* lus avec defauts, sans
modification de config/settings_*.py). Fournisseur par defaut :
non branche, toute demande refusee avec un message clair.
Aucune cle, aucun appel reseau dans ce lot. La voix de lecture
darija est Helio, variante A, ecriture arabe, choisie par Moulay
le 18 novembre 2026 apres un test d'ecoute (rapport
test-tts-darija-rapport.md, variantes B et C ecartees).

Constat : 0 point sur 10 214 traduit en darija ou en arabe dans
le corpus (verifie en base : toutes les cles dar et ar sont
nulles). L'endpoint de lecture renvoie donc texte_arabe null et
pret faux pour chaque point, avec un message clair. La lecture
deviendra disponible quand les traductions darija en ecriture
arabe seront fournies dans le corpus ET quand un fournisseur
reel sera branche. Decision a trancher par Moulay : qui fournit
les traductions darija en ecriture arabe des reponses, et quel
fournisseur TTS est retenu.

Decision : aucun enregistrement vocal n'est envoye au serveur ni
conserve. La reconnaissance est celle du navigateur (ar-MA pour
la darija, fr-FR pour le francais). Les limites honnetes sont
affichees sur la page /voix/ avant toute dictee.

## 2026-11-18 : F4, fenetre orange 3 a 7 jours et creneau 48h-3 jours

Constat : le cahier des charges (section 4.3) dit rouge moins de
48h, orange 3 a 7 jours. Le creneau entre 48h et 3 jours n'est
couvert par aucune regle. Le lot 1 avait applique orange de 48h a
7 jours dans dossiers.AlerteDelai.calculer_niveau (champ niveau
stocke en base).
Decision appliquee dans le lot 2 (module alertes, affichage F4) :
rouge moins de 48h, orange de 3 a 7 jours, normal au-dela, delai
depasse si la date est passee, et code "a_confirmer" pour le
creneau 48h-3 jours, affiche tel quel avec le libelle "Couleur a
confirmer : delai entre 48h et 3 jours, en attente de decision".
Aucune couleur n'est decidee a la place de Moulay.
Divergence a resoudre apres sa decision : le champ niveau stocke
par le lot 1 (orange 48h-7 jours) ne correspond pas a la couleur
affichee par F4. Quand Moulay tranchera, aligner les deux (cela
demandera une modification de dossiers/models.py, hors perimetre
de ce module).

## 2026-11-18 : F4, jours feries fixes et report

Decision : les 9 jours feries fixes de la spec (1er janvier,
11 janvier, 1er mai, 30 juillet, 14 aout, 20 aout, 21 aout,
6 novembre, 18 novembre) sont charges en base dans
corpus.JourFerie par la commande alertes
charger_jours_feries (une fois par annee, idempotente). Le calcul
lit la base, jamais une liste en dur. Une date limite qui tombe
un samedi, un dimanche ou un jour ferie fixe est reportee au
premier jour ouvrable suivant, avec la mention du report affichee
sur la liste et conservee dans alertes.DetailDelai. Les fetes
religieuses ne sont jamais codees en dur : 0 date et 0 mention
dans le code (verifie par script Python), l'interface affiche la
note exacte du cahier. Une date limite saisie par l'utilisateur
vaut pour la fin de la journee (23h59, fuseau Africa/Casablanca).

## 2026-11-18 : F4, enregistrement des delais

Constat : le modele du lot 1 (dossiers.AlerteDelai) ne lie une
alerte qu'a un avocat ; il n'a ni type de delai, ni date de
depart, ni duree. Le module alertes reutilise ce modele tel quel
et conserve le detail de la saisie dans alertes.DetailDelai
(relation OneToOne) : type de delai en texte libre, date de
depart, duree, date limite saisie avant report, mention du
report. Aucune liste fermee de delais types : l'utilisateur
saisit ses propres delais.
Limite : un citoyen ne peut pas enregistrer ses delais en base
avec le modele actuel. L'endpoint public /alertes/calculer/
(GET ou POST JSON) permet a tout utilisateur de calculer une
echeance, sa couleur et son report sans enregistrement. Pour
persister les delais citoyens, il faudra etendre le modele
(decision a trancher par Moulay, lot ulterieur).

## 2026-11-18 : F4, rappels et envois

Constat : aucun envoi (courriel, SMS) ni aucune tache planifiee
dans ce lot. Le module F4 affiche les alertes et leurs couleurs,
il n'envoie rien. Les heures d'envoi des rappels et leur canal
sont une decision ouverte pour Moulay, a trancher avec le plan
d'automatisation (les rappels F8 a 24h et 48h et les alertes de
fin de pilote aux jours 23, 27 et 29 sont des mecanismes
distincts, deja definis par ailleurs).

## 2026-11-18 : Lot 2, F3 parcours, F10 verificateur, comptes citoyens

Decision : parcours F3 en 5 temps, dans l'ordre : faits (point 1),
delais (point 6, ou et quand), etapes a suivre (point 4, cochables),
documents a preparer (point 5, cochables), reponse complete en
8 points rendue par le moteur deterministe existant.
Motif : le format 8 points n'a pas de point dedie aux delais ; les
delais vivent dans le point 6. Les etapes et les pieces viennent
des points 4 et 5 du corpus, jamais codees en dur. Le decoupage
est deterministe (liste numerotee, puis phrases, puis " ; ", puis
texte entier en un seul element) et ne reformule rien.

Decision : lecture du parcours et du verificateur sans compte ;
cochage, historique et favoris exigent un compte (architecture,
section 5.1 : citoyen connecte, ses parcours seulement). Sans
compte, les cases sont affichees desactivees avec une invitation
a se connecter.
Motif : garder la consultation publique du Lot 1, tout en gardant
la progression personnelle a son proprietaire.

Decision : les cases cochees sont des numeros d'ordre dans les
listes decoupees, pas du texte recopie. Limite connue : si le
texte du corpus change a la reimportation, un numero peut
designer un autre element. A revoir si le corpus est reimporte
avec des textes modifies.

Decision : verificateur F10 sans conclusion. Un point sans
reponse compte comme a controler. Libelle exact affiche sur
chaque ecran F10 : "Le verificateur ne donne ni piece ni
conclusion." Le resultat est une liste de points a controler avec
leurs references BO, plus l'avertissement de faire verifier par
un avocat avant de signer.
Motif : cahier des charges, Lot 2 (F10) et architecture,
section 7.11.

Decision : abonnement citoyen affiche depuis settings.MIZANE_TARIFS
(149 DH par mois, 1 499 DH par an), avec la regle "Tout le monde
paie : pas d'acces gratuit, pas d'essai." Aucun paiement code
(Lot 5) : la page dit qu'aucun paiement n'est demande sur cet
ecran et ne contient aucun formulaire.

Decision : avertissement permanent dans le pied de page de chaque
ecran du parcours (gabarit de base), lu dans
settings.MIZANE_AVERTISSEMENT (Lot 1), jamais code en dur.
Constat : le texte stocke au Lot 1 est sans accents ("generale",
"a un barreau marocain") ; il est affiche tel quel, sans
modification, pour ne pas toucher a la configuration du Lot 1.

Resultats : 40 tests ajoutes (services 13, parcours 11,
verificateur 7, comptes 9), suite complete 341 tests, 0 echec ;
manage.py check : 0 probleme ; 0 tiret cadratin et 0 demi-cadratin
dans l'application parcours. Verifie en direct sur le corpus reel
(surendettement Q65 : 5 etapes et 4 pieces, 9 cases ; travail Q1 :
2 etapes et 2 pieces).

## 2026-11-18 : Lot 2, F1 recherche et mode hors ligne

### Seuil du moteur
Decision : MOTEUR_SEUIL_SCORE = 0.5 garde, valeur par defaut
seulement, a confirmer par Moulay apres un test sur des questions
reelles avant le lancement. Aucun changement de seuil dans ce lot.
La regle de score est inchangee (exact = 1.0, tous jetons = 0.8,
sinon proportion) ; seul le filtrage des mots vides a ete ajoute
(voir ci-dessous).

### Mots vides (normalisation, moteur/services.py seulement)
Constat (observations Lot 1, verifiees sur le corpus reel) : une
question exacte sans accents donnait deja 1.0, mais une question
proche ("quelle difference entre CDI et CDD") donnait une liste de
10 proches, et une question sans sens ("je ne sais pas ce que je
veux dire", "je ne comprends pas du tout") donnait aussi une liste
de proches, parce que les mots courants (je, ne, pas, que, ce...)
sont presents dans des dizaines d'intitules.
Decision : filtrage des mots vides dans rechercher() et dans le
score, sur la question ET sur l'intitule, des deux cotes, via
MoteurReponses.jetons_utiles(). normaliser() est inchangee (elle
ne retire aucun mot) : le filtrage se fait a l'etape 3, pour que
la correspondance exacte survive au filtrage. Les listes
MOTS_VIDES_FR, MOTS_VIDES_AR et MOTS_VIDES_DAR ne contiennent que
des mots grammaticaux (pronoms, articles, prepositions,
conjonctions, auxiliaires, interrogatifs, verbes generiques des
questions : vouloir, pouvoir, devoir, savoir, comprendre, dire,
aller, venir, falloir) ; aucun mot de contenu juridique n'est
retire. La liste darija est une premiere version courte, a
valider. Une question sans aucun jeton utile donne je ne sais pas.
Resultats verifies sur le corpus reel : "quelle difference entre
CDI et CDD" donne 2 proches (les deux questions partageant les
jetons, comportement voulu : le moteur ne tranche pas seul) ;
"je ne sais pas", "je ne comprends pas du tout", "je ne veux pas"
donnent je ne sais pas ; la question exacte du tribunal Q71
("Je ne comprends pas ce qui se passe...") donne toujours 1.0.
Les 31 tests moteur existants restent verts, sans modification.

### Synonymes darija
Decision : SYNONYMES_DARIJA reste vide. Aucune entree inventee.
La recherche darija repose donc sur les mots cles francais ou
arabes presents dans les intitules et sur les traductions quand
elles existent ; les variantes darija ne sont pas encore
rapprochees des mots cles. A remplir manuellement, entree par
entree, avec validation.

### Domaines proches
Decision : quand le moteur repond je ne sais pas, la page et
l'API proposent les domaines dont le nom partage des mots utiles
avec la question (nom francais, noms traduits quand ils existent,
slug). Score = mots partages / mots utiles de la question, trie
par score decroissant puis slug, limite 5. Sans mot partage,
aucun domaine n'est propose. La proposition ne porte que sur les
noms de domaines, pas sur le contenu des questions du domaine :
une question en langage naturel qui n'emploie aucun mot du nom
d'un domaine ne recoit aucune proposition.

### Mes reponses consultees et mode hors ligne
Decision : la page "Mes reponses consultees" lit
HistoriqueRecherche (statut reponse seulement). Utilisateur
connecte : son historique en base. Visiteur sans compte : les
lignes memorisees dans sa session (50 maximum, la plus recente
d'abord) ; sans compte, la liste ne vit que dans ce navigateur.
Service worker minimal (/recherche/sw.js, portee /recherche/) :
il met en cache la page Mes reponses consultees et chaque page de
reponse deja ouverte ; rien d'autre. La page Mes reponses est
servie en reseau d'abord (version fraiche), avec repli sur le
cache hors ligne ; les pages de reponses sont servies depuis le
cache d'abord, puis mises a jour quand le reseau repond. Texte
exact affiche sur la page : "Ce qui n'est pas téléchargé n'est
pas disponible hors ligne."

### Avertissement permanent
Decision : l'avertissement vient de settings.MIZANE_AVERTISSEMENT
(dans la langue demandee), via le moteur, et s'affiche sur chaque
reponse, sur la page de recherche comme sur la page de detail.
Aucun avertissement n'est ecrit en dur dans l'application
recherche.

### Textes d'interface en 4 langues
Decision : les libelles de l'interface de recherche vivent dans
recherche/textes.py, en francais, arabe, darija (alphabet latin)
et anglais, avec repli francais. Ce sont des libelles d'interface
rediges pour ce lot, pas du contenu juridique : tout le droit
vient du corpus. La langue choisie est persistee en session.

## 2026-11-18 : GPS tribunal, base vide et import admin (Lot 2)

Decision : la base des tribunaux demarre vide (0 tribunal), aucune
adresse inventee. Les tribunaux sont ajoutes uniquement par la
commande `importer_tribunaux --fichier <csv>`, qui refuse toute
ligne sans source de verification. Une adresse vide est admise
mais affichee comme donnee manquante ("adresse non verifiee,
donnee manquante signalee"), jamais remplie par defaut.
Motif : mission du Lot 2, regle absolue. Les adresses doivent etre
fournies et verifiees avant le lancement (point a trancher par
Moulay : qui fournit la liste et selon quelle source).

## 2026-11-18 : regles de competence du GPS (Lot 2)

Decision : les regles vivent dans `tribunal/regles.py`, avec leur
reference exacte a chaque fois. Sources : corpus Tribunal Q1 et Q2
(loi 38-15 art. 1er et 2 ; loi 58-25 art. 66, 67, 70, 71), section 2
du meme corpus (loi 42-10 art. 10 ; loi 58-25 art. 30, 31, 35, 204,
328 a 334), maquette ecran GPS (loi 67-12 art. 71). Seuils
appliques : proximite 5 000 DH, TPI premier et dernier ressort
10 000 DH, TPI commercial 80 000 DH sans tribunal de commerce
dans le ressort.
Motif : aucune regle inventee, tout vient du corpus ou de la
maquette.

## 2026-11-18 : limites du coffre-fort (Lot 2)

Decision : taille maximale 10 Mo par piece, formats acceptes PDF,
JPG, JPEG, PNG, DOC, DOCX, TXT, maximum 100 pieces par coffre.
Affichees avant le depot et controlees a chaque depot.
Motif : le cahier des charges ne fixait pas ces valeurs
(architecture, section 6 : limite non definie, a definir dans la
specification du coffre-fort). Valeurs a valider par Moulay.

## 2026-11-18 : coffre-fort, domaine par piece sans modifier dossiers (Lot 2)

Decision : le domaine choisi par l'utilisateur est stocke dans un
nouveau modele `coffre.DepotCoffre` (lien un a un vers
`dossiers.Piece`), car le modele Piece du Lot 1 ne porte pas de
domaine. `dossiers/models.py` n'a pas ete modifie.
Motif : mission du Lot 2 (reutiliser Coffre et Piece, sans modifier
dossiers/models.py). Critere 4.6-1 verifie par test (3 depots,
3 dates, 3 domaines visibles).

## 2026-11-18 : coffre-fort, stockage prive et chiffrement (Lot 2)

Decision : fichiers dans `media/pieces/coffre-prive/<id
utilisateur>/`, servis uniquement par la vue authentifiee de
telechargement apres controle du proprietaire (404 sinon).
`config/urls.py` n'expose pas `media/`. Le chiffrement au repos en
production repose sur le volume chiffre de l'hebergeur au Maroc ;
aucun chiffrement applicatif dans ce lot.
Motif : criteres 4.6-3 et 4.6-4. A confirmer avec l'hebergeur
avant le lancement, et a verifier au deploiement que le serveur
web n'expose pas le repertoire media.

## 2026-11-18 : conflit critere 4.6-2 contre architecture section 6 (Lot 2)

Constat : le critere 4.6-2 du cahier des charges exige 0 mention
de preuve legale ou d'horodatage certifie dans les libelles du
coffre-fort ; l'architecture, section 6, demande d'afficher
clairement a l'utilisateur que le coffre n'est JAMAIS une preuve
legale ni un horodatage certifie.
Decision appliquee dans ce lot : le critere 4.6-2 a la lettre
(formulation positive seulement : organisation et date de depot),
verifie par grep dans les tests. A trancher par Moulay : si la
negation explicite doit s'afficher a l'ecran, le test du critere
4.6-2 doit etre mis a jour en meme temps.

## 2026-11-18 : mode MRE, contenu lu du corpus et liens F3 (Lot 2)

Decision : aucun modele propre pour MRE. La page `/mre/` lit le
domaine "mre" en base (110 questions) et renvoie vers les ecrans
F3 par lien (`/parcours/domaine/mre/` et `/parcours/`), sans
dupliquer leur code. Libelle exact affiche : "Mizane ne depose
rien pour l'utilisateur."
Motif : mission du Lot 2. Les ecrans F3 ne sont pas encore livres
par l'application parcours : les liens ne resolvent pas tant que
ces ecrans n'existent pas.

## 2026-11-18 : tests, isolation du stockage media (Lot 2)

Constat : les tests d'upload du coffre ecrivaient dans le vrai
repertoire `media/` de developpement, car Django ne reinitialise
le stockage que sur changement de STORAGES, pas de MEDIA_ROOT
(`django/test/signals.py`).
Decision : les tests du coffre surchargent STORAGES avec un
repertoire temporaire (et le suppriment en fin de classe). 0
fichier de test ne reste dans `media/`.

## 2026-11-18 : Lot 2, decisions Lot 1 n. 7, 8, 9 et 10 tranchees par Moulay (08h53)

### Decision 7 : double authentification TOTP

Decision : 2FA par application (TOTP, RFC 6238, type Google
Authenticator), obligatoire pour admin et avocats paliers 2 et
3, optionnelle pour les citoyens. Bibliotheque standard Python
seulement (hmac, hashlib, base64, secrets) : aucune nouvelle
dependance. Secret chiffre en base avec un flux derive de
SECRET_KEY (comptes/totp.py), jamais en clair, jamais renvoye
sauf le code manuel affiche une seule fois sur la page de
configuration. A la connexion, mot de passe d'abord, puis 202
en attente du code ; si la 2FA obligatoire n'est pas
configuree, parcours d'activation forcee (page
/comptes/double-authentification/configurer/ avec URL otpauth
et code manuel, activation par verification d'un code).
Connexion bloquee tant que ce parcours n'est pas termine.

### Decision 8 : sessions et verrouillage

Decision : duree de session par role, appliquee a la connexion
(request.session.set_expiry) : citoyen 2 semaines, avocat
1 semaine, admin 8 heures. Blocage apres 5 echecs de connexion
pendant 30 minutes, compteur persistant en base
(Utilisateur.echecs_connexion et bloque_jusqu_a) ; reponse 429
avec la duree restante, message d'echec generique sinon (pas
de revelation de l'existence du compte). Lien de
reinitialisation du mot de passe valable 24h :
PASSWORD_RESET_TIMEOUT = 86400 dans config/settings_base.py.

### Decision 9 : moteur confirme, jeton API

Decision : seuil 0,5 confirme (settings.MOTEUR_SEUIL_SCORE),
accents toleres, mots vides filtres (travail F1, verifie par
tests dans moteur/tests/test_verification_decision9.py, aucune
regle changee), table de synonymes darija toujours VIDE
(SYNONYMES_DARIJA = {}), aucune entree inventee.
Nouveau : authentification des API par jeton. Modele
comptes.JetonAPI (utilisateur, empreinte SHA-256 de la cle,
prefixe, date de creation, revocable) ; la cle brute n'est
affichee qu'une seule fois, a l'emission par la commande
`manage.py jeton_api emettre --email <courriel>`. Decorateur
comptes.jeton_api.jeton_api_requis exigeant
`Authorization: Token <cle>` sur /recherche/api/,
/voix/repondre/, /voix/lecture/<id>/, /tribunal/api/competence/,
/calculateurs/api/delais/, /calculateurs/api/indemnite/ et
/alertes/calculer/ ; sans jeton valable : 401 avec message
clair. Les pages HTML gardent l'authentification par session.
L'API du moteur (/api/recherche/) n'etait pas dans la liste
tranchee : elle reste publique, sans jeton.

### Decision 10 : F4, fenetre orange tranchee

Decision : rouge moins de 48h, orange de 48h a 7 jours, normal
au-dela, pas de trou. L'etat "a confirmer" (pastille violette)
est supprime de alertes/services.py (couleur_delai) : orange
des 48h, avec tests a 48h et a 3 jours. Cette decision annule
et remplace l'entree lot 2 F4 ci-dessus ("orange de 3 a 7
jours, code a_confirmer") : la couleur affichee est desormais
alignee avec le champ niveau stocke par dossiers.AlerteDelai,
qui appliquait deja orange de 48h a 7 jours. Reste un libelle
en dur dans dossiers/models.py (NIVEAUX : "Orange (3 a 7
jours)") qui ne decrit plus la regle appliquee : a corriger
dans un lot ulterieur, hors perimetre de ce lot.

### Decision 3 : liaison articles, table codes vers lois verifiee au BO

Decidee par Moulay le 18 nov. 2026. Table de 20 codes verifies au BO (18 a loi ou
a dahir, plus DOC et CGI en cles conventionnelles), chacun avec dahir, BO, page et
libelle arabe exact (preparation-d3-table.md, 70 262 lignes). Application au
corpus le 18 nov. 2026 : 4 247 editions D3 appliquees, 1 093 questions
concernees, 75 fichiers modifies (d3-application/RAPPORT-D3-APPLICATION.md,
sauvegarde pre-D3 de 86 fichiers dans d3-application/backup-2026-11-18). Non
appliques : substitutions DOC et CGI (cles importeur requises, liens faux sans
elles), corrections « art. » seul (4 551 questions : correctif importeur, pas
corpus), listes de la section 6 de la preparation (erronees, echecs,
divergences, a risque, hors plage, CPC ancien/nouveau). Avant : 2 207 liees sur
10 214. Apres substitution S2 D3 seul : environ 3 350 liees. Le plafond
(8 804 liees, 86,2 pour cent) exige la mise a jour de l'importeur (« art. »
accepte, cles DOC et CGI, « du dahir » accepte). Sous-decisions en attente pour
Moulay : cle conventionnelle CGI, cles DOC et CGI dans l'importeur, CPC ancien
(41-90) ou nouveau (58-25) pour 42 questions, sort des articles DOC abroges
cites (93 references) et des articles hors plage (9 questions).

### Decision 4 : doctrine en prose hors corpus

Decidee par Moulay le 18 nov. 2026. Les 186 blocs de doctrine en prose restent
hors corpus, rien a faire.

### Decision 5 : demi-cadratins conserves

Decidee par Moulay le 18 nov. 2026. Les 221 demi-cadratins comptes a l'import
sont conserves tels que verifies, rien a faire.

### Decision 6 : points 8 vides completes

Decidee par Moulay le 18 nov. 2026 : completer les 6 sources manquantes
(Assurances Q46 a Q50, Retraite Q82). Applique le 18 nov. 2026 : 6 insertions
(5 points 8 apres chaque point 6 Assurances, contenu identique au point 6 ;
1 point 8 nouveau Retraite Q82, loi 58-25 arts 33, 34 et 644, BO 7485),
verifiees par repr avant insertion, +6 lignes exactement, 0 tiret. Les 590
questions sans date de derniere verification sont acceptees sans action.

### Decision 11 : statuts du Passeport

Decidee par Moulay le 18 nov. 2026 : statuts brouillon, pret, transmis.
Consignes au cahier des charges, Lot 6, ligne Passeport.

### Decision 12 : compteur F8 a la transmission

Decidee par Moulay le 18 nov. 2026 : le compteur 72h demarre a la transmission
du dossier, pas a la lecture de la notification. Applique aux docs
(automatisation L113 et points indecis n°4, cahier Lot 4, architecture L508).
L'article 143 (absence de commission) avait deja ete tranche par Moulay le
18 nov. 2026 a 00h36.

### Decision 13 : hebergement, domaine, marque, equipe

Decidee par Moulay le 18 nov. 2026 : hebergeur Genious, staging maintenant,
production au nom de la societe apres sa creation ; domaine et marque apres la
societe ; lots suivants construits avec les agents. Verifie : le doc
d'architecture ne contredit pas ce timing (le mot « staging » n'y figure pas
explicitement).

### Decision 14 : importeur v2, final (5 sous-decisions)

Decidee par Moulay le 18 nov. 2026, suivant l'avis de Jewel (« Oui,
trancher kulchi b l'avis dyalek ») : (1) cle conventionnelle CGI
INCLUSE (cle interne pour lier le Code general des impots, pas une
affirmation juridique sur un numero de loi) ; (2) cles DOC et CGI
dans l'importeur ; (3) CPC ancien ou nouveau tranche QUESTION PAR
QUESTION (42 decisions : 35 ancien code vers le dahir 1-74-447,
2 vers la loi 58-25, 5 ambigues pour l'avocat) ; (4) references DOC
dites abrogees GARDEES avec marquage « article abroge » (liste
vide en pratique : aucune des 93 n'est un article abroge, voir
rapport) ; (5) articles hors plage NON lies (18 numeros, 9
questions, fichier Semaine 2).

Applique le 18 nov. 2026 : importeur mis a jour (sigles CPC/CPP/CP
avant et apres l'article, « et suivants », « Constitution » nue,
nettoyage des ArticleBO orphelins en fin d'import), reimport reel
(8 872 liees sur 10 214, 86,9 %, plafond 8 804 depasse de 68),
441 tests, 0 echec, corpus intact (SHA-256, 0 modification),
0 question sans point 8. Les 8 decisions CPC manquantes en v2
sont maintenant appliquees (immobilier 19, sarl 41/50/51/52, vefa
38/52, administratif 15 art. 428/448). Limites connues :
administratif Q15 art. 8/23/49 lies a 58-25 (parenthese
d'abrogation precedente), citations explicites « loi n° 41-90 »
liees telles qu'ecrites (66 paires, a l'avocat), gabarits HTML
sans affichage du statut abroge (JSON expose). Rapport :
RAPPORT-IMPORTEUR-V2.md. Liste avocat :
~/workspace/mizane/liste-avocat-importeur.md. Semaine 2 :
~/workspace/mizane/hors-plage-a-corriger-semaine2.md.

### Decision 15 : integration des 100 traductions darija dans la lecture vocale F2

Decidee par Moulay le 18 nov. 2026 (style valide : ecriture arabe,
variante A, voix Helio). Appliquee le 18 nov. 2026 : modele separe
`voix.TraductionDarija` (OneToOne vers `corpus.QuestionVerifiee`),
car l'importeur du corpus (`importer_corpus.py`, ligne 1142) fait
`update_or_create(defaults={"points": points, ...})` et ECRASE
`points` a chaque reimport : stocker les traductions dans
`points["1"]["dar"]` les aurait effacees. Commande idempotente
`charger_traductions_darija` : 100 chargees, 99 disponibles,
1 indisponible (n=75 MRE Q89, sans reponse de fond, texte conserve
mais jamais servi). Decoupage en passages (max 800 car., aux
frontieres de phrases) des 4 longues : n=4 (2 passages), n=10 (2),
n=54 (5), n=55 (6) ; les 96 autres en un seul passage. Regle de
`disponible` redefinie dans `preparer_lecture` : fournisseur
disponible ET point 1 pret (la lecture F2 lit le point 1) ;
`texte_pret` garde sa semantique (les 8 points). Cas n=19
("54 jours" a verifier) et n=34 (idda, aucune duree inventee)
conserves tels quels. Fournisseur toujours `non_branche` par
defaut, aucune cle, aucun appel reseau : le contenu et le circuit
sont livres, pas une fausse connexion. Tests : 456 au total,
0 echec (441 avant, 15 nouveaux) ; `manage.py check` 0 probleme.
Rapport : RAPPORT-INTEGRATION-VOIX-DARIJA.md. Reste : reponse de
fond n=75, traduction des points 2 a 8, branchement d'un
fournisseur reel avec test d'ecoute, decoupage eventuel des 22
autres textes de plus de 800 caracteres.

### Decision 16 : decoupage generalise et lecture continue

Decidee par Moulay le 18 nov. 2026 (choix "Decouper avec
lecture continue", apres l'etude Mayer, principe de
segmentation : segments au rythme de l'apprenant, controle du
rythme par l'utilisateur). Appliquee le 18 nov. 2026 :
decoupage generalise a tout texte de plus de 800 caracteres
(un seul changement de regle dans la commande
`charger_traductions_darija` : longueur au lieu de la liste des
4 nommees) : 26 textes decoupes (les 4 deja decoupes + les 22
nouveaux), 135 passages au total (111 avant + 24) ; les 74
textes de 800 caracteres ou moins restent en un seul passage.
Aucun passage ne depasse 800 caracteres dans ce lot ; chaque
concatenation, jointe par un seul espace, reproduit le texte
d'origine. Lecture continue : contrat `lecture_continue` dans
`preparer_lecture` (mode `continue_automatique` avec les
chapitres dans l'ordre quand le point 1 est pret, mode
`indisponible` sinon ; le mode ne depend que du contenu, pas
du fournisseur) et lecteur dans le gabarit `voix/saisie.html`
(enchainement automatique a la fin du passage, pause, retour
a un chapitre precis, reecoute d'un seul passage). La lecture
dans le gabarit est un apercu avec la voix du navigateur (API
SpeechSynthesis de l'appareil), clairement etiquete comme
apercu : ce n'est pas la voix Helio choisie, qui sera utilisee
quand le fournisseur reel sera branche. Aucun fournisseur reel
branche, aucune cle, aucun appel reseau. n=75 toujours
indisponible. Tests : 462 au total, 0 echec (456 avant, 6
nouveaux) ; `manage.py check` 0 probleme ; syntaxe JS du
gabarit verifiee par `node --check`. Rapport :
RAPPORT-DECOUPAGE-LECTURE-CONTINUE.md. Reste : reponse de fond
n=75, traduction des points 2 a 8, branchement d'un fournisseur
reel avec test d'ecoute.

### Decision 17 : voix Jamal par defaut (Azure), Mouna en option

Decidee par Moulay le 18 nov. 2026 ("Ka nekhtar Jamal").
Appliquee le 18 nov. 2026 : fournisseur Azure AI Speech
enregistre sous le nom `azure` dans le module `voix/`, mais
NON branche (aucun compte Azure cree, aucune cle, aucun appel
reseau). Voix par defaut : Jamal (`ar-MA-JamalNeural`,
masculin, locale `ar-MA`) ; voix en option : Mouna
(`ar-MA-MounaNeural`, feminin, meme locale). Les deux noms ont
le chiffre 1 en numerologie pythagoricienne (leadership,
premier, pionnier) : Mouna 19 -> 1, Jamal 10 -> 1. Choix expose
dans le contrat de lecture : endpoint
`GET /voix/lecture/<question_id>/?voix=mouna` (sans parametre :
Jamal), champ `voix` (identifiant, nom, defaut, locale, liste
des voix disponibles) ; une voix inconnue est refusee (400)
avec un message clair qui liste les deux voix disponibles.
Page de saisie : choix par boutons radio (Jamal coche par
defaut). L'ancienne voix Helio (variante A, outil
d'echantillon) est remplacee pour la plateforme ; les anciens
rapports et les decisions 15 et 16 qui parlent de Helio sont
l'historique, non reecrits. Tests : 479 au total, 0 echec
(462 avant, 17 nouveaux) ; `manage.py check` 0 probleme ;
syntaxe JS du gabarit verifiee par `node --check`. Rapport :
RAPPORT-VOIX-JAMAL-DEFAUT.md. Reste : creer le compte Azure et
brancher le fournisseur (cle par variable d'environnement),
avec test d'ecoute de Jamal et de Mouna par Moulay avant mise
en service ; reponse de fond n=75, traduction des points 2 a 8.

### Decision 18 : branchement Azure AI Speech (Jamal par defaut, Mouna en option)

Decidee par Moulay le 18 nov. 2026 (choix Azure, voix Jamal
par defaut, decision 17). Appliquee le 18 nov. 2026 :
connecteur `custom.azure-ai-speech` documente
(`CONNECTOR.md`, `connector.yaml`, programme auxiliaire
`bin/synthetiser.py` avec SSML, appel REST Azure et liste des
voix) ; `FournisseurTTSAzure` branche dans `voix/tts.py`
(`disponible()` vrai quand un identifiant est joignable,
`synthetiser()` par le programme auxiliaire, erreurs claires,
aucune cle dans le code). Correction du point de terminaison :
la mission donnait l'hote generique
`francecentral.api.cognitive.microsoft.com/cognitiveservices/v1`
(HTTP 404 constate), la documentation officielle Microsoft et
les appels reels prouvent que la synthese exige l'hote TTS
regional `francecentral.tts.speech.microsoft.com/cognitiveservices/v1`
(France Central). Bloqueur : la cle enregistree est rejetee
par Azure (HTTP 401 constate sur le point de terminaison de
jeton et sur la synthese) ; une reconnexion est en attente,
Moulay doit saisir de nouveau la cle sur la page securisee
(hotes `francecentral.tts.speech.microsoft.com` et
`francecentral.api.cognitive.microsoft.com`, placement
`custom_header:Ocp-Apim-Subscription-Key`). Les 2 fichiers
audio demandes (Jamal et Mouna, texte n=1, 327 caracteres)
ne sont donc pas encore produits : commandes exactes dans le
rapport, a lancer apres la reconnexion, puis test d'ecoute
par Moulay avant mise en service. Tests : 499 au total,
0 echec (479 avant, 20 nouveaux) ; `manage.py check`
0 probleme ; syntaxe JS du gabarit verifiee par `node
--check`. Rapport : RAPPORT-AZURE-BRANCHEMENT-JAMAL.md.
Reste : reconnexion par Moulay, synthese n=1 Jamal et Mouna,
test d'ecoute ; reponse de fond n=75, traduction des points
2 a 8.
