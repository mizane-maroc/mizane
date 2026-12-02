# Rapport importeur v2 (final) : mise a jour de l'importeur et application des 5 sous-decisions

Date : 18 novembre 2026. Importeur : `corpus/management/commands/importer_corpus.py`. Donnees : `corpus/data/cpc_decisions.json`, `corpus/data/doc_abroges.json`.

## 1. Resume

- Questions liees : **8 872 sur 10 214 (86,9 %)**, contre 8 825 a l'import v2 et 3 299 au 2e reimport du matin. Le plafond prevu de 8 804 est depasse de 68, grace aux corrections finales (sigles CPC/CPP/CP et « Constitution » nue), qui n'etaient pas dans l'estimation du plafond.
- Questions sans article lie : 1 342 (contre 1 389 en v2).
- Tests : **441, 0 echec** (377 lots 1 et 2 + 64 tests importeur v2, dont 20 nouveaux pour ces corrections).
- Corpus intact : controle SHA-256 des 100 fichiers `phase0-*-corpus.md`, 0 modification. Seuls l'importeur et la base ont change.
- 0 question sans point 8 (decision D6 confirmee en base).
- Articles BO orphelins : 0 (433 supprimes en fin d'import, voir section 2.4).
- 0 tiret cadratin dans le code et les fichiers livres.

## 2. Ce qui a change dans l'importeur (6 corrections finales)

Ces corrections s'ajoutent au travail v2 (marqueur « art. », cles DOC et CGI, « du dahir » et « du decret », accents, reset sur code non mappe, hors plage, marquage abroge, decisions CPC, code apres numero d'article).

### 2.1 Sigles CPC, CPP et CP reconnus

Le sigle nu en capitales est reconnu comme mention de code, avant ou apres le numero d'article, avec ou sans preposition : « CPC, art. 149 », « (art. 149 CPC) », « art. 89 CPC », « CPP, art. 5 », « CP, art. 480 ». Resolutions : CPC selon la decision par question (voir section 5), CPP vers la loi 22-01, CP vers le dahir 1-59-413. Le sigle « CPP » vise toujours le code marocain dans ce corpus ; le code algerien est toujours ecrit en toutes lettres (entree non mappee, reset de la loi courante).

Effet mesure : police Q15 et Q32, qui n'avaient aucun article lie en v2, lient maintenant les art. 141, 147 et 148 du CPP (loi 22-01). Les 8 occurrences du sigle nu « CPC » dans les points 2 sont maintenant resolues par decision.

### 2.2 « et suivants » accepte entre les numeros et le code

« art. 37 et suivants du Code de procedure civile » (immobilier Q19, vefa Q38 et Q52) et « art. 37 et suivant du Code du travail » sont maintenant resolus : le reste commencait par « suivants du... » car le « et » est deja consomme par l'analyse des numeros. Les 3 questions sont maintenant liees a l'ancien CPC (dahir 1-74-447, art. 37) par leur decision.

### 2.3 « Constitution » nue reconnue

« Constitution, art. 120 », « Constitution 2011, art. 29 » et « Constitution de 2011, art. 29 » lient maintenant vers la Constitution 2011. La minuscule ne compte pas (« constitution de partie civile », « constitution du dossier » ne declenchent rien). La forme avec annee prime quand elle est presente, un seul evenement.

Effet mesure : 199 articles « Constitution 2011 » en base, 464 questions liees. Exemple corrige : professions-justice Q57, dont les « Constitution, art. 118/119/120 » etaient lies a tort au CPP (art. 120) en v2, sont maintenant lies a la Constitution 2011.

### 2.4 Nettoyage des ArticleBO orphelins en fin d'import

Les lignes ArticleBO sans aucune question liee (creees par un import anterieur puis deliees, par exemple des articles hors plage) sont supprimees en fin d'import reel, avec un compteur dans les stats, le rapport Markdown et la sortie console. Le dry-run ne supprime rien. Ce reimport : 433 supprimes (248 preexistants + 185 delies par la re-attribution de ce reimport, par exemple d'anciens liens DOC remplaces par le dahir 1-74-447). Total ArticleBO apres nettoyage : 13 199, tous lies a au moins une question.

### 2.5 cpc_decisions.json, question 57 : deja conforme

La correction prevue (references de professions-justice Q57) n'a pas eu besoin d'etre appliquee : le fichier contient deja `"references": []` et le motif correct (« Le point 2 nomme explicitement la loi 58-25 comme nouveau Code de procedure civile, en vigueur le 23 aout 2026 »). L'erreur etait seulement dans le compte rendu en prose de l'agent CPC, qui attribuait a Q57 les art. 643 et 644. Ces references appartiennent en realite a professions-reglementees Q108, ou elles sont presentes dans le point 2 et liees a la loi 58-25 (verifie en base).

### 2.6 Rappel : ce que l'importeur ne fait pas

L'importeur ne fait que lier, jamais reecrire le texte du corpus. Seul le point 2 (extraits exacts) est lu pour les references. Les citations d'articles dans les autres points (explication, etapes, avertissement) ne sont pas liees, par construction.

## 3. Comptes avant et apres

| Etape | Liees | Sans article | ArticleBO total | Orphelins |
|---|---|---|---|---|
| 2e reimport, 18 nov. 10h23 | 3 299 | 6 915 | non releve | non releve |
| Import v2, 18 nov. fin de matinee | 8 825 | 1 389 | 13 556 | 248 |
| Import v2 final (ce rapport) | 8 872 | 1 342 | 13 199 | 0 |

Details du reimport final : 100 fichiers lus, 100 domaines, 10 214 questions (0 creees, 10 214 mises a jour), 76 articles BO crees, 37 990 deja presents, 13 199 references loi + article distinctes trouvees dans les points 2, 186 blocs doctrine non importes, 0 tiret cadratin, 221 demi-cadratins (contenu importe, non modifies).

## 4. Ecarts restants, par categorie

| Categorie | Dry-run v2 | Final | Commentaire |
|---|---|---|---|
| article sans loi identifiable | 1 937 | 1 710 | numeros cites sans aucune loi ni code identifiable sur la ligne (ex. « art. 1 » seul) ; -227 grace aux sigles et a la Constitution nue |
| bloc sans les 8 points (non importe) | 186 | 186 | doctrine en prose, decision D4 : laissee hors corpus |
| code nomme sans numero de loi | 124 | 124 | codes exclus de la table D3 (commerce maritime, civil, electoral, deontologie medicale, investissements agricoles, devoirs professionnels) |
| article hors plage, non lie | 74 | 73 | dont les 18 numeros des 9 questions hors plage (section 7) |
| CPC ambigu, en attente avocat | 11 | 11 | 11 evenements d'article sur les 5 questions ambigues |
| point duplique (premiere occurrence gardee) | 8 | 8 | |
| question sans point 7 | 5 | 5 | |
| date de constitution illisible | 5 | 5 | 5 fichiers sans date lisible, 590 questions sans date de verification (decision D6) |

Les 1 342 questions sans article se repartissent entre ces categories. Le plafond de 8 804 etait calcule sur les ecarts du dry-run v2 ; les corrections finales ont recupere 47 questions supplementaires, dont police Q15/Q32 (CPP) et les 7 questions CPC (immobilier 19, sarl 41/50/51/52, vefa 38/52).

## 5. Les 42 decisions CPC, une par une

Regle : « 41-90 » (ancien code) lie vers le dahir 1-74-447, jamais vers la loi 41-90 (loi sur les tribunaux administratifs, dahir 1-91-225). « 58-25 » lie vers la loi 58-25. « ambigu » ne lie rien, la question va a l'avocat.

### 5.1 Ancien code, 35 questions

| Domaine | Numero | References citees dans le point 2 |
|---|---|---|
| administratif | 15 | art. 428, art. 448 |
| credit-banque | 34 | art. 488 |
| droit-international-prive | 29 | art. 430, art. 431, art. 432 |
| energie-solaire | 53 | art. 33 |
| etat-civil | 8 | art. 217 |
| famille | 14 | art. 430, art. 431, art. 432 |
| immobilier | 19 | art. 37 |
| personnes-agees | 10 | art. 20 |
| prestations-sociales-cnss | 87 | art. 273, art. 285 |
| prestations-sociales-cnss | 88 | art. 273 |
| retraite | 88 | art. 327-55, art. 327-65, art. 327-66, art. 327-69 |
| sarl | 41 | art. 149 |
| sarl | 50 | art. 92 |
| sarl | 51 | art. 89, art. 93, art. 94, art. 95 |
| sarl | 52 | art. 149 |
| tribunal | 6 | art. 37, art. 38, art. 39 |
| tribunal | 7 | art. 39 |
| tribunal | 17 | art. 6, art. 10 |
| tribunal | 19 | art. 59, art. 66, art. 71, art. 83, art. 84 |
| tribunal | 28 | art. 71, art. 77, art. 84 |
| tribunal | 29 | art. 59, art. 66 |
| tribunal | 77 | art. 130 |
| tribunal | 78 | art. 147 |
| tribunal | 79 | art. 134 |
| tribunal | 80 | art. 134, art. 136 |
| tribunal | 81 | art. 130 |
| tribunal | 83 | art. 411, art. 510 |
| tribunal | 84 | art. 448 |
| tribunal | 86 | art. 448 |
| tribunal | 87 | art. 448 |
| tribunal | 89 | art. 411, art. 510 |
| vefa | 38 | art. 37 |
| vefa | 52 | art. 37 |
| victimes | 38 | art. 55 |
| victimes | 41 | art. 429, art. 437 |

### 5.2 Nouveau code, 2 questions

| Domaine | Numero | References citees dans le point 2 |
|---|---|---|
| professions-justice | 57 | aucune (le point 2 nomme explicitement la loi 58-25, en vigueur le 23 aout 2026, sans citer de numero d'article CPC) |
| professions-reglementees | 108 | art. 643, art. 644 |

### 5.3 Ambigues, 5 questions (liste avocat)

| Domaine | Numero | Motif |
|---|---|---|
| justice-mineurs | 98 | renvoi generique, sans numero d'article |
| mediation-arbitrage | 44 | renvoi generique, sans numero d'article |
| procedure-penale | 95 | renvoi generique, sans numero d'article |
| professions-justice | 10 | renvoi generique, sans numero d'article |
| recouvrement | 92 | renvoi generique, sans numero d'article |

Ces 5 questions sont dans `~/workspace/mizane/liste-avocat-importeur.md`. Aucun lien CPC n'est cree pour elles (verifie en base : justice-mineurs Q98 n'a aucun lien vers 1-74-447, 58-25 ou 41-90).

### 5.4 Verification en base des 8 decisions manquantes en v2

Toutes les 8 sont maintenant appliquees : immobilier Q19 (1-74-447 art. 37), sarl Q41 (art. 149), sarl Q50 (art. 92 et 98), sarl Q51 (art. 89 ; DOC 426 dans le meme point 2), sarl Q52 (art. 149), vefa Q38 et Q52 (art. 37). Administratif Q15 : art. 428 et 448 lies a 1-74-447 (le sigle CPC a resolu ce que la v2 liait a « 41-90 » tel qu'ecrit). Tribunal Q6 : lie a la fois a 1-74-447 (art. 37, 38, 39) et a 58-25 (art. 37 a 39, 81 a 89), les deux sont legitimes car le point 2 cite les anciens articles et donne les correspondances 58-25 explicites.

Precision sur sarl Q51 : les references 93, 94 et 95 sont citees au point 4 (etapes), pas au point 2. L'importeur ne lit que le point 2, donc elles ne sont pas liees, par construction. Les plages avec trait d'union dans un point 2 (« art. 93-95 ») sont stockees comme un seul numero d'article (« 93-95 »), meme regle que les articles a suffixe (ex. DOC art. 429-1).

## 6. Les 93 references DOC dites « abrogees »

Conclusion confirmee : **aucune des 93 references n'est un article abroge**. La liste `abroges` est vide dans `corpus/data/doc_abroges.json`, la plateforme ne marque donc RIEN « abroge » (0 ArticleBO avec le statut abroge en base). Cause : l'extracteur de la preparation D3 prenait le numero de note de bas de page pour le numero d'article (titres arabes « الفصل [note] [numero] »).

Detail : 82 vraies citations DOC a confirmer en vigueur par l'avocat, 11 artefacts (7 fantomes « art. 5 » : 5 fois « art. 388, 5 degre » en energie-solaire Q54, 1 fois en eau Q20, 1 fois « art. 111, 3e a 5e alineas » en credit-banque Q28 ; 4 erreurs d'attribution : Code de commerce art. 5 en auto-entrepreneur Q65, Code de commerce 425-426 en commercial Q21, CPP art. 5 en victimes Q89). Les 93 references (27 numeros distincts, 18 domaines) sont listees une par une dans `~/workspace/mizane/liste-avocat-importeur.md` (section 2). L'API expose le champ statut sur l'article lie (test `TestApiStatut` : statut « abroge » rendu quand la liste n'est pas vide) ; les gabarits HTML n'affichent pas encore ce statut, a faire quand la liste contiendra un vrai abroge.

## 7. Les 9 questions hors plage (non liees, correction Semaine 2)

Les 18 numeros sont confirmes hors plage pour la loi attribuee, mais aucun ne demande un changement de numero : ce sont des erreurs d'attribution vers la mauvaise loi. Ils ne sont PAS lies (verifie en base pour chaque question). Detail complet, fichier et ligne, dans `~/workspace/mizane/hors-plage-a-corriger-semaine2.md`.

| Question | Numeros hors plage | Vraie loi |
|---|---|---|
| famille Q21 | Moudawana 481 | Code penal |
| justice-mineurs Q71 | Moudawana 479 a 482 | Code penal |
| penal Q10 | Moudawana 534 | Code penal (titre « art. 534 CP ») |
| personnes-agees Q29 | Moudawana 479, 480 | Code penal |
| police Q15 et Q32 | CPP 1959 | 1959 est l'annee de l'ancien code, pas un article |
| procedure-civile Q27 | habous 204, 217, 221 | CPC, loi 58-25 |
| tribunal Q101 | Code penal art. 0 | artefact des espaces de milliers (« 1 000 », « 2 000 »), corriger le parseur |
| violences Q91 | Moudawana 429-1 | Code penal, loi 103-13 |

## 8. Limites connues restantes

1. Administratif Q15, art. 8, 23 et 49 : lies a la loi 58-25 au lieu de l'ancien code, car la parenthese « (abrogee par la loi 58-25... » precede les numeros et fixe la loi courante. Corriger demanderait de distinguer une mention d'abrogation d'une vraie citation, heuristique non tentee ici (risque de regression sur les autres questions).
2. Citations explicites ecrites « article N de la loi n° 41-90 » : liees a « 41-90 » telles qu'ecrites (66 paires dans le corpus). C'est a l'avocat de trancher si elles visent en fait l'ancien CPC (dahir 1-74-447). La loi 41-90 n'a pas de maximum d'articles connu, donc pas de controle hors plage pour elle.
3. Tribunal Q101 : le developpement des plages (jusqu'a 200) transforme une plage en environ 196 articles lies. Preexistant, non change.
4. Gabarits HTML (`question.html`, `recherche.html`) : le statut « abroge » n'est pas encore affiche, le JSON l'expose deja. Sans objet tant que la liste des abroges est vide.
5. « Constitution de partie civile » en debut de phrase (majuscule) serait reconnue a tort comme la Constitution 2011. Aucune occurrence relevee dans le corpus (les 2 occurrences sont en minuscules), risque documente.
6. Les 90 references DOC en conflit (liees a tort a une autre loi par l'importeur v1) et les 32 occurrences supplementaires hors perimetre signalees par l'agent DOC ne sont pas traitees ici : elles relevent de la Semaine 2.

## 9. Verifications effectuees

- Suite complete : 441 tests, 0 echec (88 s), dont 64 tests importeur v2 (44 v2 + 20 nouveaux : 9 sigles CPC/CPP/CP, 4 « et suivants », 5 Constitution nue, 2 orphelins).
- Reimport reel : 100 fichiers, 10 214 questions, 8 872 liees, 0 sans point 8, 186 blocs doctrine, 0 tiret cadratin, 221 demi-cadratins.
- Corpus intact : SHA-256 des 100 fichiers verifie avant et apres le reimport, 0 modification. Le corpus est aussi identique a l'empreinte prise avant le travail v2.
- Verifications en base, question par question : les 8 decisions CPC manquantes (section 5.4), les 5 ambigues (aucun lien CPC), professions-justice Q57 (Constitution 2011 art. 118, 119, 120 ; aucun lien CPC), professions-reglementees Q108 (58-25 art. 643, 644), les 9 questions hors plage (aucun des 18 numeros lie), police Q15 (CPP art. 141, 147, 148 lies), statut abroge (0), orphelins (0).
- 0 tiret cadratin dans `importer_corpus.py`, `test_import_v2.py`, ce rapport, `RAPPORT-IMPORT-CORPUS.md`, `liste-avocat-importeur.md` et `hors-plage-a-corriger-semaine2.md` (grep).

## 10. Fichiers livres

- `~/workspace/mizane/plateforme/corpus/management/commands/importer_corpus.py` (importeur mis a jour : sigles CPC/CPP/CP, « et suivants », Constitution nue, nettoyage orphelins)
- `~/workspace/mizane/plateforme/corpus/tests/test_import_v2.py` (64 tests, dont 20 nouveaux)
- `~/workspace/mizane/plateforme/corpus/data/cpc_decisions.json` (42 decisions, inchange : Q57 deja conforme)
- `~/workspace/mizane/plateforme/corpus/data/doc_abroges.json` (93 references, `abroges` vide)
- `~/workspace/mizane/plateforme/RAPPORT-IMPORTEUR-V2.md` (ce rapport)
- `~/workspace/mizane/plateforme/RAPPORT-IMPORT-CORPUS.md` (regenere par le reimport)
- `~/workspace/mizane/liste-avocat-importeur.md` (5 CPC ambigues + 93 references DOC)
- `~/workspace/mizane/hors-plage-a-corriger-semaine2.md` (9 questions, 18 numeros)
- `~/workspace/mizane/plateforme/JOURNAL-DECISIONS.md` (entree ajoutee, voir decision 14)
