# Rapport de fin de lot : Lot 2, module Calculateurs (delais et indemnite)

Date : 18 novembre 2026
Perimetre : application `calculateurs` seulement, dans
`~/workspace/mizane/plateforme/`. Aucun autre fichier touche, sauf
l'ajout d'une section au JOURNAL-DECISIONS.md (journal tenu a jour
par lot). `config/settings_*.py`, `config/urls.py`, `dossiers/models.py`,
le corpus, la maquette, MEMORY.md, les fiches SOS et le dossier
`moteur/` n'ont pas ete modifies.

## 1. Ce qui a ete livre

### 1.1 Fichiers

- `calculateurs/services.py` : logique deterministe pure, sans
  dependance aux vues. Delais (liste fermee, reports, mentions) et
  indemnite (tranches, majoration, dommages, preavis).
- `calculateurs/forms.py` : `DelaiForm` et `IndemniteForm`.
- `calculateurs/views.py` : 3 ecrans HTML et 3 endpoints JSON.
- `calculateurs/urls.py` : routes sous le prefixe `calculateurs/`
  (deja cable dans `config/urls.py`).
- `calculateurs/templates/calculateurs/` : `index.html`,
  `delais.html`, `indemnite.html`.
- `calculateurs/tests/` : `test_delais.py`, `test_indemnite.py`,
  `test_vues.py` (53 tests). L'ancien `tests.py` vide a ete remplace
  par ce paquet, comme dans les autres applications.
- `JOURNAL-DECISIONS.md` : section « Lot 2, module calculateurs ».

### 1.2 URLs et endpoints

Ecrans HTML (avertissement permanent sur chaque ecran) :

- `GET /calculateurs/` : accueil, liste fermee des 4 delais.
- `GET/POST /calculateurs/delais/` : calculateur de delais.
- `GET/POST /calculateurs/indemnite/` : simulateur d'indemnite.

API JSON (meme regles, `csrf_exempt` comme l'API moteur du Lot 1) :

- `GET /calculateurs/api/delais/liste/` : les 4 delais et
  l'avertissement.
- `POST /calculateurs/api/delais/` : `{"date_depart": "2026-11-17",
  "delai": "mise_en_demeure", "enregistrer": false}`.
- `POST /calculateurs/api/indemnite/` : salaire, anciennete, contrat,
  faute grave, delegue, abusif, categorie, enregistrer.

### 1.3 Calculateur de delais (criteres 4.4-1 a 4.4-10)

Liste fermee, exactement 4 delais, avec leurs references :

| Delai | Duree | Reference | Depart 2026-11-17 |
|---|---|---|---|
| Mise en demeure | 30 jours | Code penal, art. 481 | 17 decembre 2026 |
| Recours contre une decision d'AG de copropriete | 2 mois | loi 18-00, art. 59 bis 11 | 17 janvier 2027 |
| Action contre le transporteur | 1 an | DOC, art. 389, point 4 | 17 novembre 2027 |
| Prescription de l'action en reparation | 5 ans | DOC, art. 106 | 17 novembre 2031 |

Regles appliquees : mois et annees calendaires (31 decembre plus
2 mois donne 28 fevrier) ; samedi reporte au lundi suivant ; jour
ferie fixe (1er janvier, 11 janvier, 1er mai, 30 juillet, 14 aout,
20 aout, 21 aout, 6 novembre, 18 novembre) reporte au lendemain,
avec boucle pour les feries consecutifs et un lundi ferie apres un
samedi ; mention du report affichee ; delai depasse affiche
« Delai depasse le ... » avec la date calculee visible ; date de
depart vide donne aucun resultat, aucun plantage ; note fetes
religieuses affichee sur chaque resultat (« Les fetes religieuses
dependent du calendrier lunaire : dates a confirmer chaque
année. »), aucune date religieuse codee en dur.

Point d'attention (voir JOURNAL-DECISIONS.md) : le 17 janvier 2027
tombe un dimanche et le critere 4.4-2 exige cette date. Le dimanche
n'est donc jamais decale et le report n'aboutit jamais un dimanche.
La question (le dimanche doit-il decaler ?) et la base juridique du
report restent ouvertes pour l'avocat.

### 1.4 Simulateur d'indemnite (criteres 4.5-1 a 4.5-12)

Formules :

- Salaire horaire = salaire mensuel x 12 / 2288 (soit divise par
  190,67). Le calcul utilise 2288 exact, pas 190,67 arrondi.
- Tranches art. 53 : 96 h par an (annees 1 a 5), 144 h (6 a 10),
  192 h (11 a 15), 240 h (au-dela de 15 ans). Une fraction d'annee
  compte comme une annee entiere, au tarif de sa tranche.
- Indemnite = total des heures x salaire horaire.

Cas de reference (non-regression) : salaire 6 000 DH, anciennete
8 ans, CDI, pas de faute grave : 912 heures, salaire horaire
31,47 DH, indemnite 28 699,30 DH.

Tous les criteres 4.5-2 a 4.5-12 sont couverts : 3 ans = 288 h
(9 062,94 DH) ; 5 ans et 1 mois = 624 h (19 636,36 DH) ; 4 mois =
0 DH avec explication art. 52 ; faute grave = 0 DH avec explication
art. 61 (et modules a 0) ; delegue = majoration art. 58, total
double (57 398,60 DH) ; abusif = dommages art. 41, 1,5 mois par
annee comptee, plafond 36 mois (8 ans : 12 mois, 72 000 DH ;
30 ans : plafonne a 36 mois, 216 000 DH) ; cadre 6 ans = preavis
3 mois, 18 000 DH ; employe 6 mois = preavis 8 jours, 1 600 DH
(salaire / 30 x 8) ; autre contrat que CDI = message « Ce bareme
vaut pour le CDI. Pour un autre contrat, consulte un avocat. » ;
detail par tranche, total des heures, salaire horaire avec formule
affichee, montant, references, avertissements.

References affichees : Code du travail, art. 52, 53, 55, 56, 57
(art. 58 si delegue, art. 61 si faute grave, art. 41 si abusif,
art. 43, 44, 51 et decret n° 2-04-469 du 29 decembre 2004 si
preavis). Avertissements : estimation non garantie, moyenne des
52 semaines, minimum legal (convention plus favorable possible),
diviseur a confirmer, cumul non tranche, perte d'emploi hors
perimetre.

### 1.5 Enregistrement

Un calcul n'est enregistre dans `dossiers.Calcul` (type `delai` ou
`indemnite`, entrees et resultat en JSON) que si l'utilisateur est
connecte ET le demande (case « Enregistrer ce calcul dans mon
historique » ou champ `enregistrer` a vrai dans l'API). Sans compte,
rien n'est envoye ni stocke. `dossiers/models.py` n'a pas ete modifie.

## 2. Tests

- Module seul : 53 tests, 0 echec.
- Suite complete : 341 tests, 0 echec (`manage.py test`, 252 s).
  Premiere passe de la suite complete pendant le lot : 308 tests,
  19 echecs et 1 erreur, tous dans les modules freres en cours
  d'ecriture au meme moment par d'autres agents (parcours et autres
  lots 2) ; aucun dans `calculateurs`. Apres leur fin d'ecriture,
  la suite repasse a 0 echec.
- `manage.py check` : 0 probleme.
- Verification 0 tiret (script Python, caracteres construits avec
  chr) : 0 tiret cadratin et 0 tiret demi-cadratin dans tout le
  module et dans la section ajoutee au journal. Note : le grep du
  README avec l'echappement unicode ne s'etend pas dans ce shell et
  donne un faux positif sur une sequence d'echappement en source ;
  le test 0 tiret du module evite donc toute sequence en source
  (voir JOURNAL-DECISIONS.md).
- Verification en direct (serveur de developpement, port 8001,
  arrete ensuite) : `/sante/` 200, liste des 4 delais, POST delais
  2026-11-17 donne 2026-12-17, POST indemnite 6 000 DH et 8 ans
  donne 28 699,30 DH, pages HTML 200 avec avertissement.

## 3. Comment lancer et verifier a la main

```bash
cd ~/workspace/mizane/plateforme
.venv/bin/python manage.py test calculateurs
.venv/bin/python manage.py runserver
```

Puis ouvrir http://127.0.0.1:8000/calculateurs/ , /calculateurs/delais/
(date 2026-11-17, mise en demeure : 17 decembre 2026) et
/calculateurs/indemnite/ (6 000 DH, 8 ans, CDI, pas de faute grave :
28 699,30 DH).

## 4. Decisions a prendre par Moulay (ou par l'avocat)

1. Diviseur 190,67 : a confirmer par l'avocat avant le lancement
   (critere 4.5-12). Documente comme decision ouverte dans le code,
   les avertissements et le journal. Si le diviseur change, les
   montants attendus sont recalcules.
2. Indemnite de perte d'emploi : hors perimetre, non calculee
   (cahier des charges, question 11). Faut-il l'integrer un jour,
   apres verification de son regime au Bulletin officiel ?
3. Cumul art. 59 : les trois montants sont affiches separement, sans
   total global, tant que le cumul n'est pas tranche par l'avocat.
4. Report au premier jour ouvrable : base juridique a confirmer par
   l'avocat, et trancher si le dimanche doit decaler (le cas de
   reference du 17 janvier 2027, un dimanche, impose aujourd'hui de
   ne pas decaler le dimanche).
5. Regle du 29 fevrier (29 fevrier 2028 plus 1 an donne 28 fevrier
   2029) : a confirmer par l'avocat.
6. Point de depart exact des delais de 1 an (DOC art. 389, point 4)
   et de 5 ans (DOC art. 106) : a confirmer par l'avocat avant
   affichage dans l'interface (cahier des charges, question 8).
7. Majoration art. 58 : appliquee a l'indemnite de licenciement
   seulement (ni dommages, ni preavis). A confirmer par l'avocat.

## 5. Manques constates

- Aucune interface en arabe, darija ou anglais pour ce module :
  ecrans en francais seulement (les 4 langues arrivent avec le
  circuit de traduction valide du Lot 2).
- Pas de lien entre le calculateur de delais et les alertes F4 :
  l'utilisateur ne peut pas encore transformer un delai calcule en
  alerte (module alertes, autre agent du Lot 2).
- Pas de test de charge ni de verification d'accessibilite des
  ecrans (hors perimetre du lot).
- Le serveur de developpement utilise pour la verification en direct
  a ete arrete ; rien ne tourne sur le port 8001.
