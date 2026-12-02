# Rapport : branchement Azure AI Speech, voix Jamal par defaut

Date : 18 novembre 2026. Decision 18 (voir JOURNAL-DECISIONS.md).
Statut : code branche et teste (499 tests, 0 echec), mais la
synthese reelle n'a PAS encore abouti. Les 2 fichiers MP3
demandes n'existent pas encore. La cause est identifiee, la
reparation est prete, elle attend une action de Moulay (voir
"Bloqueur : reconnexion en attente").

## Ce qui a ete branche

- Fournisseur Azure AI Speech, region France Central, palier
  F0, ressource Speech "mizane". Voix par defaut Jamal
  (`ar-MA-JamalNeural`, masculin, locale `ar-MA`), voix en
  option Mouna (`ar-MA-MounaNeural`, feminin, meme locale).
- Connecteur `custom.azure-ai-speech` : la cle API vit dans
  le Secure Vault, jamais dans un fichier, un journal, une
  commande, une variable d'environnement ou ce rapport. Le
  programme auxiliaire
  `~/workspace/custom-connectors/custom.azure-ai-speech/bin/synthetiser.py`
  demande un substitut a `dynamic_credentials.py`, qui le
  place dans l'en-tete `Ocp-Apim-Subscription-Key`.
- `FournisseurTTSAzure` dans `voix/tts.py` : `disponible()`
  est vrai quand un identifiant peut etre obtenu aupres du
  Secure Vault (cela prouve seulement que la connexion
  existe, pas que la cle est valide) ; `synthetiser()` appelle
  l'API REST Azure par le programme auxiliaire (texte par
  l'entree standard, octets MP3 en retour) et leve
  `FournisseurTTSIndisponible` avec un message clair en cas
  d'echec, jamais de voix inventee, jamais de repli silencieux.
- Documentation du connecteur completee :
  `~/workspace/custom-connectors/custom.azure-ai-speech/CONNECTOR.md`
  (operations, erreurs, limites) et `connector.yaml` (titre
  "Azure AI Speech").

## Correction du point de terminaison

Le point de terminaison indique dans la mission
(`francecentral.api.cognitive.microsoft.com/cognitiveservices/v1`)
est faux pour la synthese vocale. Preuves :

- Appel reel sur cet hote, liste des voix puis synthese :
  HTTP 404, `{"error":{"code":"404","message": "Resource not found"}}`.
- Documentation officielle Microsoft, reference REST Text to
  Speech, lue le 18 novembre 2026
  (`learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech`)
  : France Central =
  `https://francecentral.tts.speech.microsoft.com/cognitiveservices/v1`.
- Variante avec le chemin `/tts/` sur l'hote generique :
  HTTP 401, "Access denied due to invalid subscription key
  or wrong API endpoint. Make sure to provide a valid key for
  an active subscription and use a correct regional API
  endpoint for your resource."
- Le programme auxiliaire et la doc utilisent donc l'hote TTS
  regional `francecentral.tts.speech.microsoft.com` pour la
  synthese et la liste des voix, et conservent l'hote
  generique `francecentral.api.cognitive.microsoft.com` pour
  le point de terminaison de jeton.

## Bloqueur : reconnexion en attente

La cle enregistree est rejetee par Azure. Preuve decisive :
le point de terminaison de jeton, sur l'hote enregistre et
documente
(`francecentral.api.cognitive.microsoft.com/sts/v1.0/issueToken`),
renvoie HTTP 401 avec le meme message d'erreur. Deux causes
possibles, impossibles a distinguer d'ici : la valeur de la
cle enregistree est fausse, ou le substitut n'est pas remplace
par la vraie cle sur la requete sortante. Dans les deux cas,
la reparation est la meme : Moulay saisit de nouveau la cle
sur la page securisee, avec les deux hotes enregistres.

Lien de reconnexion (a presenter a Moulay, page securisee,
la cle ne passe jamais par le chat) :

[Add a custom connector](https://agent.meta.ai/connect/api-key?service=azure-ai-speech&spec=eyJjb25uZWN0b3IiOnsiaG9zdHMiOlsiZnJhbmNlY2VudHJhbC50dHMuc3BlZWNoLm1pY3Jvc29mdC5jb20iLCJmcmFuY2VjZW50cmFsLmFwaS5jb2duaXRpdmUubWljcm9zb2Z0LmNvbSJdLCJtb2RlIjoiYXBpX2tleSIsIm5hbWUiOiJjdXN0b20uYXp1cmUtYWktc3BlZWNoIiwidG9rZW5fcHJveHkiOlt7ImZpZWxkIjoiYWNjZXNzX3Rva2VuIiwicGxhY2VtZW50Ijp7ImN1c3RvbV9oZWFkZXIiOiJPY3AtQXBpbS1TdWJzY3JpcHRpb24tS2V5In19XX0sInZlcnNpb24iOjJ9&session_id=cd062383-f84a-4a3c-9ff1-e5422d3f26bc)

Details enregistres pour la reconnexion : fournisseur
`azure-ai-speech`, scheme `api_key`, placement
`custom_header:Ocp-Apim-Subscription-Key`, hotes
`francecentral.tts.speech.microsoft.com` et
`francecentral.api.cognitive.microsoft.com`. La cle a saisir
est la KEY 1 de la page "Keys and Endpoint" de la ressource
Speech "mizane" (region France Central).

## Les 2 fichiers audio : NON LIVRES (a produire apres la reconnexion)

Texte de test : n=1 des traductions darija (Bail Q15,
caution, ecriture arabe), 327 caracteres (l'estimation de
700 caracteres dans la mission etait fausse, le vrai texte
fait 327 caracteres). Commandes exactes a lancer apres la
reconnexion, dans cet ordre :

```text
python3 ~/workspace/custom-connectors/custom.azure-ai-speech/bin/synthetiser.py --lister-voix
```

```text
python3 -c "import json; d=json.load(open('/home/hatch/workspace/mizane/traductions-darija-100-premieres.json')); print([x for x in d if x['n']==1][0]['traduction_darija'])" | python3 ~/workspace/custom-connectors/custom.azure-ai-speech/bin/synthetiser.py --voix jamal --sortie ~/workspace/your_files/azure-jamal-n01-bail-q15.mp3
```

```text
python3 -c "import json; d=json.load(open('/home/hatch/workspace/mizane/traductions-darija-100-premieres.json')); print([x for x in d if x['n']==1][0]['traduction_darija'])" | python3 ~/workspace/custom-connectors/custom.azure-ai-speech/bin/synthetiser.py --voix mouna --sortie ~/workspace/your_files/azure-mouna-n01-bail-q15.mp3
```

```text
ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 ~/workspace/your_files/azure-jamal-n01-bail-q15.mp3 ~/workspace/your_files/azure-mouna-n01-bail-q15.mp3
```

Durees attendues : non connues d'avance (le texte fait 327
caracteres, soit environ 25 a 35 secondes a 121-128
mots/minute). Verifier ensuite que chaque fichier a une
duree superieure a 0 et une taille non nulle, puis faire
ecouter les deux voix a Moulay avant toute mise en service.

## Tests

- `manage.py check` : 0 probleme.
- Suite complete : 499 tests, 0 echec (479 avant, 20
  nouveaux). Module voix seul : 82 tests, 0 echec (62 avant,
  20 nouveaux).
- Nouveaux tests (`voix/tests/test_azure_branchement.py`,
  20 tests) : construction SSML (voix Jamal et Mouna, langue
  ar-MA, echappement des balises), appel HTTP du programme
  auxiliaire avec reseau simule (200 avec en-tetes verifies,
  401 avec erreur claire, texte vide refuse, liste des voix),
  fournisseur Django avec programme auxiliaire simule
  (succes, echec, audio vide, programme absent, texte vide,
  sans identifiant), disponibilite (vrai et faux simules),
  nettoyage des substituts dans les messages.
- Tests mis a jour : `test_tts.py` (fournisseur Azure
  branche, identifiant simule present ou absent),
  `test_voix_jamal.py` (fournisseur disponible, synthese sans
  identifiant, contrat de lecture disponible),
  `test_voix.py` (endpoint de lecture disponible),
  `voix/views.py` et le gabarit `voix/saisie.html` (libelles
  alignes sur l'etat branche), `voix/README.md`.
- Syntaxe JavaScript du gabarit verifiee par `node --check`
  (1 bloc script, OK).
- 0 tiret cadratin et 0 tiret demi-cadratin dans tous les
  fichiers livres (verifie par grep).

## Limites honnetes

- Aucun appel reel n'a abouti : la latence, la duree exacte
  des audios et la qualite des voix Jamal et Mouna sur notre
  texte darija sont inconnues. Le test d'ecoute par Moulay
  reste a faire, et c'est lui qui tranchera.
- `disponible()` prouve seulement que la connexion existe.
  Seule une synthese reussie prouve que la cle est valide.
- Format de sortie : `audio-16khz-128kbitrate-mono-mp3`
  (MP3, 16 kHz, 128 kbit/s, mono). Un appel ne peut pas
  depasser 10 minutes d'audio (limite documentee par
  Microsoft, l'audio est tronque au-dela).
- Palier F0 : 0,5 million de caracteres par mois, gratuit.
  Le texte n=1 (327 caracteres) est negligeable. L'audio doit
  etre genere une fois et mis en cache, pas paye a chaque
  ecoute (a mettre en place dans un lot ulterieur).
- Le gabarit de saisie propose toujours un apercu avec la voix
  du navigateur (SpeechSynthesis de l'appareil), clairement
  etiquete comme apercu : ce n'est pas la voix Jamal. La
  synthese Azure ne sert que la lecture des reponses, pas
  l'apercu.
- Le point de terminaison corrige dans ce lot contredit le
  point de terminaison indique dans la mission : la mission
  donnait l'hote generique, la documentation officielle et
  les appels reels prouvent que la synthese exige l'hote TTS
  regional.

## Fichiers livres

- `~/workspace/custom-connectors/custom.azure-ai-speech/CONNECTOR.md`
  (doc du connecteur, operations et erreurs)
- `~/workspace/custom-connectors/custom.azure-ai-speech/connector.yaml`
  (titre "Azure AI Speech")
- `~/workspace/custom-connectors/custom.azure-ai-speech/bin/synthetiser.py`
  (programme auxiliaire, SSML, appel Azure, liste des voix)
- `~/workspace/mizane/plateforme/voix/tts.py`
  (FournisseurTTSAzure branche)
- `~/workspace/mizane/plateforme/voix/tests/test_azure_branchement.py`
  (20 nouveaux tests)
- `~/workspace/mizane/plateforme/voix/tests/test_tts.py`,
  `test_voix_jamal.py`, `test_voix.py` (mis a jour)
- `~/workspace/mizane/plateforme/voix/views.py`,
  `voix/templates/voix/saisie.html`, `voix/README.md`
  (libelles alignes)
- `~/workspace/mizane/plateforme/RAPPORT-AZURE-BRANCHEMENT-JAMAL.md`
  (ce rapport)
- `~/workspace/mizane/plateforme/JOURNAL-DECISIONS.md`
  (decision 18)

## Suite du 18 novembre 2026, 12 h 56 : cle re-saisie, syntheses reussies

La cle a ete re-saisie par Moulay sur le formulaire securise.
Verification faite par Jewel elle-meme :

- `lister-voix` renvoie la liste des voix Azure (200) : la cle
  est valide, le 401 est resolu.
- Synthese du texte n=1 (Bail Q15, caution, 327 caracteres)
  reussie avec les deux voix :
  - Jamal : `azure-jamal-n01-bail-q15.mp3`, 28,73 s, 459 648
    octets.
  - Mouna : `azure-mouna-n01-bail-q15.mp3`, 29,30 s, 468 864
    octets.
  Les deux fichiers sont verifies par ffprobe (duree > 0) et
  envoyes a Moulay pour le test d'ecoute.

Correction d'un defaut du helper, trouve pendant ce test : le
nom court de voix (`--voix jamal`) etait passe tel quel dans le
SSML, ce qui donnait HTTP 400 (nom de voix invalide). Le helper
`synthetiser.py` resout maintenant les noms courts
(`jamal` et `mouna`, insensibles a la casse) vers les
identifiants complets, et refuse une voix inconnue avec un
message clair. Verifie par Jewel : compilation OK, `--voix
jamal` produit un audio valide, voix inconnue refusee (sortie
1). Le chemin de la plateforme n'etait pas touche : elle passe
deja l'identifiant complet (`ar-MA-JamalNeural`).

Etat final : le fournisseur Azure est branche de bout en bout
et prouve par deux syntheses reelles. Reste le test d'ecoute
par Moulay (Jamal contre Mouna) pour confirmer le choix de la
voix par defaut.
