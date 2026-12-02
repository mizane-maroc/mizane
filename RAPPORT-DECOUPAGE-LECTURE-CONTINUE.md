# Rapport : decoupage generalise et lecture continue (voix darija)

Date : 18 novembre 2026. Decision de Moulay le 18 novembre 2026
(choix "Decouper avec lecture continue", apres l'etude Mayer,
principe de segmentation : segments au rythme de l'apprenant,
controle du rythme par l'utilisateur). Statut : integre et teste
en base de developpement.

## 1. Resume

- Decoupage generalise a tout texte de plus de 800 caracteres :
  26 textes decoupes (les 4 deja decoupes a l'integration + les
  22 nouveaux), **135 passages au total** (111 avant + 24) ;
  les 74 textes de 800 caracteres ou moins restent en un seul
  passage.
- Lecture continue : contrat `lecture_continue` dans l'endpoint
  `GET /voix/lecture/<question_id>/` et lecteur dans le gabarit
  `voix/saisie.html` (enchainement automatique, pause, retour a
  un chapitre precis, reecoute d'un seul passage).
- `manage.py check` : 0 probleme. Suite complete : **462 tests,
  0 echec** (456 avant, 6 nouveaux). Syntaxe JS du gabarit
  verifiee par `node --check`.
- Corpus intact : 0 fichier `phase0-*.md` modifie. Aucun texte
  modifie : seul le decoupage change, jamais le contenu.
- 0 tiret cadratin et 0 tiret demi-cadratin dans tous les
  fichiers livres (verifie par grep).
- n=75 (MRE Q89) toujours indisponible.

## 2. Les 22 textes decoupes

Regle generalisee dans la commande `charger_traductions_darija`
(un seul changement de regle : longueur du texte au lieu de la
liste des 4 nommees). Decoupage par `voix.decoupage.
decouper_passages` (maximum 800 caracteres, aux frontieres de
phrases, jamais de phrase coupee). Aucun passage ne depasse 800
caracteres dans ce lot. La concatenation des passages, joints
par un seul espace, reproduit le texte d'origine (espaces
normalises), verifie en base pour les 22.

| n | Question | Longueur | Passages |
|---|---|---|---|
| 7 | Circulation Q15 | 860 car. | 2 (764, 95) |
| 14 | Travail Q11 | 989 car. | 2 (800, 188) |
| 16 | Travail Q14 | 1 038 car. | 2 (704, 333) |
| 18 | Travail Q19 | 913 car. | 2 (723, 189) |
| 19 | Travail Q20 | 1 612 car. | 3 (723, 621, 266) |
| 20 | Travail Q23 | 810 car. | 2 (702, 107) |
| 22 | Travail Q28 | 1 040 car. | 2 (752, 287) |
| 23 | Travail Q29 | 1 207 car. | 2 (767, 439) |
| 25 | Famille Q9 | 819 car. | 2 (512, 306) |
| 26 | Famille Q10 | 836 car. | 2 (748, 87) |
| 27 | Famille Q11 | 924 car. | 2 (733, 190) |
| 48 | Consommation Q12 | 846 car. | 2 (745, 100) |
| 51 | Consommation Q19 | 909 car. | 2 (514, 394) |
| 52 | Consommation Q28 | 972 car. | 2 (784, 187) |
| 56 | Consommation Q45 | 1 362 car. | 2 (700, 661) |
| 58 | Circulation Q14 | 1 116 car. | 2 (736, 379) |
| 60 | Circulation Q20 | 949 car. | 2 (677, 271) |
| 67 | Circulation Q37 | 1 997 car. | 3 (779, 797, 419) |
| 74 | MRE Q69 | 1 397 car. | 2 (751, 645) |
| 76 | Sante Q1 | 958 car. | 2 (765, 192) |
| 83 | Sante Q45 | 955 car. | 2 (729, 225) |
| 89 | Education Q33 | 954 car. | 2 (473, 480) |

Les 22 nouveaux totalisent 46 passages (au lieu de 22 textes
en un seul passage) : +24 passages. Total : 111 + 24 = 135.

Correction d'une erreur de comptage en cours de travail : un
premier calcul annoncait 146 passages (111 + 35). Le 35
comptait aussi les 11 passages supplementaires des 4 longues
deja decoupes, qui etaient deja dans le total de 111. Le bon
total est 135, confirme par le test et par la base de
developpement (26 textes decoupes, 135 passages).

## 3. Lecture continue : mecanisme

### 3.1 Contrat API (`voix/tts.py`, `preparer_lecture`)

L'endpoint `GET /voix/lecture/<question_id>/` renvoie
maintenant le champ `lecture_continue` :

- `mode` : `continue_automatique` quand le point 1 est pret,
  `indisponible` sinon (question sans traduction, ou n=75).
- `nombre_passages` : nombre de chapitres du point 1.
- `chapitres` : liste dans l'ordre, pour chaque chapitre
  `index` (0, 1, 2...), `longueur` (en caracteres) et `texte`.

Le mode ne depend que du contenu (point 1 pret), pas du
fournisseur : `disponible` reste l'indicateur qui exige en plus
un fournisseur branche. Les champs existants
(`point1_passages`, `points`) sont inchanges.

### 3.2 Lecteur dans le gabarit (`voix/templates/voix/saisie.html`)

Quand le mode est `continue_automatique`, la zone de lecture
affiche un panneau "Lecture continue" :

- Les passages s'enchainent tout seuls, comme les chapitres
  d'un livre audio : a la fin d'un passage, le suivant demarre
  automatiquement (evenement de fin de passage, avec un
  compteur de generation qui ignore les fins annulees).
- Boutons : Lecture, Pause, Reprendre, Precedent, Suivant,
  Reecouter ce passage.
- Liste des chapitres : un bouton par passage ("Passage 1
  (764 car.)", "Passage 2..."), cliquable pour revenir a un
  passage precis et le jouer ; le chapitre en cours est mis en
  gras, avec l'indicateur "Passage X sur Y" et l'etat
  ("Lecture en cours.", "Lecture en pause.", "Lecture
  arretee.").
- La lecture utilise l'API SpeechSynthesis du navigateur, avec
  la langue `ar` et, si le navigateur en propose une, une voix
  arabe. Le panneau l'etiquette clairement comme apercu :
  "Apercu avec la voix de votre navigateur (ce n'est pas la
  voix Helio choisie). La voix Helio sera utilisee quand le
  fournisseur de synthese vocale sera branche." Si le
  navigateur ne propose pas de lecture audio, ou pas de voix
  arabe, un message clair l'indique et le texte reste affiche
  a l'ecran.

Aucun fournisseur reel n'est branche, aucune cle, aucun appel
reseau : l'apercu passe par l'appareil de l'utilisateur, comme
la dictee du meme gabarit (API de reconnaissance vocale du
navigateur, deja en place au lot 2). La voix Helio choisie
sera utilisee quand le fournisseur reel sera branche (lot
ulterieur, avec test d'ecoute par Moulay).

## 4. Fichiers livres (tous dans `~/workspace/mizane/plateforme/`)

- `voix/management/commands/charger_traductions_darija.py` :
  regle de decoupage generalisee (longueur au lieu de la liste
  des 4 nommees), docstring mise a jour.
- `voix/tts.py` : champ `lecture_continue` dans
  `preparer_lecture`, docstring mise a jour.
- `voix/templates/voix/saisie.html` : panneau de lecture
  continue (chapitres, controles, apercu navigateur).
- `voix/views.py` : docstring mise a jour (apercu navigateur
  clairement etiquete).
- `voix/tests/test_traductions_darija.py` : les deux tests
  d'etat mis a jour (26 textes longs, 74 autres en un seul
  passage).
- `voix/tests/test_decoupage_lecture_continue.py` : 6 nouveaux
  tests.
- `voix/README.md` : contrat `lecture_continue`, decoupage
  generalise, lecteur et apercu, total 135 passages.
- `JOURNAL-DECISIONS.md` : decision 16 ajoutee.
- `RAPPORT-DECOUPAGE-LECTURE-CONTINUE.md` : le present rapport.

Interdits respectes : aucun fichier corpus, maquette,
MEMORY.md, fichier de verification ou fiche SOS touche ; aucun
message a Moulay ; aucun programme ni cron cree.

## 5. Tests

- `manage.py check` : 0 probleme.
- Suite complete `manage.py test` : 462 tests, 0 echec
  (456 avant, 6 nouveaux).
- Module voix seul : 45 tests, 0 echec (39 avant, 6 nouveaux).
- Nouveaux tests
  (`voix/tests/test_decoupage_lecture_continue.py`) : les 22
  nouveaux decoupes (plus d'1 passage, concatenation egale au
  texte d'origine, chaque passage 800 caracteres au plus,
  passages non finaux termines par une ponctuation de fin de
  phrase), total 135 passages, contrat `lecture_continue` dans
  `preparer_lecture` (mode, nombre, chapitres dans l'ordre avec
  index, longueur et texte, concatenation egale au texte
  darija), mode indisponible sans traduction et pour n=75,
  endpoint avec le contrat.
- Tests existants mis a jour
  (`voix/tests/test_traductions_darija.py`) : decoupage des 26
  textes longs, 74 autres en un seul passage.
- Gabarit : syntaxe JS verifiee par `node --check` (1 bloc
  script, 0 erreur). L'enchainement automatique cote
  navigateur (fin de passage suivant, pause, retour a un
  chapitre, reecoute) est verifie par lecture du code et par le
  contrat API teste ; il n'existe pas de navigateur headless
  dans cet environnement pour un test d'ecoute reel.
- Base de developpement : commande relancee, 100 lignes,
  99 disponibles, 1 indisponible (n=75), 26 textes decoupes,
  135 passages, concatenations verifiees une par une pour les
  22 nouveaux.

## 6. Ce qui reste

1. Ecrire la reponse de fond de n=75 (MRE Q89), puis passer sa
   traduction en `disponible=True` (nouveau chargement).
2. Traduire les points 2 a 8 (lots suivants) pour que
   `texte_pret` devienne vrai ; la lecture du point 1 n'en
   depend pas.
3. Brancher un fournisseur TTS reel (lot ulterieur), avec test
   d'ecoute par Moulay avant mise en service : la voix Helio
   remplacera alors l'apercu navigateur dans le lecteur.
4. Verifier le chiffre "54 jours" (n=19) aupres de la CNSS, et
   confirmer par un juriste les points non tranches signales
   dans le rapport d'assemblage.
