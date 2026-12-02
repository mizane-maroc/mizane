# Rapport de fin de lot : Lot 1, fondation de la plateforme Mizane

Date : 18 novembre 2026
Objectif final : produit complet pret le vendredi 30 avril 2027
Statut du lot : TERMINE et VERIFIE

## 1. Ce qui a ete livre

Projet : `~/workspace/mizane/plateforme/`
Stack : Python 3.12, Django 5.1.15 LTS, PostgreSQL en production,
SQLite en developpement local. Aucun serveur PostgreSQL n'etait
disponible dans l'environnement de construction : le developpement
se fait en SQLite, la production exige PostgreSQL via DATABASE_URL.

### 1.1 Squelette projet Django fonctionnel

Structure `config/` avec reglages separes base, dev et prod.
La production exige DJANGO_SECRET_KEY, ALLOWED_HOSTS et
DATABASE_URL, sinon une erreur explicite bloque le demarrage.
Verifie : sans variables, le demarrage refuse avec le message
"DJANGO_SECRET_KEY est obligatoire en production." ; avec les
variables et une URL PostgreSQL, le chargement reussit, DEBUG
vaut False, moteur PostgreSQL.
Fichiers : `manage.py`, `.env.example`, `.gitignore`, `README.md`,
`JOURNAL-DECISIONS.md`, `requirements.txt` fige (Django 5.1.15,
psycopg 3.3.9).

### 1.2 Modeles de donnees : 26 entites

Ecart constate : la mission parle de 24 entites, le tableau de
l'architecture (section 3.2) en liste 26. Les 26 sont toutes
modelisees : Utilisateur, Citoyen, Avocat, Domaine, Question
verifiee, Article BO, Dossier F8, Piece, Alerte delai, Abonnement,
Paiement, Idee, Vote, Note Bourse, Acte, Calcul, Coffre, Passeport,
Journal horodate, Convention pilote, Specialite, Jour ferie, Veille
BO, Notification, Session, Modele d'acte.
Chaque modele declare DONNEES_PERSONNELLES pour le marquage loi
09-08. Migrations : 26 appliquees, 0 erreur.

### 1.3 Roles et authentification

Utilisateur a identifiant courriel (connexion par courriel ou
telephone). Roles : citoyen (dont MRE comme profil, pas comme
role), avocat paliers 1, 2 et 3 (palier 1 par defaut, palier 2 et 3
par regles), admin.
Endpoints JSON : inscription, connexion, deconnexion,
deconnexion totale, profil, reinitialisation du mot de passe
(vues Django + 6 gabarits). Permission `peut_recevoir_f8` pour
les avocats. Sessions revocables, middleware de revocation.
Pas de double authentification dans ce lot (point a trancher).

### 1.4 Moteur deterministe en 6 etapes

Structure complete : recevoir, normaliser, rechercher,
selectionner, rendre en 8 points, tracer. Aucun contenu juridique
code en dur, aucune IA generative a l'execution. Regle de score
documentee (exact = 1.0, tous jetons = 0.8, sinon proportion ;
seuil 0.5 par defaut, a valider). Table de synonymes darija vide
(a remplir manuellement). API : `GET /api/domaines/`,
`GET /api/domaines/<slug>/`, `GET /api/questions/<id>/`,
`POST /api/recherche/`. Chaque recherche est tracee dans
HistoriqueRecherche (enregistre dans l'administration Django).

### 1.5 Import du corpus verifie

Commande `manage.py importer_corpus` (lecture seule des fichiers
phase0, jamais de modification du corpus). Rapport detaille :
`RAPPORT-IMPORT-CORPUS.md`.
Totaux reels, verifies en base par le coordinateur :
100 fichiers lus, 100 domaines, 10 214 questions importees
(toutes au statut publie), 3 757 articles BO distincts, 303 lois
distinctes, 230 articles avec numero BO, 6 435 liens
question-article. Import idempotent (deuxieme passage : 0
creation, 10 214 mises a jour).
Ecart avec la maquette (10 151 questions attendues) : +63,
entierement explique dans le rapport (12 domaines a +8, 3 a -8,
Police -10, Penal +1). La maquette n'a pas ete touchee.

### 1.6 Tests automatises

95 tests, 0 echec : comptes 23, moteur 31, modeles 37, import 4.
Controle systeme Django : 0 probleme. Les tests utilisent une
base de test separee, avec des donnees de test clairement fausses,
jamais du droit invente.

## 2. Verification en direct par le coordinateur

Serveur de developpement lance, avec le corpus importe :
- `/sante/` : 200.
- `/api/domaines/` : 100 domaines.
- Recherche du titre exact avec accents ("CDI ou CDD : quelle
  difference, et dans quels cas le CDD est-il autorise ?") :
  statut "reponse", question Travail Q1, 8 points rendus,
  2 sources, texte reel du corpus.
- Inscription en direct (avec jeton CSRF) : HTTP 201, compte
  citoyen MRE cree en base, puis supprime.
- Administration Django : accessible (redirection vers la
  page de connexion).
- 0 tiret cadratin et 0 tiret demi-cadratin litteral dans tout le
  code du projet (verifie par script Python). Le contenu importe
  du corpus contient 0 cadratin et 221 demi-cadratins, comptes
  seulement, texte non modifie.

## 3. Comment lancer le projet

```bash
cd ~/workspace/mizane/plateforme
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # puis remplir les valeurs
.venv/bin/python manage.py migrate
.venv/bin/python manage.py importer_corpus
.venv/bin/python manage.py runserver
```

Puis ouvrir http://127.0.0.1:8000/sante/ (doit repondre
`{"statut": "ok", "produit": "mizane"}`) et
http://127.0.0.1:8000/admin/ pour l'administration.
Tests : `.venv/bin/python manage.py test`
Verification 0 tiret : voir la section du README.

## 4. Ce qui reste pour les lots suivants

Lot 2 (coeur) : moteur a regler (accents, mots vides, seuil),
interfaces web citoyen et avocat, F1 a F10, paliers et
abonnements, paiements, dossiers F8 avec compteur 72h, coffre,
calculateurs, alertes delais, veille BO, hors ligne, SOS,
Pacte, Miroir, Passeport, Boite a Idees, Bourse, Traducteur.
Lot 3 a 7 : selon le cahier des charges (paiements CMI et especes,
back-office admin complet, securite et audit, tests de charge,
deploiement chez l'hebergeur au Maroc, declaration CNDP).

## 5. Decisions a trancher par Moulay

1. Nombre d'entites : 26 modelisees contre 24 annoncees. Les 2
   lignes supplementaires (Session, Modele d'acte) sont-elles
   attendues, ou 2 entites doivent-elles fusionner ?
2. Maquette en retard sur le corpus (+63 questions) : mettre a
   jour les effectifs de la maquette (12 domaines a 118 au lieu
   de 110, etc.), ou accepter l'ecart ?
3. Liaison articles : 8 008 questions sans article BO lie. Valider
   une table de correspondance codes vers numeros de loi verifiee
   au BO (par exemple Code du travail = 65-99, Code de commerce
   = 15-95, Moudawana = 70-03), ou accepter le taux actuel
   (2 206 questions liees sur 10 214) ?
4. Doctrine en prose : 186 blocs non importes. Les laisser hors
   corpus, ou les importer autrement (autre modele, ou questions
   avec points vides) ?
5. Tirets dans le contenu importe (221 demi-cadratins) : normaliser
   a la relecture, ou conserver tels que verifies ?
6. Points 8 vides (6 questions : Assurances Q46-Q50, Retraite
   Q82) et 590 questions sans date de derniere verification
   (5 fichiers sans date lisible) : completer les sources
   manquantes dans les corpus, ou accepter ?
7. Double authentification : methode et obligation exacte
   (architecture : obligatoire admin et paliers 2 et 3).
8. Duree de session par role, blocage apres echecs repetes de
   connexion, duree du lien de reinitialisation (defaut Django
   3 jours).
9. Seuil du moteur (0.5 par defaut), tolerance aux accents et
   aux fautes, filtrage des mots vides, table de synonymes
   darija a remplir, filtre sur le statut publie ou non,
   authentification par jeton pour l'API.
10. Fenetre d'alerte 48h-72h : l'orange commence-t-il a 48h ou
    a 72h ? (Lot 1 applique orange de 48h a 7 jours.)
11. Statuts du Passeport (brouillon, pret, transmis) : valider
    avec le workflow exact.
12. F8 : depart du compteur 72h (transmission ou lecture) et
    article 33 contre 143 (la maquette cite 33, le cahier 143).
13. Hebergeur et offre exacte, domaine et marque avant ou apres
    le lancement, equipe et budget des lots suivants.

## 6. Limites honnetes du lot

- Base de developpement en SQLite : la recherche plein texte
  PostgreSQL n'est active qu'en production ; le comportement de
  recherche peut differer legerement entre les deux moteurs.
- Le moteur rend des listes de questions proches quand le score
  est de 0.8 sans accents, et pour des questions sans sens avec
  des mots courants : reglage a faire au Lot 2, avant toute
  mise entre les mains d'un utilisateur.
- Aucune interface web dans ce lot : API JSON et administration
  Django seulement. Les ecrans arrivent au Lot 2.
- Aucun paiement, aucun envoi de courriel ou de SMS, aucune
  tache planifiee dans ce lot.
- Le compte admin de test de la verification a ete supprime
  avec la reconstruction de la base ; recreer un superutilisateur
  avec `createsuperuser` pour utiliser l'administration.
