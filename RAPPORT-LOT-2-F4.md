# Rapport de fin de module : Lot 2, F4 Alertes de delais

Date : 18 novembre 2026
Module : F4, application `alertes`
Statut : TERMINE et VERIFIE (module seul)

## 1. Ce qui a ete construit

### 1.1 Services deterministes (`alertes/services.py`)

Calcul pur, sans IA generative, sans contenu juridique code en dur :
- `couleur_delai(date_limite)` : rouge si moins de 48h restantes,
  orange si entre 3 et 7 jours, normal au-dela, "depasse" si la
  date est passee. Le creneau entre 48h et 3 jours, non couvert
  par le cahier, renvoie le code "a_confirmer" avec un libelle
  explicite ; aucune couleur n'est decidee a la place de Moulay.
- `reporter_au_premier_jour_ouvrable(jour)` : reporte un samedi,
  un dimanche ou un jour ferie fixe au premier jour ouvrable
  suivant, avec les motifs du report.
- `calculer_date_limite(date_depart, duree_jours)` et
  `resoudre_date_limite(date_limite)` : calcul de l'echeance puis
  report, avec mention du report en francais simple.
- `JOURS_FERIES_FIXES` : exactement les 9 jours feries fixes de
  la spec (1er janvier, 11 janvier, 1er mai, 30 juillet, 14 aout,
  20 aout, 21 aout, 6 novembre, 18 novembre). Utilisee uniquement
  pour alimenter la base ; le calcul lit la base, jamais la liste.
- Textes exacts du cahier : avertissement permanent
  ("information juridique générale, ne remplace pas la
  consultation d'un avocat") et note sur les fetes religieuses
  ("Les fêtes religieuses dépendent du calendrier lunaire :
  dates a confirmer chaque année.").
- Une date limite saisie vaut pour la fin de la journee (23h59,
  fuseau Africa/Casablanca).

### 1.2 Modeles utilises

- `dossiers.AlerteDelai` (lot 1, reutilise tel quel, non modifie) :
  libelle, date limite, dossier lie, avocat, statut.
- `corpus.JourFerie` (lot 1, reutilise tel quel, non modifie) :
  alimente par la commande `charger_jours_feries`.
- `alertes.DetailDelai` (nouveau, migration
  `alertes/migrations/0001_initial.py`) : detail de la saisie
  rattache en OneToOne a une AlerteDelai. Conserve le type de
  delai (texte libre saisi par l'utilisateur), la date de depart,
  la duree, la date limite saisie avant report, et la mention du
  report. Aucune liste fermee de delais types.

### 1.3 Commande de chargement des jours feries

`manage.py charger_jours_feries --annee 2027` : charge les 9 jours
feries fixes dans JourFerie pour l'annee donnee (annee en cours
par defaut). Idempotente (second passage : 0 creation). A lancer
une fois par annee, et apres chaque reconstruction de la base.
Base de developpement alimentee : 9 jours en 2026, 9 jours en
2027, tous de type "fixe". Aucune fete religieuse n'est chargee.

### 1.4 Vues et URLs (prefixe `alertes/`, deja cable dans config)

- `GET /alertes/` (connexion requise) : liste des alertes de
  l'avocat connecte, triees par echeance, avec couleur F4 calculee
  en direct, temps restant, type de delai, mention du report.
  Avertissement permanent et note sur les fetes religieuses sur
  l'ecran.
- `GET/POST /alertes/nouveau/` (connexion requise, compte avocat) :
  formulaire de saisie (libelle, type de delai en texte libre,
  soit une date limite, soit une date de depart et une duree,
  dossier lie facultatif). Creation d'une AlerteDelai et de son
  DetailDelai, avec report applique.
- `POST /alertes/<id>/traitee/` (connexion requise) : marque une
  alerte traitee. Seul l'avocat proprietaire peut le faire
  (404 sinon).
- `GET/POST /alertes/calculer/` (sans connexion, sans
  enregistrement) : calcul d'echeance en JSON. Parametres
  `date_limite` (AAAA-MM-JJ) ou `date_depart` + `duree_jours`.
  Renvoie date saisie, date retenue apres report, mention du
  report, couleur, libelle, temps restant, avertissement et note
  sur les fetes religieuses. Rien n'est enregistre en base.

### 1.5 Gabarits

- `alertes/templates/alertes/liste.html` : tableau des alertes
  avec pastilles de couleur (rouge, orange, normal, depasse,
  a confirmer en violet), mentions de report, avertissement et
  note sur les fetes religieuses.
- `alertes/templates/alertes/nouvelle.html` : formulaire de
  saisie, avertissement et note sur les fetes religieuses.

### 1.6 Administration

`DetailDelai` est enregistre dans l'administration Django
(`alertes/admin.py`). `AlerteDelai` etait deja enregistre dans
`dossiers/admin.py` au lot 1 (non touche).

## 2. Criteres 4.3 verifies

- 4.3-2 : delai a 24h = rouge. Test
  `TestCouleurDelai.test_delai_a_24h_rouge`, et test d'interface
  sur la liste.
- 4.3-3 : delai a 5 jours = orange. Test
  `TestCouleurDelai.test_delai_a_5_jours_orange`, et test
  d'interface sur la liste. Borne 7 jours = orange, 8 jours =
  normal, egalement testes.
- 4.3-4 : date limite tombant un 1er janvier, report au premier
  jour ouvrable suivant, mention du report affichee. Tests :
  1er janvier 2026 (jeudi) reporte au 2 janvier 2026 ;
  1er janvier 2027 (vendredi, suivi d'un week-end) reporte au
  lundi 4 janvier 2027 ; samedi reporte au lundi. Mention
  affichee sur la liste et dans la reponse JSON, conservee dans
  DetailDelai.
- 4.3-5 : 0 date de fete religieuse dans le code. Verifie par
  script Python sur `alertes/` (aucune mention de fete
  religieuse) et par test (la commande ne charge que des jours
  de type "fixe"). La note exacte est affichee sur les deux
  ecrans et renvoyee par l'endpoint JSON.
- Avertissement permanent : present sur les deux ecrans et dans
  la reponse JSON, texte exact verifie par test.
- 0 tiret cadratin et 0 demi-cadratin litteral dans tout le code
  du projet (verifie par script Python sur .py, .html, .md, .txt,
  hors .venv) : 0 occurrence.

## 3. Tests

45 tests ajoutes dans `alertes/tests/` (paquet tests/, comme les
autres applications) :
- `test_services.py` : 18 tests (couleurs, report, textes exacts).
- `test_modeles.py` : 2 tests (DetailDelai, suppression en
  cascade).
- `test_commande.py` : 4 tests (9 jours, type fixe, idempotence,
  annees independantes).
- `test_vues.py` : 21 tests (liste, creation, marquer traitee,
  calculer JSON, acces et propriete).

Resultat module seul : 45 tests, 0 echec.
Resultat suite complete : voir section 6.

## 4. Comment lancer et verifier a la main

```bash
cd ~/workspace/mizane/plateforme
.venv/bin/python manage.py migrate
.venv/bin/python manage.py charger_jours_feries --annee 2026
.venv/bin/python manage.py charger_jours_feries --annee 2027
.venv/bin/python manage.py runserver
```

Puis, sans compte :
- `curl "http://127.0.0.1:8000/alertes/calculer/?date_limite=2026-01-01"`
  doit renvoyer `date_limite_retenue: 2026-01-02`, `reporte: true`
  et la mention du report.
- `curl "http://127.0.0.1:8000/alertes/calculer/?date_depart=2026-11-18&duree_jours=5"`
  doit renvoyer `date_limite_retenue: 2026-11-23`, couleur orange.

Avec un compte avocat (creer le compte puis le profil Avocat
dans l'administration, ou via le shell) :
- ouvrir `http://127.0.0.1:8000/alertes/` : liste (vide au debut),
  avertissement et note sur les fetes religieuses visibles ;
- `http://127.0.0.1:8000/alertes/nouveau/` : enregistrer un delai
  avec date limite 2027-01-01, verifier le report au 4 janvier
  2027 affiche sur la liste, puis un delai a 24h (rouge) et un
  delai a 5 jours (orange).

## 5. Decisions a prendre par Moulay

1. Fenetre orange : l'orange commence-t-il a 48h ou a 72h ?
   En attendant, le creneau 48h-3 jours s'affiche "Couleur a
   confirmer" (pastille violette, libelle explicite). La decision
   est documentee dans JOURNAL-DECISIONS.md (entree lot 2 F4).
2. Heures d'envoi des rappels : le module affiche les alertes, il
   n'envoie rien (aucun courriel, SMS ni tache planifiee dans ce
   lot). A trancher : canal (courriel, SMS, les deux) et heures
   d'envoi des rappels F4. A ne pas confondre avec les rappels F8
   (24h et 48h) ni avec les alertes de fin de pilote (jours 23,
   27 et 29), qui sont des mecanismes distincts.
3. Delais citoyens : le modele du lot 1 ne lie une alerte qu'a un
   avocat. Faut-il etendre le modele pour enregistrer les delais
   d'un citoyen, ou le calcul sans enregistrement
   (`/alertes/calculer/`) suffit-il pour les citoyens ?

## 6. Suite complete et verification systeme

- Module seul : `.venv/bin/python manage.py test alertes` :
  45 tests, 0 echec.
- `manage.py check` : 0 probleme.
- Suite complete (derniere execution, 18 nov. 2026) :
  341 tests, 3 echecs, tous dans `recherche` (autre module du
  lot 2, en cours de construction en parallele par un autre
  agent, hors perimetre de ce module) :
  `test_detail_question_8_points_et_avertissement`,
  `test_page_reponse_8_points_et_avertissement`,
  `test_question_partielle_reste_liste_proches`.
  Aucun echec dans `alertes`. Le total passe de 95 tests (lot 1)
  a 341 parce que les autres modules du lot 2 sont en cours
  d'ajout en parallele ; les 3 echecs restants ne concernent pas
  F4 et ne sont pas corriges ici (interdiction de toucher aux
  autres applications).
- Test en direct (serveur de developpement) : `/sante/` 200 ;
  `/alertes/calculer/?date_limite=2026-01-01` renvoie la date
  retenue 2026-01-02 avec mention du report ; delai a 5 jours
  renvoie couleur orange ; `/alertes/` sans connexion redirige
  vers `/comptes/connexion/?next=/alertes/`.

## 7. Manques constates et divergences

- Divergence lot 1 / lot 2 sur la couleur stockee : le champ
  `niveau` de `dossiers.AlerteDelai` (lot 1) applique orange de
  48h a 7 jours, alors que l'affichage F4 applique orange de 3 a
  7 jours avec le creneau 48h-3 jours a confirmer. La liste F4
  calcule la couleur en direct et n'utilise pas le champ stocke.
  Quand Moulay tranchera la fenetre orange, aligner les deux
  (modification de `dossiers/models.py`, hors perimetre de ce
  module).
- Enregistrement citoyen impossible en base avec le modele
  actuel (voir decision 3 ci-dessus). Le calcul sans
  enregistrement est fourni en attendant.
- Aucun envoi de rappel dans ce lot (voir decision 2).
- La liste F4 ne couvre que les alertes de l'avocat connecte ;
  le cockpit avocat du lot 3 reprendra ces couleurs.
- Fichiers non touches, conformement a la mission :
  `config/settings_*.py`, `config/urls.py`, corpus, maquette,
  MEMORY.md, fichiers de verification, fiches SOS, autres
  applications, dossier `moteur/`.
