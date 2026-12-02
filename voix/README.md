# Application voix (F2, lot 2)

Saisie vocale en darija et en francais, lecture vocale des
reponses en darija. La reponse passe toujours par le moteur
deterministe (`moteur/services.py`), en 8 points, avec
l'avertissement permanent. Aucune IA generative a l'execution,
aucun contenu juridique code en dur : tout vient du corpus.

## Pages et endpoints

| Route | Methode | Role |
|---|---|---|
| `/voix/` | GET | Page de saisie vocale (dictee, correction, reponse, lecture) |
| `/voix/repondre/` | POST JSON | Reponse du moteur sur le texte corrige |
| `/voix/lecture/<question_id>/` | GET | Texte darija en ecriture arabe pret pour la synthese, voix configuree, etat de disponibilite |

### POST /voix/repondre/

Corps JSON :

```json
{
  "texte_corrige": "Question de test sur le bail de test",
  "langue": "fr",
  "transcription_brute": "une phrase dictee avec des erreurs"
}
```

- Seul `texte_corrige` sert a la reponse. `transcription_brute`
  est acceptee pour tracer ce qui a ete dicte, mais elle est
  ignoree : un appel sans `texte_corrige` est refuse (400), meme
  si une transcription est fournie.
- La reponse est celle du moteur : `statut` (`reponse`,
  `liste_proches` ou `je_ne_sais_pas`), `points` (les 8 points),
  `avertissement`, `sources`, `questions_proches`, `score`,
  plus `source_reponse` (toujours `"texte_corrige"`) et
  `transcription_brute_ignoree` (vrai si le champ etait present).
- Lecture publique sans compte ; un appelant connecte voit sa
  question tracee dans son propre historique.

Exemple avec curl (serveur de developpement lance) :

```bash
curl -s -X POST http://127.0.0.1:8000/voix/repondre/ \
  -H "Content-Type: application/json" \
  -d '{"texte_corrige": "CDI ou CDD : quelle difference, et dans quels cas le CDD est-il autorise ?", "langue": "fr"}'
```

### GET /voix/lecture/<question_id>/

Renvoie, pour une question verifiee du corpus :

- `langue` : `"dar"`.
- `voix` : identifiant (`ar-MA-JamalNeural`), nom (`Jamal`),
  `defaut` (vrai), locale (`ar-MA`), langue de synthese
  (`ar`), date et auteur du choix (Moulay, choix du 18 novembre
  2026), et `voix_disponibles` (Jamal par defaut, Mouna en
  option). Le choix se fait par le parametre `?voix=mouna` sur
  l'endpoint (sans parametre : Jamal) ; une voix inconnue est
  refusee (400) avec un message clair qui liste les voix
  disponibles.
- `points` : pour chaque point, `texte_arabe` (texte darija en
  ecriture arabe quand il existe, sinon texte arabe standard),
  `source` (`dar`, `ar` ou `null`), `pret` (vrai si un texte
  existe), `passages` (liste des passages vocaux du point, dans
  l'ordre ; un seul passage sauf pour les textes longs du point
  1, decoupes aux frontieres de phrases).
- `lecture_continue` : contrat de la lecture par chapitres du
  point 1 (decision de Moulay le 18 novembre 2026, apres
  l'etude Mayer, principe de segmentation). Mode
  `continue_automatique` avec les chapitres dans l'ordre quand
  le point 1 est pret, mode `indisponible` sinon.
  `nombre_passages` et `chapitres` (pour chaque chapitre :
  `index`, `longueur` en caracteres, `texte`). Le mode ne
  depend que du contenu (point 1 pret), pas du fournisseur :
  `disponible` reste l'indicateur qui exige en plus un
  fournisseur branche. Le frontal enchaine les chapitres
  automatiquement (fin de passage suivant), et l'utilisateur
  peut mettre en pause, revenir a un chapitre precis et
  reecouter un seul passage.
- `fournisseur`, `fournisseur_disponible`, `texte_pret`,
  `point1_pret`, `point1_passages`, `disponible`, et `message` :
  quand la lecture n'est pas disponible, le message explique
  clairement ce qui manque.
- `texte_pret` indique si les 8 points ont un texte en ecriture
  arabe. `disponible` indique si la lecture peut avoir lieu :
  fournisseur branche ET point 1 pret. La lecture vocale F2 lit
  le point 1, l'explication simple : exiger les 8 points rendrait
  les traductions du point 1 inutilisables tant que les points 2
  a 8 ne sont pas traduits.
- Aucun audio n'est produit par cet endpoint.

## Voix de lecture darija

Fournisseur choisi par Moulay le 18 novembre 2026 : Azure AI
Speech. Voix par defaut : Jamal (``ar-MA-JamalNeural``,
masculin, locale ``ar-MA``), choisie par Moulay ("Ka nekhtar
Jamal"). Voix en option : Mouna (``ar-MA-MounaNeural``,
feminin, meme locale). Les deux noms ont le chiffre 1 en
numerologie pythagoricienne (leadership, premier, pionnier) :
Mouna 19 -> 1, Jamal 10 -> 1. Le fournisseur est BRANCHE
depuis le 18 novembre 2026 (decision 18) : la synthese passe
par l'API REST Azure AI Speech (region France Central, palier
F0), via le connecteur ``custom.azure-ai-speech`` (cle dans le
Secure Vault, jamais dans le code). Le test d'ecoute par
Moulay reste a faire : la synthese reelle n'a pas encore
abouti, la cle enregistree est rejetee par Azure (401) et une
reconnexion est en attente (voir le rapport
``RAPPORT-AZURE-BRANCHEMENT-JAMAL.md``).

Avant ce choix, la voix des echantillons audio etait Helio
(variante A, ecriture arabe), apres un test d'ecoute de trois
variantes (rapport `~/workspace/mizane/test-tts-darija-
rapport.md`). Helio etait la voix de l'outil d'echantillon,
pas une voix Azure : elle est remplacee par Jamal pour la
plateforme. Les anciens rapports (Lot 2, integration,
decoupage) parlent encore de Helio : c'est l'historique, ils
ne sont pas reecrits. Texte de reference du test d'ecoute
Helio (fiche SOS 1, garde a vue) :

> السلام، أنا مواطن مغربي كنحترم القانون. عافاك، من حقي نعرف سبب هاد الاستجواب، وإلا كانت شي حراسة نظرية، من حقي نتصل بالعائلة ديالي وبالمحامي ديالي.

## Interface fournisseur TTS (`voix/tts.py`)

Le fournisseur Azure est branche (decision 18) : la synthese
reelle passe par le programme auxiliaire du connecteur
``custom.azure-ai-speech/bin/synthetiser.py`` (API REST Azure,
region France Central, palier F0). L'interface est la
suivante :

- `FournisseurTTS` (classe abstraite) : `disponible()`,
  `preparer(texte_arabe)` (construit la demande de synthese :
  texte, voix, langue, variante, sans appel reseau),
  `synthetiser(texte_arabe)` (a implementer par le fournisseur
  reel : renvoie l'audio ou son adresse).
- `FournisseurTTSNonBranche` (par defaut quand le nom est
  inconnu) : `disponible()` renvoie Faux, toute demande leve
  `FournisseurTTSIndisponible` avec un message clair.
- `FournisseurTTSAzure` (nom `azure`, par defaut) : le
  fournisseur Azure AI Speech, choisi par Moulay le 18 novembre
  2026. BRANCHE : `disponible()` est vrai quand un identifiant
  peut etre obtenu aupres du Secure Vault (connexion
  ``custom.azure-ai-speech``) ; `synthetiser()` appelle l'API
  REST Azure par le programme auxiliaire du connecteur (texte
  par l'entree standard, octets MP3 en retour) et leve
  `FournisseurTTSIndisponible` avec un message clair en cas
  d'echec, jamais de voix inventee, jamais de repli silencieux.
  La cle ne passe jamais par ce module.
- `resoudre_voix(demandee)` : voix par defaut Jamal sans
  demande ; accepte le nom court (`jamal`, `mouna`) ou
  l'identifiant complet ; une voix inconnue leve ValueError
  avec un message clair qui liste les voix disponibles.
- `voix_disponibles()` : liste ordonnee (Jamal par defaut,
  Mouna en option).
- `FOURNISSEURS_TTS` : registre nom vers classe. `fournisseur_tts()`
  choisit le fournisseur par le reglage `MIZANE_TTS_FOURNISSEUR`.

Branchement (fait le 18 novembre 2026, decision 18) :

1. `disponible()` et `synthetiser()` implementes dans
   `FournisseurTTSAzure`, avec les appels au fournisseur reel
   (programme auxiliaire du connecteur) et la gestion de ses
   erreurs.
2. `MIZANE_TTS_FOURNISSEUR` vaut `azure` par defaut, et
   `MIZANE_TTS_VOIX_DARIJA` choisit la voix par defaut. La cle
   du fournisseur vit dans la connexion ``custom.azure-ai-speech``
   (Secure Vault), jamais dans le code ni dans une variable
   d'environnement.
3. Verifier la qualite par un test d'ecoute avec Moulay avant de
   mettre la lecture en service : si la qualite est insuffisante,
   la lecture reste desactivee avec un message clair.

Reglages lus (avec leurs defauts, quand ils sont absents des
parametres) : `MIZANE_TTS_FOURNISSEUR` (`azure`),
`MIZANE_TTS_VOIX_DARIJA` (`ar-MA-JamalNeural`),
`MIZANE_TTS_VARIANTE_DARIJA` (None : les voix Azure n'ont pas
de variante), `MIZANE_TTS_LANGUE_DARIJA` (`ar`). Aucune
modification de `config/settings_*.py` n'a ete necessaire pour
ce lot.

## Limites honnetes, affichees dans l'interface

- La reconnaissance vocale darija est faible. La transcription
  affichee peut contenir des erreurs : l'utilisateur la voit, la
  verifie et la corrige avant d'envoyer. La reponse est calculee
  sur le texte corrige, jamais sur la transcription brute.
- La voix n'est ni enregistree ni conservee par Mizane. La
  reconnaissance se fait dans le navigateur (API de
  reconnaissance vocale du navigateur, langue `ar-MA` pour la
  darija, `fr-FR` pour le francais). Si le navigateur ne propose
  pas la reconnaissance vocale, la page l'indique et le clavier
  reste utilisable.
- La lecture vocale en darija est livree parce que Moulay a
  valide la voix A en test d'ecoute. Elle reste indisponible
  avec un message clair tant que l'identifiant Azure est
  indisponible ou que la traduction darija du point 1 en
  ecriture arabe n'a pas ete fournie pour la question. La
  synthese reelle (voix Jamal) n'a pas encore abouti : la cle
  enregistree est rejetee par Azure (401), une reconnexion est
  en attente, et le test d'ecoute par Moulay reste a faire.
- Ce module ne transcrit aucune note vocale deposee : la Boite a
  Idees n'est pas concernee ici, et aucune promesse de
  transcription du darija n'est faite nulle part dans ce module.

## Traductions darija (points 1 a 8, vagues 1 et 2, 18 novembre 2026)

Style valide par Moulay le 18 novembre 2026, ecriture arabe.
Sources : `~/workspace/mizane/traductions-darija-100-premieres.json`
(100 premieres, point 1),
`~/workspace/mizane/traductions-darija-vague2-part1.json` et
`traductions-darija-vague2-part2.json` (500 suivantes, point 1,
n=101 a 600),
`~/workspace/mizane/traductions-darija-100-points2-8.json`
(points 2 a 8 des 100 premieres). Rapports :
`~/workspace/mizane/RAPPORT-TRADUCTIONS-VAGUE2.md` et
`~/workspace/mizane/RAPPORT-INTEGRATION-TRADUCTIONS-VAGUE2.md`.

- Modele `voix.TraductionDarija` (une ligne par question, liee
  par OneToOne a `corpus.QuestionVerifiee`) : texte darija du
  point 1, liste des passages vocaux, numero dans le lot,
  disponible, raison d'indisponibilite, note de traduction, et
  champ `points_darija` (liste d'objets {point, darija,
  passages} pour les points 2 a 8). Les traductions ne sont
  PAS stockees dans `QuestionVerifiee.points["1"]["dar"]` :
  l'importeur du corpus (`corpus/management/commands/
  importer_corpus.py`, ligne 1142) fait
  `update_or_create(defaults={"points": points, ...})` et ECRASE
  `points` a chaque reimport. Le modele separe survit aux
  reimports.
- Commandes (idempotentes, ne touchent ni aux fichiers corpus
  ni aux points francais en base) :
  `charger_traductions_darija` (point 1, `--fichier` pour
  choisir le lot) et `charger_points_darija` (points 2 a 8).
  Correspondance par domaine normalise (minuscules, accents
  supprimes) vers `Domaine.slug` et numero extrait de `id`
  (`Q(\d+)$`) ; toute correspondance manquante est une erreur
  listee, jamais devinee.
- Decoupage (`voix/decoupage.py`, `decouper_passages`, maximum
  800 caracteres) : aux frontieres de phrases, sans rien enlever,
  une phrase seule plus longue que le maximum reste entiere.
  Tout texte de plus de 800 caracteres est decoupe. Point 1 :
  100 premieres, 27 textes longs, 137 passages ; 500 suivantes,
  589 passages. Total point 1 : 726 passages. Points 2 a 8 :
  700 points traduits, 681 passages (le point 8, libelles et
  liens, a une traduction mais pas de texte vocal).
- Lecture continue : les passages du point 1 s'enchainent
  automatiquement, comme les chapitres d'un livre audio
  (contrat `lecture_continue` de l'endpoint, gabarit
  `voix/saisie.html`). L'utilisateur peut mettre en pause,
  revenir a un chapitre precis et reecouter un seul passage. La
  lecture dans le gabarit est un apercu avec la voix du
  navigateur (API SpeechSynthesis de l'appareil), clairement
  etiquete comme apercu : ce n'est pas la voix Jamal choisie,
  qui sera utilisee quand le fournisseur reel sera branche. Si
  le navigateur ne propose pas de lecture audio en arabe, le
  texte reste affiche a l'ecran.
- n=75 (MRE Q89) : le point 1 ne donnait aucune reponse de fond
  (il reformulait seulement la question). La reponse de fond a
  ete ecrite et validee par Moulay le 18 novembre 2026 (Code de
  la nationalite, dahir 1-58-250, arts. 19 a 22 ; fichier
  `~/workspace/mizane/q89-reponse-de-fond.md`, champ
  `reponse_fond_fr` dans le JSON) : la ligne est desormais
  disponible, avec 3 passages vocaux.
- n=19 (Travail Q20, « 54 jours ») : le chiffre est CONFIRME
  par le dahir 1-72-184, art. 37 (verification du 18 novembre
  2026). La mention « À VÉRIFIER auprès de la CNSS » a ete
  retiree du point 1 francais (JSON, .md, corpus) et de la
  traduction darija, qui cite desormais le dahir. Le reimport
  du corpus pour cette question est en attente (agent Semaine
  2 en cours au moment de la correction).
- n=34 (Famille Q25, idda, aucune duree inventee) : texte
  conserve tel quel, avec sa reserve.
- Regle de choix du texte (`voix/tts.py`,
  `texte_lecture_point`) : point 1, d'abord la `TraductionDarija`
  disponible, sinon la regle existante du corpus (`dar` puis
  `ar`). Points 2 a 8 : d'abord le champ `points_darija` du
  modele separe, sinon la regle existante du corpus.

## Etat actuel (18 novembre 2026, apres l'integration vague 2)

- Corpus : 0 point sur 10 214 traduit en darija ou en arabe
  (verifie en base). L'endpoint de lecture renvoie donc, pour
  chaque point sans traduction darija, `texte_arabe: null` et
  `pret: false`, avec le message d'indisponibilite. La lecture
  devient disponible quand les traductions darija en ecriture
  arabe sont fournies (modele separe) ET quand un fournisseur
  est branche.
- Traductions darija du point 1 : 600 chargees (100 premieres
  + 500 vague 2, n=101 a 600), 600 disponibles, 726 passages
  vocaux au total. Points 2 a 8 : 700 points traduits (100
  premieres), 681 passages. Pour les 100 premieres questions,
  `texte_pret` est vrai (les 8 points ont un texte darija) ;
  pour les 500 suivantes, seul le point 1 est traduit pour
  l'instant.
- Fournisseur : `azure` par defaut, BRANCHE depuis le 18
  novembre 2026 (decision 18), via le connecteur
  `custom.azure-ai-speech` (cle dans le Secure Vault). La
  synthese fonctionne : serie audio v4, voix Jamal, 134 fichiers
  pour les 100 premieres traductions (1 h 56 min), plus 1 274
  fichiers pour la vague 2 (13 h 11 min, 724,19 Mo), generes
  le 18 novembre 2026
  (`~/workspace/your_files/audios-darija-v4/`, pilote
  `~/workspace/mizane/outils-generer-audios.py`). La lecture est
  `disponible: true` quand l'identifiant est joignable et que
  le point 1 est pret.

## Tests

```bash
.venv/bin/python manage.py test voix
```

Tests : page de saisie et limites visibles, reponse sur texte
corrige, critere 4.2-2 (transcription volontairement fausse,
corrigee, reponse correcte), transcription seule refusee, texte
vide refuse, je ne sais pas, endpoint de lecture (voix, etat,
points), interface fournisseur (Azure branche, faux
fournisseur interchangeable, regle de choix du texte),
branchement Azure (SSML, appel HTTP simule, fournisseur Django
avec programme auxiliaire simule), libelles
(0 tiret cadratin, 0 tiret demi-cadratin, 0 mention interdite).
