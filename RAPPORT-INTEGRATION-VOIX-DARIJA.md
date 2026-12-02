# Rapport : integration des 100 traductions darija dans la lecture vocale F2

Date : 18 novembre 2026. Statut : integre et teste en base de
developpement. Style valide par Moulay le 18 novembre 2026
(ecriture arabe, variante A, voix Helio).

Source des traductions :
`/home/hatch/workspace/mizane/traductions-darija-100-premieres.json`
(100 objets ; rapport d'assemblage :
`~/workspace/mizane/traductions-darija-100-rapport.md`).
Les fichiers sources n'ont pas ete modifies.

## 1. Ce qui est integre

Les 100 traductions darija du point 1 (l'explication simple) sont
chargees en base de developpement et servies par l'endpoint de
lecture `GET /voix/lecture/<question_id>/` :

- 100 lignes `voix.TraductionDarija`, 99 disponibles,
  1 indisponible (n=75, voir section 4).
- 111 passages vocaux au total (96 textes en un seul passage,
  plus les 4 longues decoupes, voir section 3).
- Pour les 99 questions disponibles, `point1_pret` est vrai et la
  lecture est prete cote contenu. Les points 2 a 8 restent sans
  texte darija : `texte_pret` reste faux tant qu'ils ne sont pas
  traduits, et c'est attendu.

Fichiers livres (tous dans `~/workspace/mizane/plateforme/voix/`,
sauf le rapport et le journal) :

- `models.py` : modele `TraductionDarija`.
- `migrations/0001_initial.py` : migration du modele.
- `admin.py` : enregistrement du modele dans l'administration.
- `management/commands/charger_traductions_darija.py` : commande
  de chargement idempotente (`--fichier`, defaut le JSON des 100).
- `decoupage.py` : `decouper_passages(texte, longueur_max=800)`.
- `tts.py` : priorite point 1 a la traduction, nouvelle fonction
  `passages_lecture_point`, `preparer_lecture` enrichi et regle
  de `disponible` redefinie.
- `README.md` : section sur les traductions et etat actuel mis
  a jour.
- `tests/test_traductions_darija.py` : 15 nouveaux tests.
- `tests/test_tts.py` : 2 tests adaptes a la nouvelle regle de
  `disponible`, intention conservee.

## 2. Pourquoi un modele separe : le motif de l'importeur

Fait decisif, verifie dans le code : l'importeur du corpus
(`corpus/management/commands/importer_corpus.py`, ligne 1142)
fait :

`QuestionVerifiee.objects.update_or_create(defaults={"points": points, ...})`

Il ECRASE donc le champ `points` a chaque reimport. Stocker les
traductions dans `points["1"]["dar"]` les aurait fait disparaitre
au prochain reimport du corpus. Les traductions vivent donc dans
le modele separe `voix.TraductionDarija` (OneToOne vers
`corpus.QuestionVerifiee`, `related_name="traduction_darija"`),
qui survit aux reimports. La commande de chargement est
idempotente (`update_or_create` par question) et ne modifie ni
les fichiers corpus ni le point 1 francais en base. Verifie en
base de developpement : apres chargement, `points["1"]["dar"]`
de Bail Q15 vaut toujours None, et un second chargement laisse
le total a 100 lignes.

Champs du modele : `question` (OneToOne, CASCADE),
`texte_darija` (texte darija en ecriture arabe, point 1),
`passages` (JSON, liste de chaines dans l'ordre), `numero_lot`
(1 a 100), `disponible` (defaut True), `raison_indisponible`
(vide par defaut), `note_traduction` (vide par defaut).
Herite de `communs.models.ModeleBase`, `DONNEES_PERSONNELLES = []`.

Correspondance des identifiants : champ `domaine` du JSON
normalise (minuscules, accents supprimes via `unicodedata`) vers
`Domaine.slug` ; numero extrait de `id` par la regex `Q(\d+)$`.
Toute correspondance manquante est une erreur listee, jamais
devinee. Verifiee sur plusieurs cas dont Copropriete (accent dans
le JSON, slug `copropriete` sans accent) : n=42 Copropriete Q51,
n=1 Bail Q15, n=68 MRE Q6, n=84 Education Q1, n=100
Successions Q30.

## 3. Decoupage des 4 textes longs

`decouper_passages` decoupe aux frontieres de phrases
(ponctuation `.` `!` `؟` `…` suivie d'un espace), accumule les
phrases jusqu'a 800 caracteres, ne coupe jamais une phrase
(une phrase seule plus longue que le maximum reste entiere).
La concatenation des passages, joints par un seul espace,
reproduit le texte d'origine (espaces normalises). Verifie par
test sur les 4 longues et en base.

| n | Question | Longueur | Passages |
|---|---|---|---|
| 4 | Travail Q13 | 1 057 car. | 2 (712, 344) |
| 10 | Travail Q27 | 1 173 car. | 2 (604, 568) |
| 54 | Consommation Q36 | 3 034 car. | 5 (691, 665, 777, 707, 190) |
| 55 | Consommation Q42 | 4 232 car. | 6 (677, 631, 602, 790, 766, 761) |

Les 96 autres restent en un seul passage, egal au texte entier.
Point de vigilance signale : 22 de ces 96 textes depassent
800 caracteres (le plus long : n=67 Circulation Q37, 1 997 car.),
mais la consigne limitait le decoupage aux 4 longues nommees.
Si Moulay le demande, le decoupage pourra etre etendu aux 22
autres d'un seul changement dans la commande.

## 4. Cas particuliers

- n=75 (MRE Q89, double nationalite) : le point 1 ne donne
  aucune reponse de fond, il reformule seulement la question.
  Ligne creee avec `disponible=False` et la raison en base :
  "Le point 1 ne donne aucune reponse de fond : il reformule
  seulement la question. Reponse a ecrire avant l'integration."
  Le texte est conserve mais jamais servi : `point1_pret` est
  faux pour cette question. Une reponse de fond doit etre ecrite
  avant l'integration.
- n=19 (Travail Q20, conge de maternite) : le chiffre "54 jours"
  est a verifier aupres de la CNSS. Texte conserve tel quel, le
  chiffre est present dans la traduction, avec sa reserve.
- n=34 (Famille Q25, idda) : le point 1 francais ne chiffre pas
  les durees (veuve, enceinte, divorcee non enceinte). Traduction
  conservee telle quelle, sans duree inventee.

## 5. Regle de disponibilite et endpoint

`preparer_lecture` renvoie maintenant `point1_pret` (booleen),
`point1_passages` (liste) et, dans chaque entree de `points`,
un champ `passages` (liste). `texte_pret` garde sa semantique :
vrai seulement si les 8 points ont un texte en ecriture arabe.

`disponible` est redefini : fournisseur disponible ET point 1
pret. Avant, il exigeait les 8 points, ce qui aurait rendu les
100 traductions validees inutilisables tant que les points 2 a 8
ne sont pas traduits. La lecture vocale F2 lit le point 1,
l'explication simple : c'est lui qui decide.

Messages :

- Fournisseur indisponible : message existant inchange
  ("aucun fournisseur de synthese vocale n'est branche").
- Fournisseur disponible mais point 1 non pret : "La lecture
  vocale en darija n'est pas encore disponible pour cette
  question : la traduction darija en ecriture arabe n'a pas
  encore ete fournie. La voix choisie reste Helio (variante A)."
- Sinon : message vide.

`texte_lecture_point(question, 1)` : d'abord la
`TraductionDarija` disponible (source "dar"), sinon la regle
existante du corpus (`points["1"]["dar"]` puis
`points["1"]["ar"]`). Points 2 a 8 : regle existante inchangee.
`passages_lecture_point(question, numero)` : point 1, la liste
`passages` de la traduction si elle existe et est disponible,
sinon `[texte]` si un texte existe, sinon `[]` ; autres points,
`[texte]` si un texte existe, sinon `[]`.

## 6. Statut du fournisseur TTS : honnete et inchange

Aucun fournisseur reel n'est branche, aucune cle, aucun appel
reseau. L'interface `FournisseurTTS` reste interchangeable, le
fournisseur reste `non_branche` par defaut. `disponible` reste
donc False en production tant qu'aucun fournisseur n'est branche,
et c'est normal : l'integration livre le contenu et le circuit,
pas une fausse connexion. Avec un faux fournisseur disponible
(en test seulement), les 99 questions disponibles donnent
`disponible: true` et un message vide. Le branchement d'un
fournisseur reel reste un lot ulterieur, avec test d'ecoute par
Moulay avant mise en service (voir `voix/README.md`).

## 7. Tests

- `manage.py check` : 0 probleme.
- Suite complete `manage.py test` : 456 tests, 0 echec
  (441 avant ce travail, 15 nouveaux).
- Module voix seul : 39 tests, 0 echec (24 avant, 15 nouveaux).
- Nouveaux tests (`voix/tests/test_traductions_darija.py`) :
  chargement des 100 sur le vrai JSON (100 lignes, 99
  disponibles, n=75 indisponible avec la raison exacte,
  correspondance id sur 5 cas dont Copropriete, idempotence),
  decoupage des 4 longues (plus d'1 passage, phrases completes,
  concatenation egale au texte d'origine, ordre preserve),
  96 autres en un seul passage, decoupage unitaire (vide, court,
  phrase seule plus longue que le maximum, ponctuation arabe),
  priorite de la traduction pour le point 1, passages du point 1,
  endpoint avec traduction (faux fournisseur disponible :
  `point1_pret` vrai, passages presents, `disponible` vrai,
  message vide), point 1 seul suffit (`texte_pret` faux,
  `disponible` vrai), question sans traduction (message "pas
  encore disponible pour cette question"), n=75 (`point1_pret`
  faux), 0 traduction vide, tous les textes en ecriture arabe,
  cas n=19 et n=34 conserves tels quels.
- Tests existants adaptes (`voix/tests/test_tts.py`) :
  `test_preparer_lecture_texte_manquant` (message sur la
  traduction darija manquante du point 1) et
  `test_preparer_lecture_complete_disponible` (point 1 pret
  suffit, `texte_pret` garde sa semantique). Intention conservee.
- 0 tiret cadratin et 0 tiret demi-cadratin dans tous les fichiers
  livres (verifie par grep), y compris le present rapport et le
  journal.

## 8. Ce qui reste

1. Ecrire la reponse de fond de n=75 (MRE Q89) puis passer sa
   traduction en `disponible=True` (nouveau chargement).
2. Traduire les points 2 a 8 (lots suivants) pour que `texte_pret`
   devienne vrai ; la lecture du point 1 n'en depend pas.
3. Brancher un fournisseur TTS reel (lot ulterieur), avec test
   d'ecoute par Moulay avant mise en service.
4. Decider si les 22 autres textes de plus de 800 caracteres
   doivent aussi etre decoupes en plusieurs passages.
5. Verifier le chiffre "54 jours" (n=19) aupres de la CNSS, et
   confirmer par un juriste les points non tranches signales dans
   le rapport d'assemblage.
