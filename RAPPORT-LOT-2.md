# Rapport Lot 2 : Parcours citoyen (F1, F2, F3, F4, F10, calculateurs, GPS tribunal, coffre-fort, mode MRE)

Projet : ~/workspace/mizane/plateforme/ (Django 5.1.15 LTS, Python 3.12, PostgreSQL en production via DATABASE_URL, SQLite en dev local).
Date : 18 novembre 2026. Coordinateur : agent Lot 2 (7 sous-agents : 6 modules + application des décisions 7 à 10).
État : livré et vérifié par le coordinateur. Suite complète : **377 tests, 0 échec** (95 Lot 1 + 282 Lot 2). `manage.py check` : 0 problème. 0 tiret cadratin dans les sources du lot (vérifié par grep).

## Lancement

```bash
cd ~/workspace/mizane/plateforme
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
.venv/bin/python manage.py test
```

Point de santé : `GET /sante/` répond `{"statut": "ok", "produit": "mizane"}`.

## 1. F1 Recherche + mode hors ligne (application `recherche/`)

Ce qui est construit :
- Page et API de recherche en langage naturel (français, arabe, darija) : `GET /recherche/`, `POST /recherche/api/`, `GET /recherche/api/?question=...`, `GET /recherche/questions/<id>/`. Réponse en 8 points via le moteur déterministe du Lot 1, jamais de réponse inventée.
- Normalisation corrigée dans `moteur/services.py` (seul fichier moteur touché, normalisation seulement) : filtrage des mots vides des deux côtés (question et intitulé), listes `MOTS_VIDES_FR` / `_AR` / `_DAR` (mots grammaticaux seulement). Vérifié sur le corpus réel : question exacte sans accents = réponse directe 1.0 (Travail Q1) ; phrase sans sens (« je ne sais pas », « je ne comprends pas du tout ») = « je ne sais pas ». Seuil gardé à 0,5. Table `SYNONYMES_DARIJA` laissée vide.
- Si aucune question ne correspond : « Je ne sais pas. » + domaines proches (similarité de mots avec les noms de domaines, limite 5, tri déterministe).
- Mode hors ligne : page `GET /recherche/mes-reponses/` (historique en base si connecté, 50 lignes en session sinon) + service worker minimal `GET /recherche/sw.js` (portée `/recherche/`, ne met en cache que les pages déjà visitées). Phrase exacte affichée : « Ce qui n'est pas téléchargé n'est pas disponible hors ligne. »
- Avertissement permanent sur chaque réponse, lu dans `settings.MIZANE_AVERTISSEMENT`. Textes d'interface en 4 langues (`recherche/textes.py`, darija en alphabet latin, repli français).
- Rapport détaillé : `RAPPORT-LOT-2-F1.md`.

Tests : 33 ajoutés (normalisation 9, domaines proches 7, vues 17). Vérifié en direct : page 200, CDI/CDD sans accents en 8 points, non-sens en « je ne sais pas », `sw.js` 200.

Décisions pour Moulay : seuil 0,5 à confirmer sur des questions réelles avant lancement ; listes de mots vides à valider (signaler tout mot de contenu retiré à tort) ; synonymes darija à fournir et valider un par un ; domaines proches limités aux noms de domaines (confirmer, ou demander une similarité avec le contenu des questions) ; textes d'interface arabe/darija à faire relire.

Manques constatés : **aucun titre du corpus ne contient « préavis »** : l'exemple du cahier (« mon propriétaire veut me sortir sans préavis ») donne honnêtement « je ne sais pas ». Manque de couverture du corpus, pas du moteur. Recherche darija limitée (pas de synonymes, presque pas de traductions darija des intitulés) ; recherche arabe limitée par les traductions d'intitulés absentes. Comportement SQLite (dev) contre PostgreSQL (prod) peut différer légèrement, comme au Lot 1.

## 2. F2 Voix (application `voix/`)

Ce qui est construit :
- Page de saisie vocale `GET /voix/` : dictée navigateur (`SpeechRecognition`, `ar-MA` darija / `fr-FR` français), transcription affichée dans un champ visible et modifiable avant envoi, repli affiché si le navigateur ne propose pas la reconnaissance vocale.
- `POST /voix/repondre/` (JSON `{texte_corrige, langue, transcription_brute?}`) : la réponse est calculée uniquement sur `texte_corrige` via le moteur déterministe (8 points, avertissement, sources). `transcription_brute` est ignorée (champ `transcription_brute_ignoree` dans la réponse). Sans `texte_corrige` : 400, même avec une transcription. Critère 4.2-2 testé (transcription volontairement fausse + texte corrigé = réponse correcte).
- `GET /voix/lecture/<question_id>/` : texte darija en écriture arabe prêt pour la synthèse (par point : `texte_arabe`, `source` dar/ar/null, `pret`), voix `{id: Helio, variante: A, langue_synthese: ar, choisie_le: 2026-11-18, choisie_par: Moulay, apres un test d'ecoute}`, état `disponible` et message clair en cas d'indisponibilité. Aucun audio produit ici.
- Interface fournisseur TTS interchangeable (`voix/tts.py`) : classe abstraite `FournisseurTTS`, registre `FOURNISSEURS_TTS`, fournisseur par défaut `FournisseurTTSNonBranche` (toute demande refusée avec un message clair), réglages `MIZANE_TTS_FOURNISSEUR` (défaut `non_branche`), `MIZANE_TTS_VOIX_DARIJA` = `Helio`, `MIZANE_TTS_VARIANTE_DARIJA` = `A`, `MIZANE_TTS_LANGUE_DARIJA` = `ar`. Règle de choix du texte : darija en écriture arabe d'abord, sinon arabe standard, sinon rien (jamais inventé). Aucune clé, aucun appel réseau. Documentation : `voix/README.md`.
- Limites honnêtes visibles avant toute dictée : reconnaissance darija faible, transcription aide seulement, réponse calculée sur le texte corrigé, voix non enregistrée ni conservée, clavier chemin principal, état du fournisseur. 0 mention de transcription automatique du darija (vérifié par grep).

Tests : 22 ajoutés (page et limites, réponse sur texte corrigé, critère 4.2-2, lecture, interface TTS, libellés). Vérifié en direct : `/voix/` 200, `POST /voix/repondre/` avec transcription fausse + texte corrigé = Travail Q1 en 8 points, `/voix/lecture/1/` 200 avec voix Helio / variante A, `disponible: false`, message clair.

Décisions pour Moulay : **0 point sur 10 214 traduit en darija ou en arabe dans le corpus** (toutes les clés `dar`/`ar` sont nulles, vérifié en base). La lecture vocale restera indisponible (avec message clair) tant que ces traductions en écriture arabe ne sont pas fournies. Qui les fournit, et avec quelle validation ? Fournisseur TTS réel : lequel est retenu, avec quel budget et quelle clé ? Le branchement demande une sous-classe + un réglage + un test d'écoute avec Moulay avant mise en service. Périmètre voix : questions seulement, ou aussi parcours guidé F3 (question ouverte de l'architecture, section 7.3) ?

Manques constatés : aucun audio produit aujourd'hui (fournisseur non branché + aucun texte darija en écriture arabe dans le corpus). État honnête livré, avec messages clairs, pas une dégradation silencieuse. La reconnaissance vocale dépend du navigateur (qualité et envoi audio régis par le navigateur, pas par Mizane) ; non testable en conditions réelles darija depuis cet environnement.

## 3. F3 Parcours + F10 Vérificateur + Comptes citoyens (application `parcours/`)

Ce qui est construit :
- Modèles (`parcours/models.py`, migration `0001_initial`) : `Parcours` (citoyen + question, étapes et pièces cochées par numéros d'ordre JSON, propriété `termine`, unicité par utilisateur et question), `Favori` (utilisateur + question, unicité), `VerificationF10` (utilisateur nul si sans compte + question + réponses ; `points_a_controler()` exclut les points contrôlés ou sans objet, un point sans réponse compte comme à contrôler).
- Service (`parcours/services.py`) : découpage déterministe des points 4 et 5 du corpus en éléments cochables, sans ajout ni reformulation (liste numérotée, puis phrases, puis ` ; `, sinon texte entier ; jamais de coupe après `art.`, `p.`, `etc.`). `contenu_parcours()` mappe : faits = point 1, délais = point 6 (où et quand), étapes = point 4, documents = point 5, puis réponse complète en 8 points via le moteur.
- URLs : F3 `/parcours/`, `/parcours/domaine/<slug>/`, `/parcours/question/<id>/`, `/parcours/<id>/cocher/` (POST, propriétaire seul) ; F10 `/parcours/verificateur/`, `/parcours/verificateur/question/<id>/`, `/parcours/verificateur/<id>/resultat/` ; comptes `/parcours/mon-historique/`, `/parcours/favoris/`, `/parcours/favoris/<id>/basculer/`, `/parcours/abonnement/`.
- 10 gabarits HTML. Avertissement permanent sur chaque écran (lit `settings.MIZANE_AVERTISSEMENT`, affiché tel quel). Libellé exact F10 sur chaque écran du vérificateur : « Le vérificateur ne donne ni pièce ni conclusion. » Abonnement : prix lus dans `settings.MIZANE_TARIFS` (149 DH par mois, 1 499 DH par an), règle « Tout le monde paie : pas d'accès gratuit, pas d'essai », aucun formulaire ni code de paiement (Lot 5). Lecture du parcours et du vérificateur sans compte (cases désactivées) ; cochage, historique et favoris exigent un compte, chaque citoyen ne voit que les siens. Admin Django enregistré pour les 3 modèles.

Tests : 40 ajoutés (`test_services.py` 13, `test_parcours.py` 11, `test_verificateur.py` 7, `test_comptes.py` 9). Vérifié en direct sur le corpus réel : surendettement Q65 donne 5 étapes et 4 pièces (9 cases), travail Q1 donne 2 et 2.

Décisions pour Moulay : le format 8 points n'a pas de point dédié aux délais : l'étape « Délais » affiche le point 6 (où et quand). Valider ce rattachement. Le texte d'avertissement stocké au Lot 1 est sans accents (« generale », « a un barreau marocain ») ; il est affiché tel quel. Faut-il le corriger avec accents dans la configuration ? Les cases cochées sont des numéros d'ordre : si le corpus est réimporté avec des textes modifiés, un numéro peut désigner un autre élément. Accepter, ou demander une clé stable par élément ? F10 sans compte : la vérification est enregistrée sans utilisateur (aucune donnée personnelle). Accepter, ou exiger un compte pour le vérificateur ?

Manques constatés : aucun pour F3, F10 et comptes citoyens tels que spécifiés. Hors périmètre Lot 2 (non fait) : paiements (Lot 5), reprise d'un parcours après modification du corpus (limite notée ci-dessus).

## 4. F4 Alertes de délais (application `alertes/`)

Ce qui est construit :
- Services déterministes (`alertes/services.py`) : `couleur_delai` (rouge < 48h, orange 48h à 7 jours, normal au-delà, « dépassé »), `reporter_au_premier_jour_ouvrable` (samedi, dimanche, jour férié fixe = premier jour ouvrable suivant, avec mention du report), `calculer_date_limite` / `resoudre_date_limite`. Une date limite saisie vaut pour la fin de la journée (23h59, Africa/Casablanca). Aucun délai légal codé en dur.
- Modèles réutilisés du Lot 1 sans modification : `dossiers.AlerteDelai`, `corpus.JourFerie`. Nouveau `DetailDelai` (type de délai en texte libre, date de départ, durée, date limite avant report, mention du report), migration `alertes/migrations/0001_initial.py`.
- Commande `manage.py charger_jours_feries --annee <année>` : charge exactement les 9 jours fériés fixes de la spec (1er janvier, 11 janvier, 1er mai, 30 juillet, 14 août, 20 août, 21 août, 6 novembre, 18 novembre), idempotente. Base dev alimentée : 9 jours en 2026, 9 en 2027, tous de type `fixe`.
- Fêtes religieuses jamais codées en dur : 0 date dans le code (vérifié par grep). L'interface affiche exactement : « Les fêtes religieuses dépendent du calendrier lunaire : dates a confirmer chaque année. »
- URLs : `GET /alertes/` (liste, couleurs calculées en direct, mentions de report), `GET/POST /alertes/nouveau/` (libellé, type libre, date limite OU date de départ + durée, dossier lié facultatif), `POST /alertes/<id>/traitee/` (propriétaire seulement), `GET/POST /alertes/calculer/` (JSON sans connexion ni enregistrement).
- Fenêtre orange tranchée par Moulay (décision 10, voir section 8) : rouge < 48h, orange 48h à 7 jours, aucun trou. L'ancien état « à confirmer » (pastille violette) est supprimé. Libellé du champ stocké aligné par le coordinateur : `dossiers/models.py` « Orange (48h a 7 jours) », migration `dossiers/migrations/0002_alter_alertedelai_niveau.py`.
- Rapport détaillé : `RAPPORT-LOT-2-F4.md`.

Tests : 45 ajoutés + 2 nets pour la décision 10 (`test_services.py`, `test_modeles.py`, `test_commande.py`, `test_vues.py`). Critères couverts : 4.3-2 (24h = rouge), 4.3-3 (5 jours et 7 jours = orange, 8 jours = normal, 48h exactement et 3 jours = orange), 4.3-4 (1er janv. 2026 = 2 janv., 1er janv. 2027 = lun. 4 janv., samedi = lundi, mention affichée), 4.3-5 (0 fête religieuse en dur, note exacte affichée).

Décisions pour Moulay : heures et canal d'envoi des rappels F4 (le module affiche les alertes mais n'envoie rien : aucun courriel, SMS ni tâche planifiée dans ce lot). À ne pas confondre avec les rappels F8 (24h/48h) ni les alertes de fin de pilote (jours 23, 27, 29). **Délais citoyens** : le modèle du Lot 1 ne lie une alerte qu'à un avocat, donc un citoyen ne peut pas enregistrer ses délais en base ; `/alertes/calculer/` permet le calcul sans enregistrement en attendant. Faut-il étendre le modèle ?

Manques constatés : aucun envoi de rappel dans ce lot ; le cockpit avocat (Lot 3) reprendra ces couleurs. Divergence résolue par la décision 10 (champ stocké et affichage alignés sur orange 48h à 7 jours).

## 5. Calculateurs (application `calculateurs/`)

Ce qui est construit :
- `calculateurs/services.py` (logique déterministe pure), `views.py` (3 écrans HTML + 3 endpoints JSON), `forms.py`, `urls.py`, gabarits `templates/calculateurs/`.
- URLs : `GET /calculateurs/`, `GET/POST /calculateurs/delais/`, `GET/POST /calculateurs/indemnite/`, `GET /calculateurs/api/delais/liste/`, `POST /calculateurs/api/delais/`, `POST /calculateurs/api/indemnite/`.
- Calculateur de délais, liste fermée de 4 délais exactement (critère 4.4-10 : aucun autre tant qu'aucun nouveau délai n'est vérifié au BO et ajouté par décision écrite) : mise en demeure 30 jours (Code pénal art. 481) = 17 décembre 2026 ; recours AG copropriété 2 mois (loi 18-00 art. 59 bis 11) = 17 janvier 2027 ; transporteur 1 an (DOC art. 389 point 4) = 17 novembre 2027 ; prescription réparation 5 ans (DOC art. 106) = 17 novembre 2031 (départ 2026-11-17). Samedi = lundi suivant, jour férié fixe = lendemain avec boucle (fériés consécutifs 20/21 août, lundi férié après samedi), mention de report affichée, « Délai dépassé le ... » visible, date vide = aucun résultat sans plantage, note fêtes religieuses affichée, aucune date religieuse en dur.
- Simulateur d'indemnité : salaire horaire = salaire mensuel x 12 / 2288 (soit divisé par 190,67) ; tranches art. 53 (96/144/192/240 h, fraction d'année = année entière) ; tous les critères I-2 à I-12 couverts (3 ans = 288 h ; 5 ans 1 mois = 624 h ; 4 mois = 0 DH art. 52 ; faute grave = 0 DH art. 61 ; délégué = majoration art. 58, total doublé ; abusif = 1,5 mois par an, plafond 36 mois : 12 mois / 72 000 DH à 8 ans, 36 mois / 216 000 DH à 30 ans ; cadre 6 ans = préavis 3 mois / 18 000 DH ; employé 6 mois = préavis 8 jours / 1 600 DH ; non-CDI = message exact « Ce barème vaut pour le CDI. Pour un autre contrat, consulte un avocat. » ; détail par tranche, total heures, formule, références, avertissements).
- Enregistrement dans `dossiers.Calcul` existant (sans modifier son modèle), seulement si connecté ET case `enregistrer` explicite ; sans compte, rien n'est stocké. Avertissement permanent sur chaque écran et chaque réponse JSON.
- Rapport détaillé : `RAPPORT-LOT-2-CALCULATEURS.md`.

Tests : 53 ajoutés, 0 échec, dont le cas de référence **28 699,30 DH** en test de non-régression (912 h, salaire horaire 31,47 DH). Vérifié en direct : POST délais 2026-11-17 = 2026-12-17, POST indemnité 6 000 DH / 8 ans = 28 699,30 DH.

Décisions pour Moulay : **diviseur 190,67** à confirmer par l'avocat avant lancement (critère 4.5-12), documenté comme décision ouverte partout. **Indemnité de perte d'emploi** : hors périmètre, non calculée. **Cumul art. 59** non tranché : montants affichés séparément, sans total global. **Report au jour ouvrable** : base juridique à confirmer ; tension réelle trouvée et documentée : le 17 janvier 2027 (critère D-2) tombe un **dimanche**, donc le dimanche n'est jamais décalé et le report n'aboutit jamais un dimanche. À trancher par l'avocat. Règle 29 février (vers 28 février) et point de départ exact des délais 1 an / 5 ans : à confirmer par l'avocat. Majoration art. 58 appliquée à l'indemnité seulement (pas dommages ni préavis) : à confirmer.

Manques constatés : écrans en français seulement (arabe/darija/anglais via le circuit de traduction du Lot 2, pas encore en place). Pas de lien délais calculés vers alertes F4.

## 6. GPS tribunal + Coffre-fort + Mode MRE (applications `tribunal/`, `coffre/`, `mre/`)

### GPS tribunal (`tribunal/`)

Ce qui est construit :
- Modèle `Tribunal` (type, ville, adresse, téléphone, source de vérification, vérifié) + migration `0001_initial`. **Base vide : 0 tribunal.** Aucune adresse ni donnée inventée.
- Règles déterministes dans `tribunal/regles.py`, toutes sourcées (corpus Tribunal Q1/Q2 + maquette) : TPI droit commun (loi 38-15 art. 1er), commerce (art. 70, repli TPI 80 000 DH art. 31/35), administratif (art. 71), bail lieu du local (loi 67-12 art. 71), proximité 5 000 DH ou moins (loi 42-10 art. 10), TPI premier et dernier ressort 10 000 DH ou moins (loi 58-25 art. 30), rappels art. 66/67 et appel 30 jours (art. 204).
- Commande `importer_tribunaux --fichier <csv>` : refuse toute ligne sans source de vérification ; adresse vide admise mais affichée comme donnée manquante. Testée en direct (2 créés, 1 refusé, base remise à 0).
- URLs : `/tribunal/` (formulaire), `/tribunal/resultat/` (tribunal + référence + adresse ou « adresse non vérifiée, donnée manquante signalée »), `/tribunal/tribunaux/` (liste et état de vérification), `/tribunal/api/competence/` (JSON).

Tests : 27 ajoutés. Vérifié en direct : GPS, API JSON, `/tribunal/tribunaux/` (0 tribunal).

Décisions pour Moulay : **données tribunaux** : qui fournit et vérifie la liste (adresses, téléphones, source) ? Sans elle, le GPS donne le type et la règle, jamais d'adresse. Seuils proximité (5 000 DH, exclusions art. 10) et injonction de payer (art. 233, non exposée comme parcours) à confirmer avec l'avocat.

Manques constatés : aucune adresse ni téléphone en base (par conception) ; aucun guidage, qui dépend des adresses.

### Coffre-fort (`coffre/`)

Ce qui est construit :
- Modèles `dossiers.Coffre` / `Piece` réutilisés sans toucher `dossiers/models.py`. Nouveau `DepotCoffre` (pièce vers domaine choisi) + migration.
- Limites affichées avant le dépôt et contrôlées : 10 Mo max, PDF/JPG/JPEG/PNG/DOC/DOCX/TXT, 100 pièces max.
- Libellés honnêtes : organisation et date de dépôt seulement, 0 mention exclue par le critère 4.6-2 (vérifié par grep dans les tests).
- Fichiers en `media/pieces/coffre-prive/<id utilisateur>/`, servis uniquement par la vue authentifiée (propriétaire seul, 404 sinon) ; dépôt sans F8 = 0 envoi (boîte mail vide en test). Chiffrement au repos documenté comme reposant sur le volume chiffré de l'hébergeur au Maroc.
- URLs : `/coffre/`, `/coffre/deposer/`, `/coffre/pieces/<id>/telecharger/`, `/coffre/pieces/<id>/supprimer/` (connexion requise).
- Rapport détaillé (3 modules) : `RAPPORT-LOT-2-MODULES.md`.

Tests : 19 ajoutés. Critère 4.6-1 testé (3 dépôts, 3 dates, 3 domaines visibles). Tests d'upload isolés (override STORAGES) : 0 fichier de test dans `media/`.

Décisions pour Moulay : limites coffre (10 Mo / 7 formats / 100 pièces) : valider ou modifier. Chiffrement au repos : confirmer avec l'hébergeur que le volume est chiffré. **Conflit 4.6-2 contre architecture §6** : le critère exige 0 mention des deux termes exclus, l'architecture demande d'afficher explicitement que le coffre n'est jamais cela. Le critère 4.6-2 a été appliqué à la lettre ; si la négation explicite est voulue à l'écran, le test du critère doit être mis à jour en même temps.

Manques constatés : pas de chiffrement applicatif, pas de versionning, pas de téléchargement en masse ; le serveur de production doit interdire l'accès direct à `media/`.

### Mode MRE (`mre/`)

Ce qui est construit : aucun modèle propre, contenu lu du corpus domaine « mre » (110 questions), thèmes documents / procuration / dépôt à distance + 10 blocs A à J. Libellé exact affiché : « Mizane ne dépose rien pour l'utilisateur. » Liens vers les écrans F3 (`/parcours/domaine/mre/`) sans dupliquer leur code.

Tests : 7 ajoutés. Vérifié en direct par le coordinateur : `/parcours/domaine/mre/` répond 200 (le domaine de slug `mre` existe en base, la vue parcours le sert). L'affirmation de l'agent du module (« écrans F3 non livrés, liens non résolus ») était fausse.

Manques constatés : écrans en français seulement dans ce lot (pas de bascule de langue) ; contenu limité aux intitulés et fiches du corpus via l'API moteur.

## 7. Vérifications du coordinateur (faites personnellement)

- `manage.py check` : 0 problème. Suite complète : **377 tests, 0 échec** (vérifié en direct après chaque livraison, y compris après la dernière modification).
- 0 tiret cadratin dans les sources du lot (grep sur les 8 nouvelles applications et `moteur/services.py` ; seules des séquences d'échappement `\u2014` dans les tests eux-mêmes, comme le prévoit le README Lot 1 ; les fichiers `.pyc` compilés ne comptent pas).
- Comptage des tests : 95 (Lot 1) + 33 (F1) + 22 (F2) + 40 (F3/F10/comptes) + 45 (F4) + 53 (calculateurs) + 53 (GPS/coffre/MRE) + 36 (décisions 7 à 10) = 377.
- Migrations créées : `parcours/0001`, `alertes/0001`, `tribunal/0001`, `coffre/0001`, `comptes/0003` (2FA + verrouillage + jeton API), `dossiers/0002` (libellé orange, par le coordinateur).
- Fichiers corpus jamais touchés (la fusion Bloc 1 tournait en parallèle). Maquette, MEMORY.md, fichiers de vérification et fiches SOS intacts.
- **Réimportation du corpus après la fusion Bloc 1 : EN ATTENTE.** Le rapport `fusion-bloc1-semaine1-rapport.md` n'existe pas encore au moment de ce rapport : la fusion tourne encore. Dernière étape à faire après elle : `manage.py importer_corpus`, puis `manage.py test` pour confirmer que le corpus corrigé ne casse rien.

## 8. Décisions Lot 1 n° 7 à 10 tranchées par Moulay le 18 nov. 08h53, appliquées dans ce lot

### Décision 7 : 2FA par application (TOTP)

- `comptes/totp.py` (nouveau) : RFC 6238, bibliothèque standard seulement (`hmac`, `hashlib`, `base64`, `secrets`). Secret de 20 octets en base32, code 6 chiffres / 30 s, fenêtre ±1 pas, comparaison en temps constant. Secret chiffré en base avec un flux dérivé de `SECRET_KEY` (sel aléatoire par secret), jamais en clair, jamais renvoyé sauf le code manuel affiché une fois à la configuration. Aucune nouvelle dépendance.
- `comptes/models.py` : `Utilisateur.secret_totp_chiffre`, `double_auth_activee`, propriétés `double_auth_obligatoire` (admin, avocats paliers 2-3) et `double_auth_configuree`.
- Parcours : après le mot de passe, 202 en attente du code. Si la 2FA obligatoire n'est pas configurée : parcours d'activation forcée, connexion bloquée tant qu'il n'est pas terminé. Si configurée : attente du code TOTP.
- URLs : `GET/POST /comptes/double-authentification/configurer/` (page HTML avec URL otpauth et code manuel + activation JSON `{code}`), `POST /comptes/double-authentification/verifier/` (JSON `{code}`). Gabarit : `comptes/templates/comptes/double_authentification_configurer.html`. Migration `comptes/migrations/0003_utilisateur_bloque_jusqu_a_and_more.py`.
- Tests ajoutés : 13 (TOTP 3, parcours 2FA 7, dont palier 2 bloqué sans 2FA, admin bloqué, palier 1 direct, citoyen optionnel activé puis code exigé, code faux refusé).

### Décision 8 : sessions et verrouillage

- Durées par rôle appliquées à la connexion (`request.session.set_expiry`, constantes `DUREE_SESSION_PAR_ROLE` dans `comptes/views.py`) : citoyen 2 semaines (1 209 600 s), avocat 1 semaine (604 800 s), admin 8 heures (28 800 s).
- Verrouillage : compteur persistant en base (`Utilisateur.echecs_connexion`, `bloque_jusqu_a`). 5 échecs = blocage 30 minutes, réponse 429 avec la durée restante ; échec simple = 401 générique (« Identifiant ou mot de passe incorrect »), sans révéler si le compte existe ; compteur remis à zéro après une connexion réussie.
- `config/settings_base.py` : seule ligne ajoutée, `PASSWORD_RESET_TIMEOUT = 86400` (24 h). Rien d'autre modifié dans `config/`.
- Tests ajoutés : 6 (5 échecs = 429 puis bon mot de passe refusé, identifiant inconnu générique, remise à zéro du compteur, durées citoyen/avocat, durée admin 8 h après activation 2FA, `PASSWORD_RESET_TIMEOUT == 86400`).

### Décision 9 : moteur confirmé + jeton API

- Moteur vérifié, aucune règle changée : seuil 0,5 confirmé (`settings.MOTEUR_SEUIL_SCORE`), accents tolérés, mots vides filtrés (travail F1), `SYNONYMES_DARIJA` toujours vide, rien inventé. 7 tests ajoutés (`moteur/tests/test_verification_decision9.py`).
- Jeton API (nouveau) : modèle `comptes.JetonAPI` (utilisateur, empreinte SHA-256 de la clé, la clé brute n'est jamais stockée, préfixe 8 caractères, date de création, révocable, dernière utilisation). Décorateur `comptes/jeton_api.py` (`jeton_api_requis`, en-tête `Authorization: Token <clé>`, sans jeton valable : 401 avec message clair). Appliqué aux 7 endpoints : `/recherche/api/`, `/voix/repondre/`, `/voix/lecture/<id>/`, `/tribunal/api/competence/`, `/calculateurs/api/delais/`, `/calculateurs/api/indemnite/`, `/alertes/calculer/`. Les pages HTML gardent l'authentification par session. L'API du moteur `/api/recherche/` n'était pas dans la liste tranchée : elle reste publique.
- Commande admin `manage.py jeton_api emettre --email <courriel> [--nom <nom>]` (clé affichée une seule fois), `revoquer --id <id>` ou `--prefixe <8 caractères>`, `lister [--email <courriel>]`. Jetons aussi gérables dans l'admin Django.
- Tests existants mis à jour (en-tête jeton ajouté, assertions métier inchangées) : recherche, voix, tribunal, calculateurs, alertes. 7 tests 401 ajoutés + 4 tests jeton. Vérifié en direct : `/recherche/api/` sans jeton = 401, `/alertes/calculer/` sans jeton = 401.

### Décision 10 : fenêtre orange F4

- `alertes/services.py` : `COULEUR_A_CONFIRMER` supprimé, orange dès 48 h : rouge < 48 h, orange 48 h à 7 jours, normal au-delà, « dépassé » si passé, aucun trou. Libellé orange : « Orange : entre 48h et 7 jours restants ». Aligné avec `dossiers.AlerteDelai.calculer_niveau` (qui appliquait déjà orange 48 h à 7 j). Gabarit `alertes/templates/alertes/liste.html` mis à jour (pastille violette supprimée, texte corrigé), entrée correspondante mise à jour dans `JOURNAL-DECISIONS.md`.
- Tests : +2 nets (`test_services.py` : délai à 48 h exactement = orange, à 3 jours = orange, plus aucun code `a_confirmer`).

Points ouverts signalés par l'agent des décisions : **CSRF préexistant (Lot 1, non régression)** : `POST /comptes/connexion/` en curl brut sans cookie CSRF renvoie 403 CSRF (la vue n'est pas `csrf_exempt`, comme au Lot 1). Si des clients JSON hors navigateur doivent appeler la connexion sans CSRF, c'est une décision à trancher. **Limites du verrouillage** : un identifiant inconnu ne peut pas être compté (pas de compte en base) ; le message 429 révèle implicitement qu'un compte existe pour cet identifiant, compromis classique accepté pour donner une durée claire à l'utilisateur légitime. **Non livré (hors mission)** : désactivation de la 2FA par l'utilisateur, jetons à portée ou expiration, révocation de session en cas de blocage, rotation du secret TOTP.

## 9. Décisions Lot 1 restantes (non tranchées, hors de ce lot)

D'après `RAPPORT-LOT-1.md` §5, restent ouvertes : 1 (26 entités contre 24 annoncées), 2 (maquette en retard de 63 questions : mettre à jour ses effectifs ou accepter l'écart), 3 (table de correspondance codes vers numéros de loi, 2 206 questions liées sur 10 214), 4 (doctrine en prose hors corpus), 5 (221 demi-cadratins : normaliser ou conserver), 6 (6 points 8 vides + 590 questions sans date), 11 (statuts Passeport), 12 (F8 : départ du compteur 72h, transmission ou lecture), 13 (hébergeur/offre exacte, domaine/marque, équipe et budget des lots suivants ; timing déjà décidé le 18 nov.).

## 10. Décisions nouvelles soulevées par le Lot 2 (à prendre par Moulay)

1. F1 : seuil 0,5 à confirmer sur questions réelles ; listes de mots vides à valider ; synonymes darija à fournir progressivement ; domaines proches limités aux noms ; textes ar/dar à relire.
2. F2 : traductions darija/arabe du corpus (0/10 214) : qui fournit, quelle validation ; fournisseur TTS réel (budget, clé) ; périmètre voix (questions seulement ou aussi F3).
3. F3 : rattachement délais vers point 6 ; avertissement sans accents ; cases par numéro d'ordre (fragiles à la réimportation) ; F10 sans compte.
4. F4 : heures et canal d'envoi des rappels ; délais citoyens impossibles en base (étendre le modèle ?).
5. Calculateurs : diviseur 190,67 (avocat) ; cumul art. 59 ; D-2 dimanche ; 29 février ; majoration art. 58 (indemnité seulement).
6. GPS/coffre/MRE : données tribunaux (qui fournit/vérifie) ; limites coffre ; chiffrement au repos (confirmer hébergeur) ; conflit 4.6-2 contre architecture §6 ; seuils proximité et injonction de payer (avocat).
7. Sécurité : CSRF pour clients JSON hors navigateur ; désactivation 2FA, jetons à portée/expiration, révocation de session en cas de blocage, rotation du secret TOTP (non livrés, à décider si voulus).

## 11. Manques constatés (synthèse)

- Corpus : aucun titre « préavis » ; 0 traduction darija/arabe ; recherche darija/arabe limitée ; 590 questions sans date de vérification (Lot 1) ; 8 008 questions sans article BO lié (Lot 1).
- F4 citoyens : pas d'enregistrement des délais en base (modèle Lot 1 lié à avocat seulement).
- Écrans en français seulement sauf la recherche (4 langues promises par le critère 4.1-8, circuit de traduction pas encore en place).
- Pas de lien délais calculés vers alertes F4.
- Coffre : pas de chiffrement applicatif, pas de versionning, pas de téléchargement en masse ; production doit interdire l'accès direct à `media/`.
- GPS : 0 tribunal en base, pas de guidage (dépend des adresses).
- Réimportation du corpus après la fusion Bloc 1 : en attente (voir section 7).
- Tension 4.6-2 contre architecture §6 (voir section 6, coffre).

## Fichiers du lot

- `~/workspace/mizane/plateforme/RAPPORT-LOT-2.md` (ce rapport)
- `~/workspace/mizane/plateforme/RAPPORT-LOT-2-F1.md` (F1 détaillé)
- `~/workspace/mizane/plateforme/RAPPORT-LOT-2-F4.md` (F4 détaillé)
- `~/workspace/mizane/plateforme/RAPPORT-LOT-2-CALCULATEURS.md` (calculateurs détaillé)
- `~/workspace/mizane/plateforme/RAPPORT-LOT-2-MODULES.md` (GPS, coffre, MRE détaillés)
- `~/workspace/mizane/plateforme/voix/README.md` (F2, interface TTS et branchement)
- `~/workspace/mizane/plateforme/JOURNAL-DECISIONS.md` (entrées Lot 2 : F1, F2, F3/F10, F4, calculateurs, GPS/coffre/MRE, décisions 7 à 10)
- Applications : `recherche/`, `voix/`, `parcours/`, `alertes/`, `calculateurs/`, `tribunal/`, `coffre/`, `mre/` ; `comptes/` (2FA, sessions, verrouillage, jeton API) ; `dossiers/models.py` (libellé orange, 1 ligne).
