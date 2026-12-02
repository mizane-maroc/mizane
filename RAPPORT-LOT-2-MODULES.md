# Rapport de fin de lot : Lot 2, modules GPS tribunal, coffre-fort et mode MRE

Date : 18 novembre 2026
Perimetre : applications `tribunal`, `coffre`, `mre` seulement. Les
autres applications du Lot 2 (recherche, voix, parcours, alertes,
calculateurs) sont hors de ce rapport. Aucun fichier interdit n'a
ete touche : ni `config/settings_*.py`, ni `config/urls.py`, ni le
corpus, ni la maquette, ni `dossiers/models.py`, ni le dossier
`moteur/`.

## 1. Ce qui a ete construit

### 1.1 GPS tribunal (application `tribunal`)

Modele `Tribunal` : type (TPI, commerce, administratif, proximite,
cour d'appel, cour d'appel commerciale, cour d'appel
administrative, cassation), ville, adresse, telephone, source de
verification, indicateur verifie. Migration `0001_initial`.

Regles de competence (`tribunal/regles.py`, deterministe, aucune
adresse en dur) :

- litige entre particuliers, famille, travail : tribunal de
  premiere instance, droit commun (loi 38-15, art. 1er) ;
- litige commercial : tribunal de commerce (loi 38-15, art. 1er ;
  loi 58-25, art. 70), avec le repli TPI jusqu'a 80 000 DH s'il n'y
  a pas de tribunal de commerce dans le ressort (loi 58-25,
  art. 31 et 35) ;
- litige contre l'administration : tribunal administratif, celui du
  domicile du demandeur (loi 38-15, art. 1er ; loi 58-25, art. 71) ;
- bail : tribunal de premiere instance du lieu du local (loi 67-12,
  art. 71) ;
- petit montant entre particuliers, 5 000 DH ou moins : section de
  justice de proximite (loi 42-10, art. 10 ; loi 58-25, art. 328 a
  334), hors famille, immobilier, social et expulsions ;
- TPI en premier et dernier ressort jusqu'a 10 000 DH (loi 58-25,
  art. 30) ;
- rappels sur chaque resultat : tribunal du domicile du defendeur
  en regle generale (loi 58-25, art. 66), exceptions selon la
  matiere (art. 67), appel 30 jours (art. 204).

Sources : corpus Tribunal Q1 et Q2, section 2 du meme corpus, et
maquette (ecran GPS tribunal). Aucune regle inventee.

Regle absolue respectee : la base demarre VIDE, 0 tribunal. Une
adresse absente s'affiche comme un champ vide avec la mention
"adresse non verifiee, donnee manquante signalee", jamais remplie
par defaut. Verifie en direct : `/tribunal/tribunaux/` affiche
"0 tribunal(aux) enregistre(s), dont 0 verifie(s)".

Commande d'import admin : `manage.py importer_tribunaux --fichier
<fichier.csv>`. En-tete : `type_tribunal,ville,adresse,telephone,
source_verification`. Une ligne sans source de verification est
refusee (aucune donnee non verifiee n'entre dans la base). Une
adresse vide est admise mais reste affichee comme donnee manquante.
Import idempotent (mise a jour sur type et ville). Testee en
direct : 2 lignes creees (1 verifiee avec adresse, 1 sans adresse
signalee manquante), 1 ligne refusee (sans source), puis base
remise a 0.

URLs (prefixe `tribunal/`) :

- `/tribunal/` : formulaire GPS (nature, montant, ville) ;
- `/tribunal/resultat/?nature=...&montant=...&ville=...` : tribunal
  competent, regle, reference exacte, adresse ou mention de
  donnee manquante ;
- `/tribunal/tribunaux/` : liste des tribunaux enregistres et leur
  etat de verification ;
- `/tribunal/api/competence/?nature=...` : meme regle en JSON.

### 1.2 Coffre-fort (application `coffre`)

Modeles `dossiers.Coffre` et `dossiers.Piece` reutilises tels quels
(Lot 1), sans modification de `dossiers/models.py`. Nouveau modele
`DepotCoffre` (application `coffre`, migration `0001_initial`) :
lien un a un entre une piece du coffre et le domaine choisi par
l'utilisateur au depot, car le modele Piece du Lot 1 ne porte pas
de domaine. Chaque piece affiche sa date de depot (Piece.date_depot)
et son domaine (DepotCoffre.domaine). Critere 4.6-1 verifie par
test : 3 depots, 3 dates et 3 domaines visibles.

Limites definies et affichees AVANT le depot (formulaire et page) :
taille maximale 10 Mo, formats acceptes PDF, JPG, JPEG, PNG, DOC,
DOCX, TXT, maximum 100 pieces par coffre. Controlees a chaque
depot (format refuse, fichier trop lourd refuse avec message
clair). Ces valeurs sont des decisions de produit a valider par
Moulay : le cahier des charges ne les fixait pas (architecture,
section 6 : limite non definie, a definir dans la specification
du coffre-fort).

Libelles honnetes (critere 4.6-2) : le coffre est presente comme
organisation et date de depot seulement. Verifie par grep sur les
gabarits et le code du coffre : 0 mention de preuve legale ou
d'horodatage certifie, dans les ecrans comme dans les commentaires.
Voir la section 4 pour le conflit avec l'architecture, section 6.

Stockage (critere 4.6-3) : fichiers dans un repertoire prive par
utilisateur, `media/pieces/coffre-prive/<id utilisateur>/`. Servis
uniquement par la vue authentifiee de telechargement, apres
controle du proprietaire (un autre utilisateur recoit 404, un
anonyme est redirige vers la connexion). Aucune URL publique
directe : `config/urls.py` n'expose pas `media/`. En production,
le serveur web ne doit pas exposer le repertoire media, et le
chiffrement au repos repose sur le volume chiffre de l'hebergeur
au Maroc (aucun chiffrement applicatif ajoute dans ce lot, a
confirmer avec l'hebergeur avant le lancement).

Aucun envoi vers un tiers (critere 4.6-4) : le depot ne declenche
aucun courriel et aucune transmission. Verifie par test : depot
sans F8, boite d'envoi vide. Les pieces ne quittent le coffre que
par l'action explicite de l'utilisateur (transmission F8, Lot 4).

URLs (prefixe `coffre/`, connexion requise) :

- `/coffre/` : liste des pieces et formulaire de depot ;
- `/coffre/deposer/` : depot (POST) ;
- `/coffre/pieces/<id>/telecharger/` : telechargement reserve au
  proprietaire ;
- `/coffre/pieces/<id>/supprimer/` : retrait reserve au
  proprietaire.

### 1.3 Mode MRE (application `mre`)

Aucun modele propre : le contenu est lu dans le corpus, domaine
"mre" (Droits des MRE, 110 questions importees au Lot 1). Le
profil MRE reste `Citoyen.est_mre` (Lot 1).

Page `/mre/` : themes documents, procuration, depot a distance,
puis les 10 blocs du corpus (A a J) avec leurs questions, chaque
question liee a sa fiche (`/api/questions/<id>/`). Libelle exact
affiche : "Mizane ne depose rien pour l'utilisateur." Le parcours
reutilise les ecrans F3 (parcours) par lien (`/parcours/domaine/
mre/` et `/parcours/`), sans dupliquer leur code. Ces liens sont
le point d'entree convenu avec l'application parcours : tant que
ses ecrans ne sont pas livres, ils ne resolvent pas encore.

### 1.4 Avertissement permanent

Chaque ecran des trois modules affiche : "Information juridique
generale. Elle ne remplace pas la consultation d'un avocat inscrit
a un barreau marocain pour un cas precis." (texte de
`settings.MIZANE_AVERTISSEMENT`, Lot 1). Verifie par test sur
chaque ecran.

## 2. Tests

53 tests ajoutes (tribunal 27, coffre 19, mre 7), en paquets
`tests/` avec `test_*.py` dans chaque application :

- tribunal : modele (base vide, adresse absente, verification),
  regles (chaque regle avec sa reference, seuils 5 000 et
  10 000 DH, nature inconnue, tribunal en base retrouve par type
  et ville), vues (formulaire, resultat sans adresse inventee,
  adresse verifiee, montant invalide, liste vide, API JSON),
  commande (import valide, sans source refuse, adresse vide
  admise, idempotence, type inconnu refuse, en-tete invalide
  refuse) ;
- coffre : modele DepotCoffre, vues (anonyme redirige, limites
  affichees avant depot, libelles honnetes par grep, depot reussi
  avec 0 envoi, repertoire prive par utilisateur, 3 depots avec
  3 dates et 3 domaines visibles, format refuse, fichier trop
  lourd refuse, telechargement et suppression reserves au
  proprietaire) ;
- mre : libelle exact, contenu lu du corpus, themes, liens F3,
  liens vers les questions, blocs, page sans corpus signalee
  honnetement.

Resultats :

- `manage.py test tribunal coffre mre` : 53 tests, 0 echec.
- `manage.py test` (suite complete) : 341 tests, 0 echec.
  Note : un premier passage complet a donne 308 tests avec
  2 echecs pendant que d'autres modules du Lot 2 etaient en cours
  d'ecriture en parallele ; le passage suivant, une fois les
  autres modules stabilises, est vert (341 tests, 0 echec). Les
  2 echecs n'etaient pas dans les modules tribunal, coffre ou mre.
- `manage.py check` : 0 probleme.
- 0 tiret cadratin et 0 tiret demi-cadratin dans les trois
  applications (verifie par script Python sur les fichiers .py
  et .html).
- Les tests d'upload du coffre isolent leur stockage (override de
  STORAGES vers un repertoire temporaire) : 0 fichier de test ne
  reste dans `media/`.

## 3. Comment lancer et verifier a la main

```bash
cd ~/workspace/mizane/plateforme
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

- GPS : ouvrir http://127.0.0.1:8000/tribunal/ , choisir
  "Litige entre particuliers", montant 20000, ville Oujda :
  tribunal de premiere instance, reference loi 38-15 art. 1er,
  adresse "adresse non verifiee, donnee manquante signalee".
  Avec montant 3000 : section de justice de proximite,
  loi 42-10 art. 10.
- Liste : http://127.0.0.1:8000/tribunal/tribunaux/ affiche
  0 tribunal tant qu'aucun import n'a eu lieu.
- Import (exemple, fichier a fournir par l'admin) :
  `manage.py importer_tribunaux --fichier tribunaux.csv`
- Coffre : creer un compte citoyen, se connecter, ouvrir
  http://127.0.0.1:8000/coffre/ : limites affichees avant le
  depot, deposer un PDF avec un domaine, verifier la date de
  depot et le domaine dans la liste, telecharger la piece,
  verifier qu'un autre compte recoit 404.
- MRE : http://127.0.0.1:8000/mre/ affiche les themes, les
  blocs et le libelle "Mizane ne depose rien pour l'utilisateur."

## 4. Decisions a trancher par Moulay

1. Donnees des tribunaux : aucune adresse n'existe dans la base.
   Qui fournit la liste des tribunaux (type, ville, adresse,
   telephone) et qui la verifie, et selon quelle source (site du
   ministere de la Justice, decret de carte judiciaire, autre) ?
   Sans ces donnees, le GPS donne le type de tribunal et la
   regle, mais jamais d'adresse avant le lancement.
2. Limites du coffre-fort : 10 Mo par piece, formats PDF, JPG,
   JPEG, PNG, DOC, DOCX, TXT, maximum 100 pieces par coffre.
   Valider ou modifier ces valeurs.
3. Chiffrement au repos : en production, il repose sur le volume
   chiffre de l'hebergeur au Maroc. Confirmer avec l'hebergeur
   que le volume est bien chiffre, et documenter l'offre exacte.
4. Conflit a trancher (critere 4.6-2 contre architecture,
   section 6) : le cahier des charges, critere 4.6-2, exige 0
   mention de preuve legale ou d'horodatage certifie dans les
   libelles ; l'architecture, section 6, demande d'afficher
   clairement a l'utilisateur que le coffre n'est JAMAIS une
   preuve legale ni un horodatage certifie. Ce lot applique le
   critere 4.6-2 a la lettre (formulation positive seulement :
   organisation et date de depot). Si Moulay veut la negation
   explicite a l'ecran, le test du critere 4.6-2 doit etre mis a
   jour en meme temps.
5. Liens F3 du parcours MRE (`/parcours/domaine/mre/`) : le
   point d'entree est convenu, mais les ecrans F3 ne sont pas
   encore livres par l'application parcours. Les liens ne
   resolvent pas tant que ces ecrans n'existent pas.
6. Seuil de proximite : la regle appliquee est "actions
   personnelles et mobilieres jusqu'a 5 000 DH" (loi 42-10,
   art. 10). La nature "famille", "travail" et "bail" ne passe
   jamais par la proximite dans ce lot, conformement aux
   exclusions de l'article 10. A confirmer avec l'avocat.
7. Injonction de payer (seuil 5 000 DH, loi 58-25, art. 233) :
   citee dans les regles comme reference connue du corpus, mais
   pas exposee comme un parcours a part dans le GPS. A trancher
   si le GPS doit proposer cette voie.

## 5. Manques constates

- Tribunaux : 0 adresse en base (par conception, voir section
  1.1). Manquent : toutes les adresses et tous les telephones
  des tribunaux de premiere instance, de commerce et
  administratifs, des sections de proximite, des cours d'appel
  et de la Cour de cassation, avec leur source de verification.
  Aucun guidage (itineraire) n'est fourni : il depend des
  adresses, absentes.
- Coffre : pas de chiffrement applicatif des fichiers (le
  chiffrement repose sur le volume de l'hebergeur, a confirmer) ;
  pas de versionning des pieces ; pas de telechargement en masse ;
  le repertoire `media/` n'est pas expose par Django en dev, mais
  la configuration du serveur de production doit interdire son
  acces direct (a verifier au deploiement).
- MRE : les ecrans F3 lies ne sont pas encore livres ; le contenu
  affiche est limite aux intitules et aux fiches du corpus (les
  8 points sont lus via l'API moteur, pas reaffiches ici) ; pas
  de parcours specifique pour la procuration pas a pas (le
  contenu vient des questions du corpus, Q13, Q26, Q34).
- Langues : les trois modules sont en francais seulement dans ce
  lot (l'avertissement existe en 4 langues dans settings, mais
  les ecrans n'ont pas de bascule de langue, comme les autres
  ecrans du Lot 2 a ce stade).
