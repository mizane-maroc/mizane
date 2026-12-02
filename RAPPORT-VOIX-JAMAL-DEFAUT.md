# Rapport : voix Jamal par defaut (Azure), Mouna en option

Date : 18 novembre 2026. Decision de Moulay le 18 novembre 2026
("Ka nekhtar Jamal"). Statut : configure et teste en base de
developpement.

## 1. Resume

- Fournisseur choisi : Azure AI Speech, enregistre sous le nom
  `azure` dans le module `voix/`, mais NON branche : aucun
  compte Azure cree, aucune cle, aucun appel reseau. La voix
  ne sera audible qu'une fois le compte Azure cree et branche
  (lot ulterieur, avec test d'ecoute par Moulay).
- Voix par defaut : Jamal (``ar-MA-JamalNeural``, masculin,
  locale ``ar-MA``). Voix en option : Mouna
  (``ar-MA-MounaNeural``, feminin, meme locale). Les deux noms
  ont le chiffre 1 en numerologie pythagoricienne (leadership,
  premier, pionnier) : Mouna 19 -> 1, Jamal 10 -> 1.
- Choix expose dans le contrat de lecture : endpoint
  `GET /voix/lecture/<question_id>/?voix=mouna`, champ `voix`
  (identifiant, nom, defaut, locale, liste des voix
  disponibles). Sans parametre : Jamal. Une voix inconnue est
  refusee (400) avec un message clair qui liste les voix
  disponibles : jamais de voix inventee, jamais de repli
  silencieux.
- `manage.py check` : 0 probleme. Suite complete : **479 tests,
  0 echec** (462 avant, 17 nouveaux). Module voix seul :
  62 tests, 0 echec (45 avant, 17 nouveaux). Syntaxe JS du
  gabarit verifiee par `node --check`.
- Corpus intact : 0 fichier `phase0-*.md` modifie. Aucun texte
  modifie : seule la configuration des voix change.
- 0 tiret cadratin et 0 tiret demi-cadratin dans tous les
  fichiers livres (verifie par grep, et par le test de libelles
  du module voix).

## 2. Configuration des voix (`voix/tts.py`)

Constantes enregistrees :

- `FOURNISSEUR_AZURE = "azure"`, `LOCALE_DARIJA_DEFAUT = "ar-MA"`.
- `VOIX_JAMAL = "ar-MA-JamalNeural"`,
  `VOIX_MOUNA = "ar-MA-MounaNeural"`.
- `VOIX_DARIJA_DEFAUT = VOIX_JAMAL`,
  `VOIX_DARIJA_ALTERNATIVE = VOIX_MOUNA`.
- Les voix Azure n'ont pas de variante :
  `VARIANTE_DARIJA_DEFAUT` vaut None (l'ancienne variante A
  etait liee a la voix Helio de l'outil d'echantillon).
- `resoudre_voix(demandee)` : sans demande (None ou chaine
  vide) : Jamal. Accepte le nom court (`jamal`, `mouna`,
  insensible a la casse) ou l'identifiant complet
  (`ar-MA-JamalNeural`, `ar-MA-MounaNeural`). Toute autre valeur
  leve ValueError avec un message clair qui liste les deux voix
  disponibles.
- `voix_disponibles()` : liste ordonnee, Jamal (par defaut)
  puis Mouna (en option).
- `FournisseurTTSAzure` (nom `azure`) : classe concrete du
  fournisseur Azure, enregistree dans `FOURNISSEURS_TTS`, mais
  non branchee : `disponible()` renvoie Faux, `synthetiser()`
  leve `FournisseurTTSIndisponible` (compte Azure non cree,
  aucune cle). Le branchement reel implementera ces deux
  methodes dans cette classe, la cle venant d'une variable
  d'environnement, jamais du code.
- `fournisseur_tts()` : fournisseur Azure par defaut quand
  aucun reglage n'est present ; repli sur le fournisseur non
  branche si le nom configure est inconnu.
- `FournisseurTTS.__init__` valide la voix par
  `resoudre_voix` : un reglage de voix inconnue (par exemple
  l'ancienne voix Helio, qui n'est pas une voix Azure) leve
  ValueError au lieu d'etre utilise en silence.

## 3. Contrat de lecture (`preparer_lecture`, endpoint)

`preparer_lecture(question, voix_demandee=None)` resout la voix
avant tout le reste, pour qu'une voix inconnue soit rejetee
meme quand le fournisseur n'est pas branche. Le champ `voix`
de la charge utile contient maintenant :

- `id` (identifiant Azure complet), `nom` (Jamal ou Mouna),
  `defaut` (vrai pour Jamal), `locale` (`ar-MA`),
  `variante` (None), `langue_synthese` (`ar`),
  `choisie_le` (`2026-11-18`), `choisie_par` (Moulay, choix du
  18 novembre 2026), `voix_disponibles` (les deux voix, dans
  l'ordre).

Endpoint `GET /voix/lecture/<question_id>/` (`voix/views.py`) :
lit le parametre `?voix=` et le transmet a `preparer_lecture` ;
une voix inconnue renvoie 400 avec le message clair
("Voix inconnue : ... . Voix disponibles : Jamal ...
et Mouna ..."). Sans parametre : Jamal.

Messages :

- Fournisseur indisponible : "aucun fournisseur de synthese
  vocale n'est branche (le compte Azure AI Speech n'est pas
  encore cree, aucune cle configuree). Le texte a lire reste
  affiche a l'ecran."
- Point 1 non pret : "La lecture vocale en darija n'est pas
  encore disponible pour cette question : la traduction darija
  en ecriture arabe n'a pas encore ete fournie. La voix choisie
  reste Jamal (ar-MA-JamalNeural, voix par defaut)." (ou Mouna,
  "en option", si Mouna est demandee).

## 4. Page de saisie (`voix/saisie.html`, `voix/views.py`)

- La page affiche la voix par defaut (Jamal, identifiant,
  locale) et la liste des deux voix.
- Choix par boutons radio (Jamal coche par defaut, Mouna en
  option) : la lecture demande `?voix=` avec le nom court
  choisi (`jamal` ou `mouna`).
- La ligne de voix dans la reponse et la mention d'apercu
  utilisent le nom de la voix demandee (Jamal ou Mouna) et
  mentionnent le fournisseur Azure, jamais Helio.

## 5. Fichiers livres (tous dans `~/workspace/mizane/plateforme/`)

- `voix/tts.py` : configuration Azure, `resoudre_voix`,
  `voix_disponibles`, `FournisseurTTSAzure`, defaut
  fournisseur Azure, `preparer_lecture` avec `voix_demandee`.
- `voix/views.py` : parametre `?voix=` sur l'endpoint,
  contexte de la page (nom, locale, voix disponibles).
- `voix/templates/voix/saisie.html` : affichage des voix,
  choix par boutons radio, lecture avec `?voix=`.
- `voix/tests/test_voix_jamal.py` : 17 nouveaux tests.
- `voix/tests/test_tts.py`, `voix/tests/test_voix.py`,
  `voix/tests/test_decoupage_lecture_continue.py` : tests
  existants mis a jour (Helio -> Jamal, fournisseur
  `non_branche` -> `azure`).
- `voix/README.md` : section voix Azure, interface,
  reglages, etat actuel.
- `JOURNAL-DECISIONS.md` : decision 17 ajoutee.
- `RAPPORT-VOIX-JAMAL-DEFAUT.md` : le present rapport.

Interdits respectes : aucun fichier corpus, maquette,
MEMORY.md, fichier de verification ou fiche SOS touche ; aucun
message a Moulay ; aucune cle Azure inventee, aucun appel
reseau ; aucun sous-agent ; aucun programme ni cron cree.

## 6. Tests

- `manage.py check` : 0 probleme.
- Suite complete `manage.py test` : 479 tests, 0 echec
  (462 avant, 17 nouveaux).
- Module voix seul : 62 tests, 0 echec (45 avant, 17
  nouveaux).
- Nouveaux tests (`voix/tests/test_voix_jamal.py`, 17) :
  resolution de la voix (defaut, noms courts insensibles a la
  casse, identifiants complets, voix inconnue rejetee avec
  message clair listant les deux voix), liste des voix
  disponibles, fournisseur par defaut Azure non branche
  (voix Jamal, synthese refusee avec mention du compte Azure),
  reglage de voix Mouna respecte et reglage Helio refuse,
  contrat de lecture (Jamal par defaut, Mouna choisie par nom
  court et par identifiant complet, voix inconnue leve
  ValueError), endpoint (sans parametre Jamal, `?voix=mouna`
  Mouna, `?voix=inexistante` 400 clair), page de saisie (choix
  radio Jamal / Mouna visible, 0 mention de Helio).
- Tests existants mis a jour : fournisseur par defaut Azure
  non branche, demande de synthese avec la voix Jamal,
  lecture complete avec la voix Jamal, page de saisie et
  endpoint de lecture (voix Jamal, fournisseur `azure`),
  docstring du test de decoupage (Jamal).
- Gabarit : syntaxe JS verifiee par `node --check` (1 bloc
  script, 0 erreur). L'enchainement cote navigateur avec la
  voix choisie est verifie par lecture du code et par le
  contrat API teste ; il n'existe pas de navigateur headless
  dans cet environnement pour un test d'ecoute reel.
- Rappel honnete : la voix Jamal ne sera audible qu'une fois
  le compte Azure cree et branche. Le present lot livre la
  configuration et le choix, pas l'audio.

## 7. Ce qui reste

1. Creer le compte Azure AI Speech et brancher le fournisseur
   (lot ulterieur) : implementer `disponible()` et
   `synthetiser()` dans `FournisseurTTSAzure`, cle par variable
   d'environnement, puis test d'ecoute de Jamal et de Mouna
   par Moulay sur le texte darija avant mise en service.
2. Ecrire la reponse de fond de n=75 (MRE Q89), puis passer sa
   traduction en `disponible=True` (nouveau chargement).
3. Traduire les points 2 a 8 (lots suivants).
4. Verifier le chiffre "54 jours" (n=19) aupres de la CNSS, et
   confirmer par un juriste les points non tranches signales
   dans le rapport d'assemblage.
