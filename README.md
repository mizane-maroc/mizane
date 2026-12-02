# Plateforme Mizane (Lot 1 : socle)

Application web d'information juridique marocaine : 100 domaines,
10 151 questions verifiees au Bulletin officiel, reponses en 8 points,
parcours citoyen, espace avocat, dossiers F8.

Ce depot contient le Lot 1 : squelette Django, modeles de donnees,
authentification et roles, moteur deterministe (squelette), import du
corpus, tests automatises.

## Regles non negociables

- Aucune IA generative a l'execution. Moteur deterministe, matrice fixe.
- Seul l'arabe du Bulletin officiel fait foi.
- Serveur et donnees au Maroc. Declaration CNDP prealable (loi 09-08).
- Aucune commission jamais (loi 66-23 art. 143). Forfait fixe seulement.
- 0 tiret cadratin et 0 demi-cadratin dans l'interface, les documents
  generes et le code des contenus affiches.
- Aucun contenu juridique invente : le corpus est fourni, il s'importe,
  il ne se redige pas.

## Stack

- Python 3.12, Django 5.1 LTS, PostgreSQL en production (SQLite en
  developpement local).
- Voir `requirements.txt` pour les versions exactes.

## Installation

```bash
cd ~/workspace/mizane/plateforme
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

Le serveur de developpement ecoute sur http://127.0.0.1:8000/.
Point de controle : http://127.0.0.1:8000/sante/ renvoie
`{"statut": "ok", "produit": "mizane"}`.

## Environnements

- Developpement : `config.settings_dev` (defaut), base SQLite,
  courriels affiches dans la console.
- Production : `config.settings_prod`, base PostgreSQL hebergee au
  Maroc, secrets par variables d'environnement (voir `.env.example`).
  `DJANGO_SECRET_KEY`, `ALLOWED_HOSTS` et `DATABASE_URL` sont
  obligatoires, sinon le demarrage echoue avec une erreur explicite.

## Structure

```text
config/         Parametres (base, dev, prod), URLs, WSGI, ASGI
communs/        Base des modeles, constantes partagees
comptes/        Utilisateur, Citoyen, Avocat, sessions, conventions
corpus/         Domaine, QuestionVerifiee, ArticleBO, veille, modeles
dossiers/       Dossier F8, Piece, Coffre, Passeport, Acte, Calcul
paiements/      Abonnement, Paiement
communaute/     Idee, Vote, NoteBourse
journal/        Journal horodate, Notification
moteur/         Moteur deterministe en 6 etapes, API de recherche
alertes/        Alertes de delais F4 (lot 2) : couleurs, jours feries
```

## Alertes de delais (F4, lot 2)

L'utilisateur enregistre ses delais (libelle, type de delai,
date de depart ou date limite, dossier lie). Couleurs : rouge
moins de 48h, orange 3 a 7 jours ; le creneau 48h-3 jours attend
la decision de Moulay et s'affiche "a confirmer". Les jours
feries fixes sont exclus du calcul, avec report au premier jour
ouvrable suivant et mention du report. Les fetes religieuses ne
sont jamais codees en dur.

```bash
.venv/bin/python manage.py charger_jours_feries --annee 2026
.venv/bin/python manage.py charger_jours_feries --annee 2027
```

Pages : `/alertes/` (liste), `/alertes/nouveau/` (saisie),
`/alertes/calculer/?date_limite=AAAA-MM-JJ` (calcul sans
enregistrement). Rapport du module : `RAPPORT-LOT-2-F4.md`.

## Import du corpus

Le corpus fourni (fichiers `phase0-*-corpus.md` dans
`~/workspace/mizane/`, en lecture seule, jamais modifies) s'importe
avec :

```bash
.venv/bin/python manage.py importer_corpus --dry-run
.venv/bin/python manage.py importer_corpus
```

Rapport d'import : `RAPPORT-IMPORT-CORPUS.md` (nombres par domaine,
ecarts, articles BO crees).

## Tests

```bash
.venv/bin/python manage.py test
.venv/bin/python manage.py test comptes corpus moteur
```

Les tests utilisent une base de test separee, avec des donnees de test
clairement fausses (marquees "de test"), jamais du droit invente.

## Verification 0 tiret

```bash
grep -rn $'\u2014\|\u2013' --include="*.py" --include="*.md" --include="*.html" \
  . --exclude-dir=.venv --exclude-dir=__pycache__
```

Resultat attendu : 0 occurrence.

## Documentation du lot

- `RAPPORT-LOT-1.md` : rapport de fin de lot (livrables, tests,
  decisions en attente).
- `JOURNAL-DECISIONS.md` : journal des decisions techniques.
- `RAPPORT-IMPORT-CORPUS.md` : rapport d'import du corpus.
