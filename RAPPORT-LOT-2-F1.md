# Rapport de fin de module : Lot 2, F1 Recherche et mode hors ligne

Date : 18 novembre 2026
Statut du module : TERMINE et VERIFIE

## 1. Ce qui a ete livre

Application `recherche`, sous le prefixe `recherche/` (deja cable
dans config/urls.py, non touche).

### 1.1 Page et API de recherche en langage naturel

- Page `GET /recherche/` : formulaire (francais, arabe, darija,
  anglais, choix persiste en session), resultat du moteur
  deterministe existant, jamais de reponse inventee.
- `POST /recherche/api/` (JSON {question, langue, domaine
  optionnel}) et `GET /recherche/api/?question=...` : meme
  resultat en JSON, avec la cle `domaines_proches` en plus.
- Detail d'une question : `GET /recherche/questions/<id>/`
  (8 points, sources BO, avertissement ; 404 propre si inconnue).
- Reponse affichee au format 8 points existant, dans l'ordre,
  avec repli francais signale point par point quand la traduction
  manque. Chaque recherche est tracee dans HistoriqueRecherche
  par le moteur, comme au Lot 1.
- Avertissement permanent sur chaque reponse, lu dans
  settings.MIZANE_AVERTISSEMENT, dans la langue demandee.

### 1.2 Corrections du moteur (moteur/services.py, normalisation seulement)

Les deux observations du Lot 1 sont reglees, les 31 tests moteur
existants restent verts sans modification :
- question exacte sans accents : reponse directe a 1.0 (verifie
  sur le titre Travail Q1, avec et sans accents) ;
- question sans sens avec des mots courants : "je ne sais pas",
  "je ne comprends pas du tout", "je ne veux pas" donnent
  "je ne sais pas" au lieu d'une liste de proches.
Mecanisme : filtrage des mots vides (MOTS_VIDES_FR, MOTS_VIDES_AR,
MOTS_VIDES_DAR : mots grammaticaux seulement, aucun mot de contenu
juridique) dans rechercher() et dans le score, sur la question ET
sur l'intitule, des deux cotes. normaliser() est inchangee. Une
question sans aucun jeton utile donne je ne sais pas. Seuil garde
a 0.5 (settings.MOTEUR_SEUIL_SCORE), valeur par defaut a
confirmer. Table SYNONYMES_DARIJA toujours vide : aucune entree
inventee.

### 1.3 Je ne sais pas et domaines proches

Si aucune question ne correspond : "Je ne sais pas." affiche,
plus les domaines proches par similarite de mots avec les noms de
domaines (nom francais, noms traduits, slug ; score = mots
partages / mots utiles, limite 5, tri deterministe). Sans mot
partage, aucun domaine n'est propose.

### 1.4 Mode hors ligne

- Page `GET /recherche/mes-reponses/` : "Mes reponses consultees",
  lue dans HistoriqueRecherche (statut reponse seulement).
  Connecte : son historique en base. Sans compte : lignes
  memorisees dans sa session (50 maximum).
- Service worker minimal `GET /recherche/sw.js` (portee
  /recherche/) : met en cache cette page et chaque page de reponse
  deja ouverte, rien d'autre. Page Mes reponses en reseau
  d'abord, repli cache hors ligne ; pages de reponses en cache
  d'abord, mise a jour en arriere-plan.
- Texte exact affiche sur la page : "Ce qui n'est pas téléchargé
  n'est pas disponible hors ligne."

### 1.5 Textes d'interface en 4 langues

Libelles dans recherche/textes.py (francais, arabe, darija en
alphabet latin, anglais, repli francais). Ce sont des libelles
d'interface rediges pour ce lot, pas du contenu juridique.

## 2. Fichiers

- `recherche/views.py` (page, API, detail, mes reponses, service
  worker), `recherche/urls.py`, `recherche/services.py`
  (domaines proches), `recherche/textes.py` (4 langues).
- `recherche/templates/recherche/base.html`,
  `recherche.html`, `question.html`, `mes_reponses.html`,
  `question_introuvable.html`, `sw.js` (service worker).
- `recherche/tests/__init__.py`, `test_normalisation.py`,
  `test_domaines_proches.py`, `test_vues.py` (33 tests).
- `moteur/services.py` : normalisation seulement (listes de mots
  vides, jetons_utiles, filtrage dans rechercher et dans le
  score, documentation).
- `JOURNAL-DECISIONS.md` : section "Lot 2, F1 recherche et mode
  hors ligne" ajoutee. Aucun autre fichier touche.

## 3. Tests

- Tests ajoutes : 33 (normalisation 9, domaines proches 7,
  vues 17).
- Suite complete : 341 tests, 0 echec. Ce total comprend les
  tests des autres modules du Lot 2 ajoutes en parallele par
  d'autres agents (95 tests au Lot 1 + 33 de ce module + reste
  des autres modules).
- `manage.py check` : 0 probleme.
- 0 tiret cadratin et 0 tiret demi-cadratin litteral dans les
  fichiers du lot (verifie par script Python ; les sequences
  d'echappement \u2014 et \u2013 dans les tests ne sont pas des
  caracteres tiret).
- Verifie en direct sur le corpus reel (serveur de developpement)
  : page 200, question CDI/CDD sans accents en 8 points,
  question sans sens en "je ne sais pas", page Mes reponses 200
  avec la phrase exacte hors ligne, sw.js 200
  (application/javascript), API je ne sais pas 200.

## 4. Comment lancer et verifier a la main

```bash
cd ~/workspace/mizane/plateforme
.venv/bin/python manage.py runserver
```

- Ouvrir http://127.0.0.1:8000/recherche/ puis chercher
  "CDI ou CDD : quelle difference, et dans quels cas le CDD
  est-il autorise ?" : reponse directe en 8 points, avec
  sources et avertissement.
- Chercher "je ne sais pas ce que je veux dire" : "Je ne sais
  pas." affiche, sans liste de proches.
- Chercher "quelle difference entre CDI et CDD" : liste de 2
  questions proches, cliquer pour choisir.
- Ouvrir http://127.0.0.1:8000/recherche/mes-reponses/ apres
  une recherche : la reponse consultee est listee, avec la
  phrase exacte hors ligne. Couper le reseau (ou arreter le
  serveur puis recharger depuis le cache du navigateur apres
  une premiere visite en ligne) : la page et les reponses deja
  ouvertes restent lisibles.
- API : POST http://127.0.0.1:8000/recherche/api/ avec
  {"question": "CDI ou CDD : quelle difference, et dans quels
  cas le CDD est-il autorise ?"}.

## 5. Decisions a prendre par Moulay

1. Seuil du moteur (0.5 par defaut) : confirmer apres un test
   sur des questions reelles avant le lancement.
2. Listes de mots vides : valider les listes francaise et arabe,
   et la premiere version courte darija ; signaler tout mot de
   contenu retire a tort (par exemple un mot qui doit compter
   dans une question).
3. Synonymes darija : la table est vide ; chaque entree doit
   etre fournie et validee manuellement avant integration.
4. Domaines proches : la proposition ne porte que sur les noms
   de domaines ; confirmer que c'est suffisant, ou demander une
   similarite avec le contenu des questions du domaine.
5. Textes d'interface en arabe et en darija : a faire relire et
   valider (rediges pour ce lot, circuit de traduction valide
   a confirmer).

## 6. Manques constates

- Aucun titre du corpus ne contient le mot "préavis" : la
  question exemple du cahier ("mon propriétaire veut me sortir
  sans préavis") donne honnetement "je ne sais pas" sur le
  corpus actuel. Les questions du bail parlent d'expulsion et de
  congé avec d'autres mots. C'est un manque de couverture du
  corpus, pas du moteur ; le moteur n'invente aucun lien.
- La recherche darija reste limitee : sans synonymes darija et
  sans traductions darija des intitules (la plupart absentes),
  une question en darija ne trouve une reponse que si ses mots
  cles sont en francais ou en arabe.
- La recherche arabe repose sur les traductions d'intitules
  quand elles existent ; la plupart des intitules n'ont pas de
  traduction arabe en base.
- Le service worker ne met en cache que les pages deja
  visitees : une reponse jamais ouverte en ligne n'est pas
  disponible hors ligne, comme l'annonce la phrase exacte.
- La page Mes reponses d'un visiteur sans compte ne vit que
  dans son navigateur (session) : changer de navigateur ou
  vider les donnees efface la liste.
- Aucune recherche plein texte PostgreSQL en developpement
  (SQLite) : le comportement peut differer legerement en
  production, comme au Lot 1.
