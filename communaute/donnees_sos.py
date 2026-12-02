"""Donnees SOS « Urgence Terrain » (Lot 6, section 4.14.3).

Source UNIQUE : ~/workspace/mizane/fiches-sos-urgence-terrain.md,
version validee et corrigee (corrections C1-C9 appliquees le 18 nov.
2026, verification BO terminee). Les fiches proposees par le
developpeur externe sont les versions AVANT corrections : elles ne
sont PAS utilisees ici.

Regle : AUCUN numero d'article dans les champs publics (carte
courte, script, reflexes). Les bases legales sont internes
uniquement et ne sont pas exposees par l'API.
"""
from pathlib import Path
from typing import Any

from django.conf import settings

BANDEAU_NUMEROS_URGENCE = [
    {"service": "Protection civile (pompiers / ambulance)", "numero": "15"},
    {"service": "Police secours", "numero": "19"},
    {"service": "Gendarmerie royale", "numero": "177"},
    {"service": "Urgence depuis un mobile", "numero": "112"},
]

AVERTISSEMENT_SOS = (
    "Had l'ma3loumat kat3tik l'9anoun l'maghribi b chkel 3am bach "
    "t7mi rassek f la7dat l'khatar. Mizane ma kat3awadch l'mohami : "
    "ghir tsali had l'wad3iya, sifet l'milaf diyalek l'mohami bach "
    "ytaba3 lik l'ijra2at."
)

FICHES_SOS = [
    {
        "code": "SOS_1_CONTROLE_POLICE",
        "titre": "Contrôle d'identité ou garde à vue",
        "carte_courte": (
            "Reste calme et ne résiste jamais physiquement à un contrôle. "
            "Tu as le droit de connaître le motif de ton interpellation et "
            "d'avertir ta famille et ton avocat. Ne signe aucun procès-verbal "
            "sans l'avoir lu ou fait lire intégralement."
        ),
        "script_darija": (
            "Salam, ana mouwatin maghribi kan7tarem l'9anoun. 3afak, men 7a9i "
            "ne3ref sbab had l'istijwab, o ila kant chi 7irasa nadariya, men "
            "7a9i ntasel b l'3a2ila diyali o b l'mohami diyali men l'sa3a l'oula."
        ),
        "reflexes": [
            "Rester calme et poli : Ne jamais s'opposer physiquement ni "
            "insulter un agent afin d'éviter toute poursuite pour outrage.",
            "Demander à prévenir un proche et un avocat : Exprimer calmement "
            "ton droit d'informer ta famille et de demander l'assistance "
            "d'un avocat. Tu peux contacter ton avocat dès la première heure "
            "de ta garde à vue, pour 30 minutes maximum. Dans des cas "
            "exceptionnels (terrorisme et crimes graves), ce contact peut "
            "être retardé.",
            "Lire avant de signer le procès-verbal : Ne jamais signer un PV "
            "en arabe sans l'avoir lu mot à mot (ou se l'être fait lire à "
            "voix haute). Si le texte ne reflète pas tes paroles, refuse de "
            "signer et demande que le motif de ton refus soit noté.",
        ],
    },
    {
        "code": "SOS_2_LICENCIEMENT_SUR_CHAMP",
        "titre": "Licenciement sur-le-champ",
        "carte_courte": (
            "Ne quitte pas ton poste sans une notification écrite précisant "
            "le motif du renvoi. Ne signe jamais un reçu pour solde de tout "
            "compte ni une démission sous la pression. Rends-toi le jour même "
            "à l'inspection du travail pour faire constater la situation."
        ),
        "script_darija": (
            "Ana khaddam m3akom b l'9anoun. Ma ghadi nkhroj men l'khedma 7ta "
            "te3tiwni war9a mektouba katbeyen sbab l'fasl, o ma ghadi nseni "
            "7ta chi 'tanaazoul' ola 'solde de tout compte' 9bel ma nstacher "
            "m3a l'mohami diyali."
        ),
        "reflexes": [
            "Ne rien signer sous la pression : Refuse de signer une lettre "
            "de démission forcée ou un reçu pour solde de tout compte "
            "(Tasfiyat 7isab) sur le moment. Même si tu as signé sous "
            "pression, tu as 60 jours pour te rétracter, par lettre "
            "recommandée ou devant le tribunal, en précisant les sommes que "
            "tu réclames encore.",
            "Garder une preuve de ta présence : Si l'employeur te met dehors "
            "sans écrit, conserve une preuve horodatée de ta présence sur le "
            "lieu de travail dans ton coffre-fort Mizane.",
            "Saisir l'inspecteur du travail le jour même : Déplace-toi "
            "immédiatement à l'inspection du travail de ta ville pour "
            "déclarer le renvoi. Attention : tu as 90 jours à partir de la "
            "réception de la décision de licenciement pour saisir le "
            "tribunal, sinon tu perds ton droit. Ce délai doit être écrit "
            "sur la décision.",
        ],
    },
    {
        "code": "SOS_3_EXPULSION_LOGEMENT",
        "titre": "Expulsion du logement par le propriétaire",
        "carte_courte": (
            "Un propriétaire n'a jamais le droit de t'expulser ou de changer "
            "la serrure sans un jugement du tribunal. Ne force pas la porte "
            "toi-même si l'accès est bloqué. Fais immédiatement constater les "
            "faits par un commissaire de justice ou la police."
        ),
        "script_darija": (
            "L'ifragh ma ki kounch bla 7okm dial l'ma7kama o bla mofawwad "
            "9ada2i. Ila beddelti l'9fel ola 9ta3ti l'ma o ddo bla 7okm, hada "
            "ta3addi, o l'9anoun ki 7mi l'mektari."
        ),
        "reflexes": [
            "Ne pas forcer la serrure toi-même : Si la serrure a été changée "
            "en ton absence, ne dégrade rien pour éviter de te mettre en tort.",
            "Faire dresser un constat officiel : Appelle immédiatement un "
            "commissaire de justice (Mofawwad qada'i) ou la police pour "
            "constater le changement de serrure ou la coupure d'eau et "
            "d'électricité.",
            "Rassembler tes preuves de paiement : Sauvegarde ton contrat de "
            "bail et tes reçus de loyer dans ton coffre-fort Mizane.",
        ],
    },
    {
        "code": "SOS_4_ACCIDENT_CIRCULATION",
        "titre": "Accident de la circulation",
        "carte_courte": (
            "S'il y a le moindre blessé, appelle immédiatement la police et "
            "ne fais jamais de simple constat amiable. Pour des dégâts "
            "matériels seuls, prends des photos larges avant de déplacer les "
            "véhicules. Relis attentivement chaque case cochée avant de "
            "signer le constat."
        ),
        "script_darija": (
            "L'mouhim houwa salama dial nass. Ma n7arrkouch ttomobilat 7ta "
            "nssawro koulchi o n3amro l'constat amiable b l'9anoun, o ila kan "
            "chi wahed majrou7, darouri n3ayto l'police o l'ambulance."
        ),
        "reflexes": [
            "Blessé = Police obligatoire : En cas de blessure (même légère), "
            "exige un procès-verbal de police ou de gendarmerie et obtiens "
            "un certificat médical initial le jour même à l'hôpital.",
            "Photos avant déplacement (Dégâts matériels) : Prends des photos "
            "montrant les plaques, les points d'impact et la position des "
            "véhicules sur la chaussée avant de dégager la route.",
            "Vérifier les cases cochées : Relis soigneusement les croix "
            "cochées sur le constat amiable avant de signer, car une seule "
            "case mal cochée peut inverser les responsabilités.",
        ],
    },
    {
        "code": "SOS_5_COMMISSAIRE_JUSTICE",
        "titre": "Passage d'un commissaire de justice (Mofawwad Qada'i)",
        "carte_courte": (
            "Demande à voir la carte professionnelle du commissaire de "
            "justice et la copie de l'acte ou du jugement. Prends toujours le "
            "document remis, car refuser de le recevoir ne bloque pas la "
            "procédure. Note l'heure exacte de réception et scanne le papier "
            "dans Mizane pour vérifier tes délais."
        ),
        "script_darija": (
            "Mar7ba bik a sidi l'mofawwad. 3afak werrini l'bita9a l'mihaniya "
            "diyalek o nouskha men l'7okm ola l'amr l'9ada2i li jay b sababou, "
            "o 3tini l'wasl (récépissé) dial koulchi li khditi."
        ),
        "note": (
            "Khoud l'wara9a dima. Ila rfedti takhdha, l'9anoun ki 3taberha "
            "mselma f l'youm l'3acher mor rfd dyalek, o l'ajal dyalek kaybda "
            "men dak nhar, bla ma t3ref chnou fiha."
        ),
        "reflexes": [
            "Prendre le document sans s'opposer : Prends toujours le "
            "document. Si tu refuses de le recevoir, la loi le considère "
            "comme remis le 10e jour après ton refus, et tes délais "
            "commencent à courir à partir de ce jour-là, sans que tu saches "
            "ce qu'il contient ni quand est l'audience. En le prenant, tu "
            "connais le contenu et tu gardes ton délai complet.",
            "Noter la date et l'heure exactes : Le délai légal de recours "
            "dépend de la nature de l'acte et commence à courir dès la "
            "remise du document. Les délais dépendent de l'acte : 30 jours "
            "pour faire appel d'un jugement, 15 jours pour faire opposition "
            "à un jugement par défaut, 10 jours pour contester la "
            "compétence. C'est pour ça qu'il faut noter la date et l'heure "
            "exactes et faire vérifier l'acte tout de suite.",
            "Scanner le document avec F10 : Utilise le vérificateur de "
            "document reçu de Mizane pour identifier la nature de l'acte et "
            "le transmettre rapidement à un avocat.",
        ],
    },
]


# ---------------------------------------------------------------------------
# Correspondance Mode crise (paquet 4, MVP) : table deterministe portee
# par les donnees, SANS duplication des fiches ci-dessus. Les interdits
# sont des reformulations fidele des 3 reflexes verifies de chaque
# fiche ; les ancrages reprennent les bases legales internes des
# fiches (verifiees au BO le 18 novembre 2026, corrections C1-C9).
# Les citations arabes sont des formulations courtes alignees sur les
# fiches verifiees ; leur confirmation mot a mot au BO suit le meme
# chantier de verification que le reste du corpus.
# Integration du 21 novembre 2026 : livraison de dev3 corrigee
# (audio cherche a la racine du depot, pieces a conserver en 4 langues).
# ---------------------------------------------------------------------------

LANGUES_CRISE = ("fr", "ar", "dar", "en")

_CORRESPONDANCE_PAR_CODE: dict[str, dict[str, Any]] = {
    "SOS_1_CONTROLE_POLICE": {
        "ordre": 1,
        "audio_fichier": "sos-fiche-1-jamal.mp3",
        "ancrage_officiel": {
            "reference_interne": "Constitution (art. 23) ; CPP (loi 03-23, BO 7437, arts. 66-2, 67, 24, 108)",
            "texte_arabe_officiel": (
                "لا يجوز إلقاء القبض على أي شخص أو اعتقاله أو متابعته أو إدانته "
                "إلا في الحالات وطبقا للإجراءات التي ينص عليها القانون."
            ),
            "verification_bo": "Vérifié au Bulletin officiel (18 novembre 2026, corrections C1-C9)",
        },
        "interdits_4_langues": {
            "fr": [
                "Ne jamais résister physiquement ni insulter un agent.",
                "Ne pas signer un procès-verbal sans l'avoir lu ou fait lire intégralement.",
                "Ne pas renoncer à demander l'avis d'un proche et l'assistance d'un avocat.",
            ],
            "ar": [
                "لا تقاوم جسديا ولا توجه أي إهانة لأي عنصر.",
                "لا توقع أي محضر قبل قراءته أو الاستماع إلى قراءته كاملة.",
                "لا تتنازل عن طلب إشعار أسرتك والاستعانة بمحام.",
            ],
            "dar": [
                "Ma t9awemch b jeddek o ma tghawwetch 3la ay wahed.",
                "Ma tseni 7ta chi mahdar bla ma t9rah ola y9rah lik chi wahed kamel.",
                "Ma ttnazelch 3la ha9ek bach t3lem l3a2ila o ttleb lmohami.",
            ],
            "en": [
                "Never physically resist or insult an officer.",
                "Do not sign any report without reading it or having it read in full.",
                "Do not waive your right to notify family and request a lawyer.",
            ],
        },
        "pieces_4_langues": {
            "fr": [
                "Identité et coordonnées de l'avocat contacté et heure de l'appel",
                "Coordonnées du proche informé et heure de l'avis",
                "Copie ou références du procès-verbal et motif de refus de signature le cas échéant",
            ],
            "ar": [
                "هوية ومعلومات الاتصال بالمحامي الذي تم الاتصال به وساعة الاتصال",
                "معلومات الاتصال بالقريب الذي تم إشعاره وساعة الإشعار",
                "نسخة أو مراجع المحضر وسبب رفض التوقيع عند الاقتضاء",
            ],
            "dar": [
                "Smiat o ra9m l mohami li ttaselti bih o sa3a dial l appel",
                "Ra9m l9arib li 3lemtih o sa3a dial l ich3ar",
                "Noskha ola references dial l mahdar o sabab refus ttaw9i3 ila kan",
            ],
            "en": [
                "Name and contact details of the lawyer contacted and time of the call",
                "Contact details of the relative notified and time of the notice",
                "Copy or references of the report and reason for refusing to sign, if any",
            ],
        },
        "passerelle": {
            "dossier_structure_actif": True,
            "transmission_f8_active": True,
            "commission_zero": True,
            "depot_mahakim": False,
        },
    },
    "SOS_2_LICENCIEMENT_SUR_CHAMP": {
        "ordre": 2,
        "audio_fichier": "sos-fiche-2-jamal.mp3",
        "ancrage_officiel": {
            "reference_interne": "Code du travail (Loi 65-99, arts. 62, 63-64, 65, 73-75, 532)",
            "texte_arabe_officiel": (
                "يجب على المشغل تسليم مقرر الفصل إلى الأجير يدا بيد مقابل وصل أو "
                "بواسطة رسالة مضمونة مع الإشعار بالتوصل داخل أجل ثمان وأربعين ساعة."
            ),
            "verification_bo": "Vérifié au Bulletin officiel (18 novembre 2026, corrections C1-C9)",
        },
        "interdits_4_langues": {
            "fr": [
                "Ne pas quitter le poste sans demander une notification écrite du motif.",
                "Ne pas signer sous la pression une démission ou un reçu pour solde de tout compte.",
                "Ne pas laisser passer les délais légaux de rétractation (60 jours) ou de recours (90 jours).",
            ],
            "ar": [
                "لا تغادر مقر العمل دون طلب إشعار كتابي يبين سبب الفصل.",
                "لا توقع تحت الضغط استقالة أو إبراء لذمة (تصفية الحساب).",
                "لا تفوت الآجال القانونية للتراجع (60 يوما) أو رفع الدعوى (90 يوما).",
            ],
            "dar": [
                "Ma tkhellich lkhedma bla ma ttleb war9a mektouba fiha sbab lfasl.",
                "Ma tseni la istiqala la solde de tout compte taht ddaght.",
                "Ma tfawetch lajal dial ttarajou3 (60 youm) ola dda3wa (90 youm).",
            ],
            "en": [
                "Do not leave without requesting written notice stating the reason for dismissal.",
                "Do not sign a resignation or final settlement receipt under pressure.",
                "Do not miss statutory deadlines (60 days to retract a receipt, 90 days to file).",
            ],
        },
        "pieces_4_langues": {
            "fr": [
                "Notification écrite de licenciement ou trace horodatée de présence sur le lieu de travail",
                "Contrat de travail, bulletins de paie et échanges écrits avec l'employeur",
                "Récépissé ou trace de démarche auprès de l'inspection du travail",
            ],
            "ar": [
                "إشعار كتابي بالفصل أو أثر مؤرخ للحضور في مكان العمل",
                "عقد العمل وكشوف الأجور والمراسلات الكتابية مع المشغل",
                "وصل أو أثر للإجراء لدى مفتشية الشغل",
            ],
            "dar": [
                "War9a mektouba dial lfasl ola trace b tarikh belli kunti f lkhedma",
                "Contrat dial lkhedma, fiches de paie o lmessages lmektouba m3a lmoshghel",
                "Wasl ola trace dial chi demarche 3end inspection du travail",
            ],
            "en": [
                "Written dismissal notice or time-stamped proof of presence at the workplace",
                "Employment contract, payslips and written exchanges with the employer",
                "Receipt or record of a filing with the labour inspectorate",
            ],
        },
        "passerelle": {
            "dossier_structure_actif": True,
            "transmission_f8_active": True,
            "commission_zero": True,
            "depot_mahakim": False,
        },
    },
    "SOS_3_EXPULSION_LOGEMENT": {
        "ordre": 3,
        "audio_fichier": "sos-fiche-3-jamal.mp3",
        "ancrage_officiel": {
            "reference_interne": "Loi 67-12 (arts. 44, 46, 47) ; Code pénal (art. 441) ; voie de fait (art. 52)",
            "texte_arabe_officiel": (
                "لا يجوز إفراغ المكتري إلا بمقتضى حكم قضائي صادر عن المحكمة المختصة "
                "وفق الشروط المحددة في القانون."
            ),
            "verification_bo": "Vérifié au Bulletin officiel (18 novembre 2026, corrections C1-C9)",
        },
        "interdits_4_langues": {
            "fr": [
                "Ne pas forcer la porte ni dégrader la serrure soi-même.",
                "Ne pas quitter les lieux sans faire constater l'entrave ou la coupure d'eau ou d'électricité.",
                "Ne pas ignorer la nécessité d'un jugement et d'un commissaire de justice.",
            ],
            "ar": [
                "لا تكسر الباب أو تتلف القفل بنفسك.",
                "لا تغادر المسكن دون إثبات منع الدخول أو قطع الماء أو الكهرباء.",
                "لا تتجاهل اشتراط حكم قضائي ومفوض قضائي للإفراغ.",
            ],
            "dar": [
                "Ma tkessserch lbab ola tkhrej l9fel b yeddek.",
                "Ma tkhrejch bla ma tthbet lmen3 ola 9ti3 lma o ddo.",
                "Ma tensach belli l2ifragh kaybghi hokm lmahkama o mofawwad 9ada2i.",
            ],
            "en": [
                "Do not force the door or damage the lock yourself.",
                "Do not leave without documenting lock changes or water/power cutoffs.",
                "Do not overlook that eviction requires a court order and judicial officer.",
            ],
        },
        "pieces_4_langues": {
            "fr": [
                "Contrat de bail et reçus ou preuves de paiement des loyers",
                "Constat d'un commissaire de justice ou main courante / PV de police",
                "Photos ou vidéos horodatées montrant l'accès bloqué ou la coupure",
            ],
            "ar": [
                "عقد الكراء ووصولات أو أدلة أداء واجبات الكراء",
                "محضر معاينة لمفوض قضائي أو محضر للشرطة",
                "صور أو فيديوهات مؤرخة تظهر منع الدخول أو قطع الماء أو الكهرباء",
            ],
            "dar": [
                "Contrat dial lkra o les recus ola preuves dial khlass lkra",
                "Constat dial mofawwad 9ada2i ola PV dial lpolice",
                "Tsawer ola videos b tarikh kaywerriw lmen3 ola 9ti3 lma o ddo",
            ],
            "en": [
                "Lease agreement and rent receipts or proof of payment",
                "Judicial officer's report or police report",
                "Time-stamped photos or videos showing blocked access or cutoffs",
            ],
        },
        "passerelle": {
            "dossier_structure_actif": True,
            "transmission_f8_active": True,
            "commission_zero": True,
            "depot_mahakim": False,
        },
    },
    "SOS_4_ACCIDENT_CIRCULATION": {
        "ordre": 4,
        "audio_fichier": "sos-fiche-4-jamal.mp3",
        "ancrage_officiel": {
            "reference_interne": "Loi 52-05 (art. 167-7) ; Dahir 1-84-177 (arts. 4 bis, 18, 25) ; CP (art. 431)",
            "texte_arabe_officiel": (
                "يتعين إشعار مصالح الأمن أو الدرك الملكي فورا في كل حادثة سير "
                "يترتب عنها جرح أو وفاة."
            ),
            "verification_bo": "Vérifié au Bulletin officiel (18 novembre 2026, corrections C1-C9)",
        },
        "interdits_4_langues": {
            "fr": [
                "Ne jamais se contenter d'un constat amiable s'il y a un blessé : appeler les secours et la police.",
                "Ne pas déplacer les véhicules avant de photographier la scène en cas de dégâts matériels seuls.",
                "Ne pas signer un constat amiable sans vérifier chaque case cochée.",
            ],
            "ar": [
                "لا تكتف بالمعاينة الودية عند وجود مصاب: اتصل بالإسعاف والشرطة أو الدرك فورا.",
                "لا تحرك العربات قبل تصوير مكان الحادث في حالة الأضرار المادية فقط.",
                "لا توقع المعاينة الودية قبل مراجعة كل خانة مؤشر عليها.",
            ],
            "dar": [
                "Ila kan chi mjarreh ma tktafich b lconstat amiable, 3ayet l l2is3af o lpolice.",
                "Ma therrkou ttumobilat hta tssawro lmakane ila kanet khssara madiya bohdha.",
                "Ma tseni lconstat hta tchouf koul khana m3ellma fih.",
            ],
            "en": [
                "Never rely only on a joint report if anyone is injured: call emergency services and police.",
                "Do not move vehicles before taking wide photos when there is property damage only.",
                "Do not sign a joint report without checking every marked box.",
            ],
        },
        "pieces_4_langues": {
            "fr": [
                "Photos larges de la scène, des plaques, des impacts et de la position des véhicules",
                "Constat amiable rempli et relu ou références du PV de police / gendarmerie",
                "Certificat médical initial et coordonnées des témoins éventuels",
            ],
            "ar": [
                "صور واسعة لمكان الحادث ولوحات الترقيم ونقاط الاصطدام وموضع العربات",
                "المعاينة الودية معبأة ومراجعة أو مراجع محضر الشرطة أو الدرك",
                "شهادة طبية أولية ومعلومات الاتصال بالشهود المحتملين",
            ],
            "dar": [
                "Tsawer was3a dial lmakane, les plaques, les impacts o blasa dial ttumobilat",
                "Constat amiable m3emmer o m9ri ola references dial PV dial lpolice ola gendarmerie",
                "Certificat medical awali o ra9m chhoud ila kanou",
            ],
            "en": [
                "Wide photos of the scene, plates, impact points and vehicle positions",
                "Completed and checked joint report or police / gendarmerie report references",
                "Initial medical certificate and contact details of any witnesses",
            ],
        },
        "passerelle": {
            "dossier_structure_actif": True,
            "transmission_f8_active": True,
            "commission_zero": True,
            "depot_mahakim": False,
        },
    },
    "SOS_5_COMMISSAIRE_JUSTICE": {
        "ordre": 5,
        "audio_fichier": "sos-fiche-5-jamal.mp3",
        "ancrage_officiel": {
            "reference_interne": "Loi 58-25 (arts. 83, 84, 85, 200, 204 ; PV arts. 503-509)",
            "texte_arabe_officiel": (
                "يعتبر التبليغ مسلما قانونا بعد انصرام أجل عشرة أيام من تاريخ رفض "
                "التسلم من طرف المعني بالأمر."
            ),
            "verification_bo": "Vérifié au Bulletin officiel (18 novembre 2026, corrections C1-C9)",
        },
        "interdits_4_langues": {
            "fr": [
                "Ne pas refuser de recevoir l'acte remis : le refus fait courir les délais à compter du 10e jour.",
                "Ne pas omettre de noter la date et l'heure exactes de remise.",
                "Ne pas attendre pour faire vérifier la nature de l'acte et ses délais de recours.",
            ],
            "ar": [
                "لا ترفض تسلم الوثيقة المبلغة: الرفض يجعل التبليغ منتجا لأثره بعد عشرة أيام.",
                "لا تغفل تدوين تاريخ وساعة التسلم بدقة.",
                "لا تتأخر في التحقق من طبيعة الوثيقة وآجال الطعن المرتبطة بها.",
            ],
            "dar": [
                "Ma terfedch takhod lwar9a: rrefd kaykhlli lajal ybda mn lyoum l3acher.",
                "Ma tensach tqyyed nnhar o ssa3a b dabt fach tssellemtiha.",
                "Ma tetsennach bach t3ref naw3 lwar9a o lajal dialha.",
            ],
            "en": [
                "Do not refuse to accept the served document: refusal triggers legal time limits after 10 days.",
                "Do not fail to record the exact date and time of delivery.",
                "Do not delay checking the document type and applicable appeal deadlines.",
            ],
        },
        "pieces_4_langues": {
            "fr": [
                "Copie intégrale de l'acte ou du jugement remis et enveloppe éventuelle",
                "Date et heure exactes de réception notées immédiatement",
                "Récépissé ou certificat de remise",
            ],
            "ar": [
                "نسخة كاملة من الوثيقة أو الحكم المسلم والظرف عند الاقتضاء",
                "تاريخ وساعة الاستلام مضبوطة ومدونة فورا",
                "وصل أو شهادة التسليم",
            ],
            "dar": [
                "Noskha kamla dial lwar9a ola lhokm li tssellem o l enveloppe ila kanet",
                "Nhar o sa3a b dabt dial ttsellom, mqeydin f lwa9t",
                "Wasl ola certificat dial ttaslim",
            ],
            "en": [
                "Full copy of the document or judgment served and its envelope if any",
                "Exact date and time of receipt recorded immediately",
                "Receipt or certificate of service",
            ],
        },
        "passerelle": {
            "dossier_structure_actif": True,
            "transmission_f8_active": True,
            "commission_zero": True,
            "depot_mahakim": False,
        },
    },
}


def verifier_audio_disponible(nom_fichier: str | None) -> tuple[bool, str | None]:
    """Verifie de facon deterministe si l'audio darija existe sur disque.

    Les audios vivent dans maquette/audio/, a la racine du depot,
    au meme niveau que le dossier plateforme (BASE_DIR). Aucun
    chemin absolu n'est expose : seul le chemin relatif est retourne.
    """
    if not nom_fichier:
        return False, None
    base_dir = Path(getattr(settings, "BASE_DIR", Path.cwd()))
    relatif = Path("maquette") / "audio" / nom_fichier
    for racine in (base_dir, base_dir.parent):
        if (racine / relatif).is_file():
            return True, str(relatif)
    return False, None


def lister_situations_crise(langue: str = "fr") -> list[dict[str, Any]]:
    """Retourne la liste fixe des situations couvertes depuis FICHES_SOS."""
    lang = langue if langue in LANGUES_CRISE else "fr"
    situations: list[dict[str, Any]] = []
    for fiche in FICHES_SOS:
        code = fiche["code"]
        meta = _CORRESPONDANCE_PAR_CODE.get(code, {})
        audio_ok, audio_url = verifier_audio_disponible(meta.get("audio_fichier"))
        interdits_par_langue = meta.get("interdits_4_langues", {})
        pieces_par_langue = meta.get("pieces_4_langues", {})
        situations.append(
            {
                "code": code,
                "ordre": meta.get("ordre", 99),
                "titre": fiche["titre"],
                "carte_courte": fiche["carte_courte"],
                "script_darija": fiche["script_darija"],
                "note_darija": fiche.get("note", ""),
                "reflexes": list(fiche.get("reflexes", [])),
                "interdits": list(
                    interdits_par_langue.get(lang, interdits_par_langue.get("fr", []))
                ),
                "ancrage_officiel": dict(meta.get("ancrage_officiel", {})),
                "audio": {
                    "disponible": audio_ok,
                    "chemin": audio_url,
                    "locuteur": "Jamal",
                    "langue": "dar",
                },
                "pieces_a_conserver": list(
                    pieces_par_langue.get(lang, pieces_par_langue.get("fr", []))
                ),
                "passerelle": dict(meta.get("passerelle", {})),
            }
        )
    situations.sort(key=lambda item: item["ordre"])
    return situations


def obtenir_situation_crise(code: str, langue: str = "fr") -> dict[str, Any] | None:
    """Retourne l'entree complete de correspondance pour un code SOS donne."""
    for item in lister_situations_crise(langue=langue):
        if item["code"] == code:
            return item
    return None
