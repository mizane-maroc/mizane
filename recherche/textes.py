"""Textes de l'interface de recherche, dans les 4 langues.

Ce fichier ne contient que des libellés d'interface, aucun contenu
juridique : tout le droit vient du corpus, via le moteur. Chaque
clé a ses 4 versions ; en cas de version manquante, le français
sert de repli et le manque est signalé dans le journal des
décisions. La phrase exacte du mode hors ligne
("Ce qui n'est pas téléchargé n'est pas disponible hors ligne.")
est affichée telle quelle dans les 4 langues, comme l'exige la
spécification du Lot 2.
"""

TEXTES = {
    "titre": {
        "fr": "Recherche juridique",
        "ar": "البحث القانوني",
        "dar": "البحث القانوني",
        "en": "Legal search",
    },
    "sous_titre": {
        "fr": (
            "Posez votre question en langage simple, en français, "
            "en arabe ou en darija. Mizane retrouve la question "
            "vérifiée qui correspond, jamais une réponse inventée."
        ),
        "ar": (
            "اطرح سؤالك بلغة بسيطة، بالفرنسية أو العربية أو "
            "الدارجة. ميزان يجد السؤال الموثق المطابق، ولا يخترع "
            "أي جواب أبدا."
        ),
        "dar": "سول بلغة ساهلة، بالفرنسية ولا العربية ولا الدارجة. ميزان كيلقى السؤال الموثق اللي كيناسب، وعمرو ما كيخلق جواب.",
        "en": (
            "Ask your question in plain language, in French, "
            "Arabic or Darija. Mizane finds the matching verified "
            "question, it never invents an answer."
        ),
    },
    "champ_question": {
        "fr": "Votre question",
        "ar": "سؤالك",
        "dar": "السؤال ديالك",
        "en": "Your question",
    },
    "placeholder": {
        "fr": "Exemple : mon propriétaire veut me sortir sans préavis",
        "ar": "مثال: مالك العقار يريد إخراجي دون إشعار مسبق",
        "dar": "مثال : مول الدار بغى يخرجني بلا إشعار",
        "en": "Example: my landlord wants to evict me without notice",
    },
    "bouton_rechercher": {
        "fr": "Rechercher",
        "ar": "ابحث",
        "dar": "قلّب",
        "en": "Search",
    },
    "langue": {
        "fr": "Langue",
        "ar": "اللغة",
        "dar": "اللغة",
        "en": "Language",
    },
    "reponse_verifiee": {
        "fr": "Réponse vérifiée",
        "ar": "جواب موثق",
        "dar": "جواب موثق",
        "en": "Verified answer",
    },
    "proches_titre": {
        "fr": (
            "Plusieurs questions proches : choisissez celle qui "
            "correspond à votre situation."
        ),
        "ar": "عدة أسئلة قريبة: اختر السؤال الذي يناسب وضعيتك.",
        "dar": "كاينين بزاف ديال الأسئلة قراب : ختار السؤال اللي كيناسب الوضعية ديالك.",
        "en": (
            "Several close questions: choose the one that matches "
            "your situation."
        ),
    },
    "je_ne_sais_pas": {
        "fr": "Je ne sais pas.",
        "ar": "لا أعرف.",
        "dar": "ما عرفتش.",
        "en": "I do not know.",
    },
    "je_ne_sais_pas_detail": {
        "fr": (
            "Aucune question vérifiée ne correspond à votre "
            "question. Mizane ne répond que sur les questions "
            "vérifiées au Bulletin officiel, il n'invente aucune "
            "réponse."
        ),
        "ar": (
            "لا يوجد أي سؤال موثق يطابق سؤالك. ميزان يجيب فقط عن "
            "الأسئلة الموثقة في الجريدة الرسمية، ولا يخترع أي جواب."
        ),
        "dar": "حتى سؤال موثق ما كيناسب السؤال ديالك. ميزان كيجاوب غير على الأسئلة الموثقة في الجريدة الرسمية، وما كيخلق حتى جواب.",
        "en": (
            "No verified question matches your question. Mizane "
            "only answers verified questions from the Official "
            "Bulletin, it never invents an answer."
        ),
    },
    "domaines_proches": {
        "fr": "Domaines proches",
        "ar": "المجالات القريبة",
        "dar": "المجالات القراب",
        "en": "Close domains",
    },
    "aucun_domaine_proche": {
        "fr": "Aucun domaine proche trouvé pour ces mots.",
        "ar": "لم يتم العثور على أي مجال قريب لهذه الكلمات.",
        "dar": "ما لقينا حتى مجال قريب لهاد الكلمات.",
        "en": "No close domain found for these words.",
    },
    "mes_reponses": {
        "fr": "Mes réponses consultées",
        "ar": "الأجوبة التي اطلعت عليها",
        "dar": "الأجوبة اللي شفت",
        "en": "Answers I consulted",
    },
    "mes_reponses_vide": {
        "fr": (
            "Vous n'avez pas encore consulté de réponse dans ce "
            "navigateur."
        ),
        "ar": "لم تطلع بعد على أي جواب في هذا المتصفح.",
        "dar": "مازال ما شفتي حتى جواب في هاد المتصفح.",
        "en": "You have not consulted any answer in this browser yet.",
    },
    "sans_compte_note": {
        "fr": (
            "Sans compte, la liste est conservée seulement dans "
            "ce navigateur."
        ),
        "ar": "بدون حساب، تحفظ القائمة في هذا المتصفح فقط.",
        "dar": "بلا حساب، اللائحة كتبقى غير في هاد المتصفح.",
        "en": "Without an account, the list is kept only in this browser.",
    },
    "avec_compte_note": {
        "fr": "La liste est liée à votre compte.",
        "ar": "القائمة مرتبطة بحسابك.",
        "dar": "اللائحة مربوطة بالحساب ديالك.",
        "en": "The list is linked to your account.",
    },
    "hors_ligne_titre": {
        "fr": "Lecture hors ligne",
        "ar": "القراءة دون اتصال",
        "dar": "القراءة بلا اتصال",
        "en": "Offline reading",
    },
    # Phrase exacte exigée par la spécification du Lot 2,
    # affichée telle quelle dans les 4 langues.
    "hors_ligne_exact": {
        "fr": "Ce qui n'est pas téléchargé n'est pas disponible hors ligne.",
        "ar": "Ce qui n'est pas téléchargé n'est pas disponible hors ligne.",
        "dar": "Ce qui n'est pas téléchargé n'est pas disponible hors ligne.",
        "en": "Ce qui n'est pas téléchargé n'est pas disponible hors ligne.",
    },
    "hors_ligne_detail": {
        "fr": (
            "Seules les réponses que vous avez déjà ouvertes dans "
            "ce navigateur restent lisibles sans connexion. Ouvrez "
            "une réponse quand vous êtes en ligne pour la retrouver "
            "ensuite hors ligne."
        ),
        "ar": (
            "فقط الأجوبة التي فتحتها من قبل في هذا المتصفح تبقى "
            "قابلة للقراءة دون اتصال. افتح جوابا وأنت متصل لتجده "
            "لاحقا دون اتصال."
        ),
        "dar": "غير الأجوبة اللي حليتي قبل في هاد المتصفح كتبقى تقرا بلا اتصال. حل جواب ونتا متصل باش تلقاه من بعد بلا اتصال.",
        "en": (
            "Only answers you already opened in this browser stay "
            "readable without a connection. Open an answer while "
            "you are online to find it later offline."
        ),
    },
    "consulter": {
        "fr": "Consulter",
        "ar": "اطلع",
        "dar": "شوف",
        "en": "View",
    },
    "question": {
        "fr": "Question",
        "ar": "السؤال",
        "dar": "السؤال",
        "en": "Question",
    },
    "domaine": {
        "fr": "Domaine",
        "ar": "المجال",
        "dar": "المجال",
        "en": "Domain",
    },
    "sources": {
        "fr": "Sources (Bulletin officiel)",
        "ar": "المصادر (الجريدة الرسمية)",
        "dar": "المصادر (الجريدة الرسمية)",
        "en": "Sources (Official Bulletin)",
    },
    "aucune_source": {
        "fr": "Aucune source liée à cette question dans le corpus.",
        "ar": "لا يوجد أي مصدر مرتبط بهذا السؤال في المجموعة.",
        "dar": "حتى مصدر ما مربوط بهاد السؤال في المجموعة.",
        "en": "No source linked to this question in the corpus.",
    },
    "retour_recherche": {
        "fr": "Nouvelle recherche",
        "ar": "بحث جديد",
        "dar": "بحث جديد",
        "en": "New search",
    },
    "traduction_manquante": {
        "fr": "Traduction pas encore fournie, texte affiché en français.",
        "ar": "الترجمة غير متوفرة بعد، النص معروض بالفرنسية.",
        "dar": "الترجمة مازال ما كايناش، النص بالفرنسية.",
        "en": "Translation not yet provided, text shown in French.",
    },
    "erreur_question_vide": {
        "fr": "Écrivez votre question avant de rechercher.",
        "ar": "اكتب سؤالك قبل البحث.",
        "dar": "كتب السؤال ديالك قبل ما تقلب.",
        "en": "Write your question before searching.",
    },
    "consultee_le": {
        "fr": "Consultée le",
        "ar": "تم الاطلاع عليها في",
        "dar": "شفتيها في",
        "en": "Consulted on",
    },
    "question_introuvable": {
        "fr": "Question introuvable.",
        "ar": "السؤال غير موجود.",
        "dar": "السؤال ما كاينش.",
        "en": "Question not found.",
    },
    "question_introuvable_detail": {
        "fr": (
            "Cette question n'existe pas dans le corpus vérifié. "
            "Revenez à la recherche pour poser une autre question."
        ),
        "ar": (
            "هذا السؤال غير موجود في المجموعة الموثقة. عد إلى "
            "البحث لطرح سؤال آخر."
        ),
        "dar": "هاد السؤال ما كاينش في المجموعة الموثقة. رجع للبحث باش تسول سؤال آخر.",
        "en": (
            "This question does not exist in the verified corpus. "
            "Go back to search to ask another question."
        ),
    },
    "loi": {
        "fr": "Loi",
        "ar": "القانون",
        "dar": "القانون",
        "en": "Law",
    },
    "article": {
        "fr": "Article",
        "ar": "المادة",
        "dar": "المادة",
        "en": "Article",
    },
    "bo": {
        "fr": "Bulletin officiel",
        "ar": "الجريدة الرسمية",
        "dar": "الجريدة الرسمية",
        "en": "Official Bulletin",
    },
    "point": {
        "fr": "Point",
        "ar": "النقطة",
        "dar": "النقطة",
        "en": "Point",
    },
}

LANGUES_AFFICHAGE = [
    ("fr", "Français"),
    ("ar", "العربية"),
    ("dar", "دارجة"),
    ("en", "English"),
]


def textes_langue(langue="fr"):
    """Textes d'interface dans une langue, avec repli français
    pour toute clé manquante."""
    if langue not in ("fr", "ar", "dar", "en"):
        langue = "fr"
    return {
        cle: versions.get(langue, versions.get("fr", ""))
        for cle, versions in TEXTES.items()
    }
