"""Vues HTML du parcours guide F3, du verificateur F10 et des
comptes citoyens (Lot 2).

Lecture publique sans compte pour les domaines, les questions, le
parcours et le verificateur. Cocher les etapes d'un parcours,
l'historique et les favoris exigent un compte : un parcours et un
favori appartiennent a un seul citoyen, et ne sont jamais renvoyes
a un autre utilisateur. L'avertissement permanent est affiche sur
chaque ecran par le gabarit de base (parcours/base.html).
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.template.loader import render_to_string
from django.views.decorators.http import require_GET, require_POST

from corpus.models import Domaine, QuestionVerifiee
from moteur.models import HistoriqueRecherche
from parcours.models import (
    Favori,
    Parcours,
    VerificationF10,
)
from parcours.services import (
    contenu_parcours,
    miroir_pour_question,
    points_controle,
)

LANGUES = ["fr", "ar", "dar", "en"]
TAILLE_PAGE = 20

TEXTES_ACCUEIL = {
    "fr": {
        "teste": "Choisis ton espace :",
        "citoyen": "Je suis citoyen",
        "avocat": "Je suis avocat",
        "mre": "Je suis MRE",
        "accueil": "Accueil",
        "recherche": "Recherche",
        "outils": "Outils pratiques",
        "bibliotheque": "Bibliothèque",
        "fonctionnalites": "Fonctionnalités",
        "modeles": "Modèles",
        "essai_citoyen": "Espace citoyen",
        "essai_avocat": "Espace avocat",
        "abonnement": "Abonnement",
        "trouver": "Trouver un avocat",
        "mon_compte": "Mon compte",
        "deconnexion": "Se déconnecter",
        "connexion": "Se connecter",
        "creer_compte": "Créer un compte",
        "mentions": "Mentions légales",
        "redacteur": "Rédacteur d'actes",
        "premier_pas": "Premier pas",
        "pack_heritier": "Pack héritier",
        "checklist_mre": "Checklist MRE",
        "controleur": "Contrôleur de document",
        "hero_sub": "Connais ton droit avant de voir un avocat : avec les textes officiels, cités article par article.",
        "hero_placeholder": "Écris ton problème comme tu le raconterais... (ex : mon propriétaire demande 3 mois de caution)",
        "chercher": "Chercher",
        "ex1": "Caution & Loyer",
        "ex2": "Licenciement",
        "ex3": "Procuration & Héritage MRE",
        "hero_note": "En darija, en arabe ou en français : Mizane te répond avec le texte de loi exact.",
        "hero_titre": "Connais ton droit avant d'avoir besoin d'un avocat.",
        "apercu_titre": "APERÇU RÉPONSE 8 POINTS",
        "apercu_question": "Mon propriétaire veut me faire partir sans raison, que faire ?",
        "apercu_loi": "Loi 67-12 sur les baux d'habitation | Délai de préavis : 2 mois",
        "point1_titre": "1. Ce que dit la loi :",
        "point1_texte": "Le locataire ne peut pas être expulsé sans raison légale (besoin personnel, défaut de paiement, travaux).",
        "point2_titre": "2. Les pièces à préparer :",
        "point2_texte": "Contrat de bail, reçus de loyer, mise en demeure par huissier.",
        "point3_titre": "3. Audio Darija (Jamal) :",
        "point3_texte": "Écouter l'explication vocale",
        "ecouter": "Écouter",
        "jarreb": "Essaie :",
        "plus_autres": "+ 5 autres points (délais, tribunal, recours...)",
        "verifie_bo": "Vérifié sgg.gov.ma",
        "apercus": [
            {
                "question": "Ma caution (dépôt de garantie) : combien au maximum ? Quand est-elle rendue ?",
                "loi": "Loi 67-12 sur les baux d'habitation | Caution : 2 mois maximum",
                "bo": "BO n° 6208 | Art. 20",
                "point1": "La caution ne peut pas dépasser 2 mois de loyer. Elle doit être rendue dans un mois maximum après la remise des clés, déduction faite des sommes réellement dues, prouvées légalement.",
                "point2": "Contrat de bail, reçus de loyer, état des lieux de sortie, preuves des sommes dues.",
            },
            {
                "question": "Mon employeur veut me licencier : quelle procédure doit-il suivre ?",
                "loi": "Code du travail (loi 65-99) | Préavis obligatoire, sauf faute grave",
                "bo": "BO n° 5167 | Art. 43",
                "point1": "Pour rompre un CDI, l'employeur doit respecter un préavis, jamais inférieur à 8 jours. La durée dépend de ta catégorie et de ton ancienneté, avec un minimum fixé par décret.",
                "point2": "Contrat de travail, bulletins de paie, lettre de licenciement, preuves de l'ancienneté et de la procédure suivie.",
            },
            {
                "question": "Je vis à l'étranger : comment régler une succession au Maroc sans me déplacer ?",
                "loi": "Moudawana (loi 70-03) | Partage après paiement des dettes du défunt",
                "bo": "BO n° 5184 | Moudawana",
                "point1": "La succession s'ouvre au décès. Les dettes du défunt sont payées avant le partage, qui se fait ensuite selon la Moudawana.",
                "point2": "Acte de décès, acte d'hérédité, procuration légalisée au consulat, titres de propriété des biens.",
            },
        ],
        "onglet_citoyen": "Citoyen",
        "onglet_avocat": "Avocat",
        "onglet_mre": "MRE",
        "hero_stats": "10 225 questions du corpus · 100 domaines prêts",
        "entree_titre": "Choisis ton entrée",
        "domaines_titre": "Les 100 domaines",
        "domaines_placeholder": "Travail, bail, famille, douanes...",
        "questions": "questions",
    },
    "ar": {
        "teste": "اختر فضاءك :",
        "citoyen": "أنا مواطن",
        "avocat": "أنا محامٍ",
        "mre": "أنا من مغاربة العالم",
        "accueil": "الرئيسية",
        "recherche": "البحث",
        "outils": "الأدوات العملية",
        "bibliotheque": "المكتبة",
        "fonctionnalites": "الوظائف",
        "modeles": "النماذج",
        "essai_citoyen": "فضاء المواطن",
        "essai_avocat": "فضاء المحامي",
        "abonnement": "الاشتراك",
        "trouver": "ابحث عن محامٍ",
        "mon_compte": "حسابي",
        "deconnexion": "تسجيل الخروج",
        "connexion": "تسجيل الدخول",
        "creer_compte": "إنشاء حساب",
        "mentions": "الإشعارات القانونية",
        "redacteur": "محرر العقود",
        "premier_pas": "الخطوة الأولى",
        "pack_heritier": "حزمة الورثة",
        "checklist_mre": "قائمة مغاربة العالم",
        "controleur": "مراقب الوثائق",
        "hero_sub": "اعرف حقك قبل أن ترى محامياً : بالنصوص الرسمية، مادة بمادة.",
        "hero_placeholder": "اكتب مشكلتك كما ترويها... (مثال : مالك السكن يطلب 3 أشهر كضمان)",
        "chercher": "ابحث",
        "ex1": "الضمان والكراء",
        "ex2": "الطرد من الشغل",
        "ex3": "الوكالة والإرث",
        "hero_note": "بالدارجة أو العربية أو الفرنسية : ميزان يجيبك بالنص القانوني الدقيق.",
        "hero_titre": "اعرف حقك قبل أن تحتاج محامياً.",
        "apercu_titre": "معاينة جواب 8 نقاط",
        "apercu_question": "مالك السكن يريد إخراجي دون سبب، ماذا أفعل ؟",
        "apercu_loi": "القانون 67-12 حول كراء السكن | أجل الإشعار : شهران",
        "point1_titre": "1. ما يقوله القانون :",
        "point1_texte": "لا يمكن إخراج المكتري دون سبب قانوني (حاجة شخصية، عدم الأداء، أشغال).",
        "point2_titre": "2. الوثائق التي تحتاجها :",
        "point2_texte": "عقد الكراء، وصولات الكراء، إنذار بواسطة مفوض قضائي.",
        "point3_titre": "3. صوت بالدارجة (جمال) :",
        "point3_texte": "استمع إلى الشرح الصوتي",
        "ecouter": "استمع",
        "jarreb": "جرّب :",
        "plus_autres": "+ 5 نقاط أخرى (آجال، محكمة، طعون...)",
        "verifie_bo": "موثق sgg.gov.ma",

        "apercus": [
            {
                "question": "الضمان (مبلغ التأمين) : ما الحد الأقصى ؟ ومتى يُرجع ؟",
                "loi": "القانون 67-12 حول كراء السكن | الضمان : شهران كحد أقصى",
                "bo": "الجريدة الرسمية عدد 6208 | المادة 20",
                "point1": "لا يمكن أن يتجاوز مبلغ الضمان واجب شهرين من الكراء. ويجب إرجاعه في أجل أقصاه شهر ابتداء من تاريخ إرجاع المحل، مع خصم المبالغ المستحقة المثبتة قانوناً.",
                "point2": "عقد الكراء، وصولات الكراء، محضر حالة المحل عند الخروج، إثباتات المبالغ المستحقة.",
            },
            {
                "question": "مشغّلي يريد طردي : ما المسطرة التي يجب اتباعها ؟",
                "loi": "مدونة الشغل (القانون 65-99) | أجل الإشعار إجباري، ما عدا الخطأ الجسيم",
                "bo": "الجريدة الرسمية عدد 5167 | المادة 43",
                "point1": "لإنهاء عقد غير محدد المدة، يجب على المشغّل احترام أجل الإشعار، الذي لا يمكن أن يقل عن 8 أيام. وتحدد مدته حسب فئتك وأقدميتك، وفق الحد الأدنى المقرر بمرسوم.",
                "point2": "عقد الشغل، كشوف الأجرة، رسالة الطرد، إثباتات الأقدمية والمسطرة المتبعة.",
            },
            {
                "question": "أعيش في الخارج : كيف أُسوّي تركة في المغرب دون أن أسافر ؟",
                "loi": "مدونة الأسرة (القانون 70-03) | القسمة بعد أداء ديون المتوفى",
                "bo": "الجريدة الرسمية عدد 5184 | مدونة الأسرة",
                "point1": "تفتح التركة بوفاة صاحبها. وتُؤدى ديون المتوفى قبل القسمة، التي تتم بعد ذلك وفق مدونة الأسرة.",
                "point2": "شهادة الوفاة، عقد الإراثة، وكالة مصادق عليها في القنصلية، سندات ملكية العقارات.",
            },
        ],
        "onglet_citoyen": "مواطن",
        "onglet_avocat": "محامٍ",
        "onglet_mre": "مغاربة العالم",
        "hero_stats": "10 225 سؤالاً في المجموعة · 100 مجال جاهز",
        "entree_titre": "اختر مدخلك",
        "domaines_titre": "المجالات المائة",
        "domaines_placeholder": "العمل، الكراء، الأسرة، الجمارك...",
        "questions": "سؤالاً",
    },
    "dar": {
        "teste": "ختار الفضاء ديالك :",
        "citoyen": "أنا مواطن",
        "avocat": "أنا محامي",
        "mre": "أنا من مغاربة العالم",
        "accueil": "اللول",
        "recherche": "البحث",
        "outils": "الأدوات العملية",
        "bibliotheque": "المكتبة",
        "fonctionnalites": "الخدمات",
        "modeles": "النماذج",
        "essai_citoyen": "فضاء المواطن",
        "essai_avocat": "فضاء المحامي",
        "abonnement": "الاشتراك",
        "trouver": "قلّب على محامي",
        "mon_compte": "الحساب ديالي",
        "deconnexion": "خرج",
        "connexion": "دخل",
        "creer_compte": "حل حساب",
        "mentions": "الإشعارات القانونية",
        "redacteur": "محرر العقود",
        "premier_pas": "الخطوة اللولة",
        "pack_heritier": "حزمة الورثة",
        "checklist_mre": "قائمة مغاربة العالم",
        "controleur": "مراقب الوثائق",
        "hero_sub": "عرف حقك قبل ما تشوف محامي : بالنصوص الرسمية، مادة بمادة.",
        "hero_placeholder": "كتب المشكل ديالك كيفما كتعاودو... (مثال : مول الدار كيطلب 3 شهور ديال الضمان)",
        "chercher": "قلّب",
        "ex1": "الضمان والكراء",
        "ex2": "الطرد من الخدمة",
        "ex3": "الوكالة والورث",
        "hero_note": "بالدارجة ولا العربية ولا الفرنسية : ميزان كيجاوبك بالنص القانوني المضبوط.",
        "hero_titre": "عرف حقك قبل ما تحتاج محامي.",
        "apercu_titre": "معاينة جواب 8 نقاط",
        "apercu_question": "مول الكراء بغى يخرجني بلا سبب، شنو ندير ؟",
        "apercu_loi": "القانون 67-12 ديال كراء السكن | أجل الإشعار : شهرين",
        "point1_titre": "1. شنو كيقول القانون :",
        "point1_texte": "المكتري ما يمكنش يخرج بلا سبب قانوني (حاجة شخصية، ما خلصش، أشغال).",
        "point2_titre": "2. الوراق لي خاصك :",
        "point2_texte": "عقد الكراء، وصولات الكراء، إنذار بالمفوض القضائي.",
        "point3_titre": "3. صوت بالدارجة (جمال) :",
        "point3_texte": "سمع الشرح الصوتي",
        "ecouter": "سمع",
        "jarreb": "جرّب :",
        "plus_autres": "+ 5 نقاط خرين (آجال، محكمة، طعون...)",
        "verifie_bo": "موثق sgg.gov.ma",
        "apercus": [
            {
                "question": "الضمان ديال الكراء : شحال الحد الأقصى ؟ وإمتى كيرجع ؟",
                "loi": "القانون 67-12 ديال كراء السكن | الضمان : شهرين كحد أقصى",
                "bo": "الجريدة الرسمية عدد 6208 | المادة 20",
                "point1": "الضمان ما يمكنش يفوت شهرين ديال الكراء. خاصو يرجع ليك ف شهر واحد مور ما ترد السوارث، ناقصين غير الفلوس لي بصح عليك ومثبتين بالقانون.",
                "point2": "عقد الكراء، وصولات الكراء، محضر حالة الدار ملي خرجتي، الإثباتات ديال الفلوس لي عليك.",
            },
            {
                "question": "الخدام بغى يطردني : شنو هي المسطرة لي خاصو يتبع ؟",
                "loi": "مدونة الشغل (القانون 65-99) | أجل الإشعار إجباري، إلا ف حالة الخطأ الجسيم",
                "bo": "الجريدة الرسمية عدد 5167 | المادة 43",
                "point1": "باش يفسخ عقد غير محدد المدة، المشغّل خاصو يحترم أجل الإشعار، لي ما يمكنش يقل على 8 أيام. المدة ديالو كتعتمد على الفئة ديالك والأقدمية ديالك، حسب الحد الأدنى لي مقرر بمرسوم.",
                "point2": "عقد الشغل، كشوف الخلاص، رسالة الطرد، الإثباتات ديال الأقدمية والمسطرة لي تبع.",
            },
            {
                "question": "عايش ف الخارج : كيفاش نسوي الورث ف المغرب بلا ما نسافر ؟",
                "loi": "مدونة الأسرة (القانون 70-03) | القسمة من بعد ما يتخلصو ديون الميت",
                "bo": "الجريدة الرسمية عدد 5184 | مدونة الأسرة",
                "point1": "الورث كيتحل ملي كيموت صاحبها. الديون ديال الميت خاصها تتخلص قبل القسمة، لي كتم من بعد حسب مدونة الأسرة.",
                "point2": "شهادة الوفاة، عقد الإراثة، وكالة مصادق عليها ف القنصلية، سندات الملكية ديال الديور والأراضي.",
            },
        ],
        "onglet_citoyen": "مواطن",
        "onglet_avocat": "محامي",
        "onglet_mre": "مغاربة العالم",
        "hero_stats": "10 225 سؤال في المجموعة · 100 مجال واجد",
        "entree_titre": "ختار الدخلة ديالك",
        "domaines_titre": "100 مجال",
        "domaines_placeholder": "الخدمة، الكراء، العائلة، الديوانة...",
        "questions": "سؤال",
    },
    "en": {
        "teste": "Choose your space:",
        "citoyen": "I am a citizen",
        "avocat": "I am a lawyer",
        "mre": "I am an MRE",
        "accueil": "Home",
        "bibliotheque": "Library",
        "fonctionnalites": "Features",
        "modeles": "Templates",
        "essai_citoyen": "Citizen space",
        "essai_avocat": "Lawyer space",
        "abonnement": "Subscription",
        "trouver": "Find a lawyer",
        "mon_compte": "My account",
        "deconnexion": "Log out",
        "connexion": "Log in",
        "creer_compte": "Create an account",
        "mentions": "Legal notices",
        "redacteur": "Document drafter",
        "premier_pas": "First step",
        "pack_heritier": "Heir pack",
        "checklist_mre": "MRE checklist",
        "controleur": "Document checker",
        "hero_sub": "Know your right before seeing a lawyer: with official texts, cited article by article.",
        "hero_placeholder": "Write your problem as you would tell it... (e.g. my landlord asks for 3 months deposit)",
        "chercher": "Search",
        "ex1": "Deposit & Rent",
        "ex2": "Dismissal",
        "ex3": "Power of Attorney & Inheritance",
        "hero_note": "In Darija, Arabic or French: Mizane answers with the exact legal text.",
        "hero_titre": "Know your right before you need a lawyer.",
        "apercu_titre": "8-POINT ANSWER PREVIEW",
        "apercu_question": "My landlord wants me out without a reason, what can I do?",
        "apercu_loi": "Law 67-12 on residential leases | Notice period: 2 months",
        "point1_titre": "1. What the law says:",
        "point1_texte": "The tenant cannot be evicted without a legal reason (personal need, unpaid rent, works).",
        "point2_titre": "2. Documents to prepare:",
        "point2_texte": "Lease contract, rent receipts, formal notice by bailiff.",
        "point3_titre": "3. Darija audio (Jamal):",
        "point3_texte": "Listen to the voice explanation",
        "ecouter": "Listen",
        "jarreb": "Try:",
        "plus_autres": "+ 5 more points (deadlines, court, appeals...)",
        "verifie_bo": "Verified sgg.gov.ma",
        "apercus": [
            {
                "question": "My rental deposit: how much at most? When is it returned?",
                "loi": "Law 67-12 on residential leases | Deposit: 2 months maximum",
                "bo": "Official Bulletin No. 6208 | Art. 20",
                "point1": "The deposit cannot exceed 2 months of rent. It must be returned within one month after the keys are handed back, minus any sums actually owed, legally proven.",
                "point2": "Lease contract, rent receipts, exit inventory, proof of any sums owed.",
            },
            {
                "question": "My employer wants to dismiss me: what procedure must be followed?",
                "loi": "Labour Code (Law 65-99) | Notice period required, except for serious misconduct",
                "bo": "Official Bulletin No. 5167 | Art. 43",
                "point1": "To end a permanent contract, the employer must respect a notice period, never less than 8 days. Its length depends on your category and seniority, with a minimum set by decree.",
                "point2": "Employment contract, pay slips, dismissal letter, proof of seniority and of the procedure followed.",
            },
            {
                "question": "I live abroad: how do I settle an inheritance in Morocco without travelling?",
                "loi": "Family Code (Law 70-03) | Sharing after the deceased's debts are paid",
                "bo": "Official Bulletin No. 5184 | Family Code",
                "point1": "The succession opens upon death. The deceased's debts are paid before the sharing, which then follows the Family Code.",
                "point2": "Death certificate, inheritance deed, power of attorney legalised at the consulate, property titles.",
            },
        ],
        "onglet_citoyen": "Citizen",
        "onglet_avocat": "Lawyer",
        "onglet_mre": "MRE",
        "hero_stats": "10,225 corpus questions · 100 domains ready",
        "entree_titre": "Choose your entry",
        "domaines_titre": "The 100 domains",
        "domaines_placeholder": "Work, lease, family, customs...",
        "questions": "questions",
    },
}


TRADUCTIONS_ACCUEIL = {
    "Ton problème": {"ar": "مشكلتك", "dar": "المشكل ديالك", "en": "Your problem"},
    "domaines": {"ar": "مجالاً", "dar": "مجال", "en": "domains"},
    "questions du corpus": {"ar": "سؤالاً في المجموعة", "dar": "سؤال في المجموعة", "en": "corpus questions"},
    "points par réponse": {"ar": "نقاط في كل جواب", "dar": "نقاط في كل جواب", "en": "points per answer"},
    "sources citées": {"ar": "مصادر مذكورة", "dar": "مصادر مذكورة", "en": "cited sources"},
    "Teste Mizane comme": {"ar": "جرّب ميزان بصفتك", "dar": "جرّب ميزان بحال", "en": "Try Mizane as"},
    "Le même Mizane, trois parcours : citoyen, avocat ou Marocain du monde.": {"ar": "ميزان واحد، ثلاثة مسارات : مواطن، محامٍ أو مغربي من العالم.", "dar": "ميزان واحد، ثلاثة ديال المسارات : مواطن، محامي ولا مغربي من العالم.", "en": "One Mizane, three paths: citizen, lawyer or Moroccan abroad."},
    "Parcours guidés, réponses en 8 points, étapes et documents à préparer.": {"ar": "مسارات موجهة، أجوبة في 8 نقاط، مراحل ووثائق للتحضير.", "dar": "مسارات موجهة، أجوبة في 8 نقاط، مراحل ووثائق تحضرهم.", "en": "Guided paths, 8-point answers, steps and documents to prepare."},
    "Commencer mon parcours": {"ar": "ابدأ مساري", "dar": "بدا المسار ديالي", "en": "Start my path"},
    "Cockpit avocat, dossiers, délais, vérification et outils de travail.": {"ar": "مكتب المحامي، الملفات، الآجال، التحقق وأدوات العمل.", "dar": "مكتب المحامي، الملفات، الآجال، التحقق وأدوات الخدمة.", "en": "Lawyer cockpit, files, deadlines, verification and work tools."},
    "Ouvrir l'espace avocat": {"ar": "افتح فضاء المحامي", "dar": "حل فضاء المحامي", "en": "Open the lawyer space"},
    "Parcours spécial Marocains du monde : consulat, procuration, immobilier, succession.": {"ar": "مسار خاص بمغاربة العالم : القنصلية، الوكالة، العقار، الإرث.", "dar": "مسار خاص بمغاربة العالم : القنصلية، الوكالة، العقار، الإرث.", "en": "Special path for Moroccans abroad: consulate, power of attorney, property, succession."},
    "Ouvrir le parcours MRE": {"ar": "افتح مسار مغاربة العالم", "dar": "حل مسار مغاربة العالم", "en": "Open the MRE path"},
    "Tout Mizane, de A à Z": {"ar": "ميزان كامل، من الأول إلى الأخير", "dar": "ميزان كامل، من اللول حتى اللخر", "en": "All Mizane, from A to Z"},
    "Chaque entrée mène à un écran réel de la plateforme.": {"ar": "كل مدخل يؤدي إلى شاشة حقيقية في المنصة.", "dar": "كل دخلة كتوصل لشاشة حقيقية في المنصة.", "en": "Each entry leads to a real platform screen."},
    "Recherche juridique": {"ar": "البحث القانوني", "dar": "البحث القانوني", "en": "Legal search"},
    "Question libre, réponse en 8 points, sources au Bulletin officiel.": {"ar": "سؤال حر، جواب في 8 نقاط، مصادر من الجريدة الرسمية.", "dar": "سؤال حر، جواب في 8 نقاط، مصادر من الجريدة الرسمية.", "en": "Free question, 8-point answer, Official Bulletin sources."},
    "Bibliothèque des 100 domaines": {"ar": "مكتبة المجالات المائة", "dar": "مكتبة 100 مجال", "en": "Library of the 100 domains"},
    "10 225 questions du corpus, domaine par domaine.": {"ar": "10 225 سؤالاً في المجموعة، مجالاً بمجال.", "dar": "10 225 سؤال في المجموعة، مجال بمجال.", "en": "10,225 corpus questions, domain by domain."},
    "Vérificateur": {"ar": "المدقق", "dar": "المدقق", "en": "Checker"},
    "Contrôle guidé, sans pièce ni conclusion imposée.": {"ar": "مراقبة موجهة، دون وثيقة أو خلاصة مفروضة.", "dar": "مراقبة موجهة، بلا وثيقة ولا خلاصة مفروضة.", "en": "Guided check, with no imposed document or conclusion."},
    "Calculateurs": {"ar": "الحاسبات", "dar": "الحاسبات", "en": "Calculators"},
    "Délais et indemnités, avec les règles de calcul affichées.": {"ar": "الآجال والتعويضات، مع قواعد الحساب المعروضة.", "dar": "الآجال والتعويضات، مع قواعد الحساب باينين.", "en": "Deadlines and compensation, with calculation rules shown."},
    "Alertes de délais": {"ar": "تنبيهات الآجال", "dar": "تنبيهات الآجال", "en": "Deadline alerts"},
    "Suivi des échéances et alertes avant expiration.": {"ar": "تتبع الاستحقاقات والتنبيه قبل الانتهاء.", "dar": "تتبع الاستحقاقات والتنبيه قبل ما يسالي الأجل.", "en": "Track due dates and get alerts before expiry."},
    "Coffre de pièces": {"ar": "خزنة الوثائق", "dar": "خزنة الوثائق", "en": "Document vault"},
    "Dépose et retrouve tes pièces en sécurité.": {"ar": "أودع واسترجع وثائقك بأمان.", "dar": "حط ورجع الوثائق ديالك بأمان.", "en": "Store and retrieve your documents safely."},
    "Tribunal compétent": {"ar": "المحكمة المختصة", "dar": "المحكمة المختصة", "en": "Competent court"},
    "Trouve le tribunal et prépare ton audience.": {"ar": "اعثر على المحكمة وحضّر جلستك.", "dar": "لقى المحكمة وحضر الجلسة ديالك.", "en": "Find the court and prepare your hearing."},
    "Voix": {"ar": "الصوت", "dar": "الصوت", "en": "Voice"},
    "Pose ta question à voix haute, écoute la réponse.": {"ar": "اطرح سؤالك بصوت عالٍ واسمع الجواب.", "dar": "سول بصوت عالي وسمع الجواب.", "en": "Ask aloud and listen to the answer."},
    "Traducteur d'actes": {"ar": "مترجم العقود", "dar": "مترجم العقود", "en": "Deed translator"},
    "Traduction des actes et termes juridiques.": {"ar": "ترجمة العقود والمصطلحات القانونية.", "dar": "ترجمة العقود والمصطلحات القانونية.", "en": "Translation of deeds and legal terms."},
    "Vérification QR au BO": {"ar": "التحقق QR في الجريدة الرسمية", "dar": "التحقق QR في الجريدة الرسمية", "en": "BO QR verification"},
    "Contrôle public d'une référence au Bulletin officiel.": {"ar": "مراقبة عمومية لمرجع في الجريدة الرسمية.", "dar": "مراقبة عمومية لمرجع في الجريدة الرسمية.", "en": "Public check of an Official Bulletin reference."},
    "Modèles d'actes": {"ar": "نماذج العقود", "dar": "نماذج العقود", "en": "Deed templates"},
    "Mise en demeure, requête, conclusions, mémoire en défense.": {"ar": "إنذار، طلب، مذكرات، مذكرة دفاع.", "dar": "إنذار، طلب، مذكرات، مذكرة دفاع.", "en": "Formal notice, petition, submissions, defence brief."},
    "Liste neutre des avocats au justificatif vérifié.": {"ar": "قائمة محايدة للمحامين ذوي الإثبات المتحقق منه.", "dar": "لائحة محايدة ديال المحامين لي الإثبات ديالهم متحقق منو.", "en": "Neutral list of lawyers with verified credentials."},
    "Cockpit avocat": {"ar": "مكتب المحامي", "dar": "مكتب المحامي", "en": "Lawyer cockpit"},
    "Dossiers, délais, veille et outils de travail de l'avocat.": {"ar": "الملفات، الآجال، اليقظة وأدوات عمل المحامي.", "dar": "الملفات، الآجال، اليقظة وأدوات خدمة المحامي.", "en": "Files, deadlines, monitoring and lawyer work tools."},
    "Parcours MRE": {"ar": "مسار مغاربة العالم", "dar": "مسار مغاربة العالم", "en": "MRE path"},
    "Marocains du monde : consulat, procuration, immobilier, succession.": {"ar": "مغاربة العالم : القنصلية، الوكالة، العقار، الإرث.", "dar": "مغاربة العالم : القنصلية، الوكالة، العقار، الإرث.", "en": "Moroccans abroad: consulate, power of attorney, property, succession."},
    "Mon historique": {"ar": "سجلي", "dar": "السجل ديالي", "en": "My history"},
    "Tes parcours et réponses déjà consultés.": {"ar": "مساراتك وأجوبتك التي اطلعت عليها.", "dar": "المسارات والأجوبة لي شفتي قبل.", "en": "Your paths and answers already viewed."},
    "Mes favoris": {"ar": "مفضلاتي", "dar": "المفضلة ديالي", "en": "My favourites"},
    "Tes questions gardées à portée de main.": {"ar": "أسئلتك المحفوظة في متناول يدك.", "dar": "الأسئلة ديالك محفوظة وقريبة ليك.", "en": "Your saved questions close at hand."},
    "Urgence et parcours": {"ar": "الطوارئ والمسارات", "dar": "الطوارئ والمسارات", "en": "Emergency and paths"},
    "Quand ça arrive maintenant": {"ar": "عندما يحدث الآن", "dar": "ملي كيوقع دابا", "en": "When it happens now"},
    "Les entrées d'urgence et de parcours de la maquette, reliées aux écrans réels.": {"ar": "مداخل الطوارئ والمسارات مرتبطة بالشاشات الحقيقية.", "dar": "دخلات الطوارئ والمسارات مربوطين بالشاشات الحقيقية.", "en": "Emergency and path entries linked to real screens."},
    "5 fiches SOS vérifiées, réflexes immédiats.": {"ar": "5 بطاقات SOS متحقق منها، ردود فورية.", "dar": "5 بطاقات SOS متحقق منها، ردود فورية.", "en": "5 verified SOS sheets, immediate reflexes."},
    "Mode crise": {"ar": "وضع الأزمة", "dar": "وضع الأزمة", "en": "Crisis mode"},
    "J'ai un problème maintenant : trois étapes fixes, sans détour.": {"ar": "لدي مشكلة الآن : ثلاث مراحل ثابتة، دون التفاف.", "dar": "عندي مشكل دابا : ثلاثة ديال المراحل ثابتين، بلا دورة.", "en": "I have a problem now: three fixed steps, no detour."},
    "Diagnostic unifié": {"ar": "التشخيص الموحد", "dar": "التشخيص الموحد", "en": "Unified diagnosis"},
    "Un seul parcours, de la première question au dossier.": {"ar": "مسار واحد، من أول سؤال إلى الملف.", "dar": "مسار واحد، من أول سؤال حتى الملف.", "en": "One path, from first question to file."},
    "WhatsApp guidée et voix": {"ar": "واتساب موجه والصوت", "dar": "واتساب موجه والصوت", "en": "Guided WhatsApp and voice"},
    "Le même parcours en 5 étapes à choix, activation WhatsApp après la société.": {"ar": "نفس المسار في 5 مراحل بالاختيار، تفعيل واتساب بعد الشركة.", "dar": "نفس المسار في 5 مراحل بالاختيار، تفعيل واتساب بعد الشركة.", "en": "Same path in 5 choice steps, WhatsApp activation after the company."},
    "Teste Mizane comme citoyen, parcours guidés.": {"ar": "جرّب ميزان كمواطن، مسارات موجهة.", "dar": "جرّب ميزان كمواطن، مسارات موجهة.", "en": "Try Mizane as a citizen, guided paths."},
    "Teste Mizane comme avocat, cockpit et dossiers.": {"ar": "جرّب ميزان كمحامٍ، المكتب والملفات.", "dar": "جرّب ميزان كمحامي، المكتب والملفات.", "en": "Try Mizane as a lawyer, cockpit and files."},
    "Dossier et preuves": {"ar": "الملف والأدلة", "dar": "الملف والأدلة", "en": "File and evidence"},
    "Préparer, prouver, transmettre": {"ar": "التحضير، الإثبات، الإرسال", "dar": "التحضير، الإثبات، الإرسال", "en": "Prepare, prove, send"},
    "Pacte, Miroir, passeports, coffre et pièces du dossier.": {"ar": "الاتفاق، المرآة، الجوازات، الخزنة ووثائق الملف.", "dar": "الاتفاق، المرآة، الجوازات، الخزنة ووثائق الملف.", "en": "Pact, Mirror, passports, vault and file documents."},
    "Fiche de rappel légal avant le tribunal.": {"ar": "بطاقة تذكير قانوني قبل المحكمة.", "dar": "بطاقة تذكير قانوني قبل المحكمة.", "en": "Legal reminder sheet before court."},
    "Arguments probables et réponses préparées dans le parcours.": {"ar": "حجج محتملة وأجوبة محضرة في المسار.", "dar": "حجج محتملة وأجوبة محضرة في المسار.", "en": "Likely arguments and prepared answers in the path."},
    "Passeport Juridique Familial et MRE": {"ar": "الجواز القانوني العائلي ومغاربة العالم", "dar": "الجواز القانوني العائلي ومغاربة العالم", "en": "Family and MRE legal passport"},
    "Situation familiale, succession et documents depuis l'étranger.": {"ar": "الوضع العائلي، الإرث والوثائق من الخارج.", "dar": "الوضع العائلي، الإرث والوثائق من الخارج.", "en": "Family situation, succession and documents from abroad."},
    "Tes faits et tes pièces, en ordre, au coffre.": {"ar": "وقائعك ووثائقك، مرتبة، في الخزنة.", "dar": "الوقائع والوثائق ديالك، مرتبين، في الخزنة.", "en": "Your facts and documents, in order, in the vault."},
    "Dépôt de document F0": {"ar": "إيداع وثيقة F0", "dar": "إيداع وثيقة F0", "en": "F0 document deposit"},
    "Dépose une pièce pour lecture et classement.": {"ar": "أودع وثيقة للقراءة والتصنيف.", "dar": "حط وثيقة للقراءة والتصنيف.", "en": "Deposit a document for reading and filing."},
    "Contrôle public d'une référence officielle.": {"ar": "مراقبة عمومية لمرجع رسمي.", "dar": "مراقبة عمومية لمرجع رسمي.", "en": "Public check of an official reference."},
    "Traducteur d'actes par photo": {"ar": "مترجم العقود بالصورة", "dar": "مترجم العقود بالتصويرة", "en": "Photo deed translator"},
    "Détecteur de clauses et traduction des actes.": {"ar": "كاشف البنود وترجمة العقود.", "dar": "كاشف البنود وترجمة العقود.", "en": "Clause detector and deed translation."},
    "Modèles de lettres et d'actes": {"ar": "نماذج الرسائل والعقود", "dar": "نماذج الرسائل والعقود", "en": "Letter and deed templates"},
    "Communauté et avocats": {"ar": "المجتمع والمحامون", "dar": "المجتمع والمحامون", "en": "Community and lawyers"},
    "Idées, bourse et avocats vérifiés": {"ar": "الأفكار، البورصة والمحامون المتحقق منهم", "dar": "الأفكار، البورصة والمحامون المتحقق منهم", "en": "Ideas, exchange and verified lawyers"},
    "Les murs Mizane et l'entrée avocat, sans classement payant.": {"ar": "جدران ميزان ومدخل المحامي، دون ترتيب مدفوع.", "dar": "جدران ميزان ودخلة المحامي، بلا ترتيب مدفوع.", "en": "Mizane walls and lawyer entry, with no paid ranking."},
    "Boîte à Idées Mizane": {"ar": "صندوق أفكار ميزان", "dar": "صندوق أفكار ميزان", "en": "Mizane Ideas Box"},
    "Sondo9 L'afkar : examen à 15 votes, priorité à 50.": {"ar": "صندوق الأفكار : فحص عند 15 صوتاً، أولوية عند 50.", "dar": "صندوق الأفكار : فحص عند 15 صوت، أولوية عند 50.", "en": "Ideas Box: review at 15 votes, priority at 50."},
    "Bourse aux Jurisprudences": {"ar": "بورصة الاجتهادات", "dar": "بورصة الاجتهادات", "en": "Case law exchange"},
    "Jurisprudences et tactiques, avocats seulement.": {"ar": "اجتهادات وتكتيكات، للمحامين فقط.", "dar": "اجتهادات وتكتيكات، غير للمحامين.", "en": "Case law and tactics, lawyers only."},
    "Dossiers, délais, veille et outils de travail.": {"ar": "الملفات، الآجال، اليقظة وأدوات العمل.", "dar": "الملفات، الآجال، اليقظة وأدوات الخدمة.", "en": "Files, deadlines, monitoring and work tools."},
    "Veille et qualité": {"ar": "اليقظة والجودة", "dar": "اليقظة والجودة", "en": "Monitoring and quality"},
    "Quand la loi change": {"ar": "عندما يتغير القانون", "dar": "ملي كيتبدل القانون", "en": "When the law changes"},
    "Veille BO, alertes d'impact, avant-après et validation en plateforme.": {"ar": "يقظة الجريدة الرسمية، تنبيهات الأثر، قبل وبعد والتحقق في المنصة.", "dar": "يقظة الجريدة الرسمية، تنبيهات الأثر، قبل وبعد والتحقق في المنصة.", "en": "BO monitoring, impact alerts, before-after and platform validation."},
    "Alerte d'impact": {"ar": "تنبيه الأثر", "dar": "تنبيه الأثر", "en": "Impact alert"},
    "Quand la loi change, ton dossier est prévenu.": {"ar": "عندما يتغير القانون، يتم تنبيه ملفك.", "dar": "ملي كيتبدل القانون، الملف ديالك كيتعلم.", "en": "When the law changes, your file is notified."},
    "Nouveautés BO détectées et publication contrôlée.": {"ar": "جديد الجريدة الرسمية المكتشف والنشر المراقب.", "dar": "جديد الجريدة الرسمية المكتشف والنشر المراقب.", "en": "Detected BO updates and controlled publication."},
    "Validation BO en plateforme": {"ar": "التحقق من الجريدة الرسمية في المنصة", "dar": "التحقق من الجريدة الرسمية في المنصة", "en": "BO validation in platform"},
    "Lot J : validation humaine avant publication.": {"ar": "الحصة J : تحقق بشري قبل النشر.", "dar": "الحصة J : تحقق بشري قبل النشر.", "en": "Lot J: human validation before publication."},
    "Avant-après": {"ar": "قبل وبعد", "dar": "قبل وبعد", "en": "Before-after"},
    "Voir exactement ce que la loi a changé, avec les sources.": {"ar": "رؤية ما غيّره القانون بالضبط، مع المصادر.", "dar": "تشوف شنو بدل القانون بالضبط، مع المصادر.", "en": "See exactly what the law changed, with sources."},
    "Paiements P0": {"ar": "مدفوعات P0", "dar": "مدفوعات P0", "en": "P0 payments"},
    "Webhook, reçu et Mobile Money, prix TTC affichés.": {"ar": "ويبهوك، وصل وMobile Money، أسعار شاملة الضريبة معروضة.", "dar": "ويبهوك، وصل وMobile Money، أسعار شاملة الضريبة باينين.", "en": "Webhook, receipt and Mobile Money, tax-included prices shown."},
    "BO, SMS, WhatsApp et CMI prêts au branchement.": {"ar": "الجريدة الرسمية، SMS، واتساب وCMI جاهزة للربط.", "dar": "الجريدة الرسمية، SMS، واتساب وCMI واجدين للربط.", "en": "BO, SMS, WhatsApp and CMI ready to connect."},
    "Mizane en 3 temps": {"ar": "ميزان في 3 مراحل", "dar": "ميزان في 3 مراحل", "en": "Mizane in 3 stages"},
    "Lancement, Phase 4, Phase 5": {"ar": "الإطلاق، المرحلة 4، المرحلة 5", "dar": "الإطلاق، المرحلة 4، المرحلة 5", "en": "Launch, Phase 4, Phase 5"},
    "Le sommaire des phases et les lots, reliés aux écrans réels.": {"ar": "ملخص المراحل والحصص، مرتبطة بالشاشات الحقيقية.", "dar": "ملخص المراحل والحصص، مربوطين بالشاشات الحقيقية.", "en": "Phase summary and lots, linked to real screens."},
    "100 domaines complets": {"ar": "100 مجال كامل", "dar": "100 مجال كامل", "en": "100 complete domains"},
    "Bibliothèque des textes et parcours des 100 domaines.": {"ar": "مكتبة النصوص ومسارات المجالات المائة.", "dar": "مكتبة النصوص ومسارات 100 مجال.", "en": "Text library and paths for the 100 domains."},
    "Lots MRE": {"ar": "حصص مغاربة العالم", "dar": "حصص مغاربة العالم", "en": "MRE lots"},
    "Badges, filtrage, succession et documents depuis l'étranger.": {"ar": "شارات، تصفية، إرث ووثائق من الخارج.", "dar": "شارات، تصفية، إرث ووثائق من الخارج.", "en": "Badges, filtering, succession and documents from abroad."},
    "Lot F : documents déposés": {"ar": "الحصة F : الوثائق المودعة", "dar": "الحصة F : الوثائق المودعة", "en": "Lot F: deposited documents"},
    "Lecture des documents déposés.": {"ar": "قراءة الوثائق المودعة.", "dar": "قراءة الوثائق المودعة.", "en": "Reading deposited documents."},
    "Lots G à J": {"ar": "الحصص G إلى J", "dar": "الحصص G حتى J", "en": "Lots G to J"},
    "Liens juridiques, couche pages, V2 et validation BO.": {"ar": "روابط قانونية، طبقة الصفحات، V2 والتحقق من الجريدة الرسمية.", "dar": "روابط قانونية، طبقة الصفحات، V2 والتحقق من الجريدة الرسمية.", "en": "Legal links, page layer, V2 and BO validation."},
    "Situations fréquentes": {"ar": "حالات متكررة", "dar": "حالات متكررة", "en": "Frequent situations"},
    "Commencer par ton problème": {"ar": "ابدأ بمشكلتك", "dar": "بدا بالمشكل ديالك", "en": "Start with your problem"},
    "Choisis une situation proche de la tienne, ou écris ton problème dans la recherche.": {"ar": "اختر حالة قريبة من حالتك، أو اكتب مشكلتك في البحث.", "dar": "ختار حالة قريبة لحالتك، ولا كتب المشكل ديالك في البحث.", "en": "Choose a situation close to yours, or write your problem in search."},
    "Ouvrir la recherche": {"ar": "افتح البحث", "dar": "حل البحث", "en": "Open search"},
    "Bail": {"ar": "الكراء", "dar": "الكراء", "en": "Lease"},
    "Caution et location": {"ar": "الضمان والكراء", "dar": "الضمان والكراء", "en": "Deposit and rental"},
    "Montant, restitution, état des lieux": {"ar": "المبلغ، الإرجاع، محضر المعاينة", "dar": "المبلغ، الإرجاع، محضر المعاينة", "en": "Amount, refund, inventory"},
    "Travail": {"ar": "الشغل", "dar": "الخدمة", "en": "Work"},
    "Licenciement": {"ar": "الطرد", "dar": "الطرد", "en": "Dismissal"},
    "Procédure, délais, documents": {"ar": "المسطرة، الآجال، الوثائق", "dar": "المسطرة، الآجال، الوثائق", "en": "Procedure, deadlines, documents"},
    "Achat": {"ar": "الشراء", "dar": "الشراء", "en": "Purchase"},
    "Produit défectueux": {"ar": "منتوج معيب", "dar": "منتوج معيب", "en": "Defective product"},
    "Garantie, recours, délais": {"ar": "الضمان، الطعن، الآجال", "dar": "الضمان، الطعن، الآجال", "en": "Warranty, remedy, deadlines"},
    "Route": {"ar": "الطريق", "dar": "الطريق", "en": "Road"},
    "Accident de circulation": {"ar": "حادثة سير", "dar": "حادثة سير", "en": "Traffic accident"},
    "Constat, assurance, indemnisation": {"ar": "المعاينة، التأمين، التعويض", "dar": "المعاينة، التأمين، التعويض", "en": "Report, insurance, compensation"},
    "Police": {"ar": "الشرطة", "dar": "الشرطة", "en": "Police"},
    "Contrôle et documents": {"ar": "المراقبة والوثائق", "dar": "المراقبة والوثائق", "en": "Check and documents"},
    "Droits, pièces, recours": {"ar": "الحقوق، الوثائق، الطعن", "dar": "الحقوق، الوثائق، الطعن", "en": "Rights, documents, remedy"},
    "Famille": {"ar": "العائلة", "dar": "العائلة", "en": "Family"},
    "Succession": {"ar": "الإرث", "dar": "الإرث", "en": "Succession"},
    "Héritage, pièces, étapes": {"ar": "الإرث، الوثائق، المراحل", "dar": "الإرث، الوثائق، المراحل", "en": "Inheritance, documents, steps"},
    "Comment Mizane répond": {"ar": "كيف يجيب ميزان", "dar": "كيفاش كيجاوب ميزان", "en": "How Mizane answers"},
    "Le parcours, dans l'ordre": {"ar": "المسار، بالترتيب", "dar": "المسار، بالترتيب", "en": "The path, in order"},
    "Chaque parcours suit les étapes de la réponse vérifiée du corpus, puis donne la réponse complète en 8 points.": {"ar": "كل مسار يتبع مراحل الجواب المتحقق منه في المجموعة، ثم يعطي الجواب الكامل في 8 نقاط.", "dar": "كل مسار كيتبع مراحل الجواب المتحقق منو في المجموعة، ومن بعد كيعطي الجواب الكامل في 8 نقاط.", "en": "Each path follows the verified corpus answer steps, then gives the full 8-point answer."},
    "Décris ta situation": {"ar": "صف حالتك", "dar": "وصف الحالة ديالك", "en": "Describe your situation"},
    "Écris ton problème comme tu le raconterais, ou choisis un domaine ci-dessous.": {"ar": "اكتب مشكلتك كما ترويها، أو اختر مجالاً أسفله.", "dar": "كتب المشكل ديالك كيفما كتعاودو، ولا ختار مجال لتحت.", "en": "Write your problem as you would tell it, or choose a domain below."},
    "Mizane retrouve la fiche": {"ar": "ميزان يعثر على البطاقة", "dar": "ميزان كيلقى البطاقة", "en": "Mizane finds the sheet"},
    "La recherche vise une question du corpus. Si rien ne correspond, Mizane le dit.": {"ar": "البحث يستهدف سؤالاً من المجموعة. إذا لم يطابق شيء، يقول ميزان ذلك.", "dar": "البحث كيقلب على سؤال من المجموعة. إلا ما طابق حتى شي حاجة، ميزان كيقولها.", "en": "Search targets a corpus question. If nothing matches, Mizane says so."},
    "Suis les étapes": {"ar": "اتبع المراحل", "dar": "تبع المراحل", "en": "Follow the steps"},
    "Faits, délais, étapes et documents sont présentés dans l'ordre utile.": {"ar": "الوقائع، الآجال، المراحل والوثائق تعرض بالترتيب المفيد.", "dar": "الوقائع، الآجال، المراحل والوثائق كيبانو بالترتيب المفيد.", "en": "Facts, deadlines, steps and documents are shown in useful order."},
    "Vérifie les sources": {"ar": "تحقق من المصادر", "dar": "تحقق من المصادر", "en": "Check the sources"},
    "Les références du Bulletin officiel restent visibles avec la réponse.": {"ar": "مراجع الجريدة الرسمية تبقى ظاهرة مع الجواب.", "dar": "مراجع الجريدة الرسمية كيبقاو باينين مع الجواب.", "en": "Official Bulletin references stay visible with the answer."},
    "Parcours guidé": {"ar": "مسار موجه", "dar": "مسار موجه", "en": "Guided path"},
    "Filtrer les domaines": {"ar": "تصفية المجالات", "dar": "تصفية المجالات", "en": "Filter domains"},
    "Aucun domaine pour le moment.": {"ar": "لا مجال حالياً.", "dar": "حتى مجال دابا.", "en": "No domain for now."},
    "Aucun domaine ne correspond à ce filtre.": {"ar": "لا مجال يطابق هذا المرشح.", "dar": "حتى مجال ما كيطابق هاد المرشح.", "en": "No domain matches this filter."},
    "Un prix clair, avant l'avocat": {"ar": "ثمن واضح، قبل المحامي", "dar": "ثمن واضح، قبل المحامي", "en": "A clear price, before the lawyer"},
    "Citoyens : 149 DH par mois ou 1 499 DH par an. Professionnels : 499, 999 ou 1 999 DH par mois selon le palier.": {"ar": "المواطنون : 149 درهماً في الشهر أو 1 499 درهماً في السنة. المهنيون : 499 أو 999 أو 1 999 درهماً في الشهر حسب المستوى.", "dar": "المواطنين : 149 درهم في الشهر ولا 1 499 درهم في العام. المهنيين : 499 ولا 999 ولا 1 999 درهم في الشهر حسب المستوى.", "en": "Citizens: 149 DH per month or 1,499 DH per year. Professionals: 499, 999 or 1,999 DH per month by tier."},
    "Je suis citoyen": {"ar": "أنا مواطن", "dar": "أنا مواطن", "en": "I am a citizen"},
    "Je suis avocat": {"ar": "أنا محامٍ", "dar": "أنا محامي", "en": "I am a lawyer"},
    "Je suis MRE": {"ar": "أنا من مغاربة العالم", "dar": "أنا من مغاربة العالم", "en": "I am an MRE"},
    "Fonctionnalités": {"ar": "الوظائف", "dar": "الخدمات", "en": "Features"},
    "Trouver un avocat": {"ar": "ابحث عن محامٍ", "dar": "قلّب على محامي", "en": "Find a lawyer"},
    "Bouton SOS : Urgence Droit": {"ar": "زر SOS : طوارئ الحقوق", "dar": "زر SOS : طوارئ الحقوق", "en": "SOS Button: Rights Emergency"},
    "Essai citoyen": {"ar": "تجربة المواطن", "dar": "تجربة المواطن", "en": "Citizen trial"},
    "Essai avocat": {"ar": "تجربة المحامي", "dar": "تجربة المحامي", "en": "Lawyer trial"},
    "Pacte Amiable Pré-Tribunal": {"ar": "الاتفاق الودي قبل المحكمة", "dar": "الاتفاق الودي قبل المحكمة", "en": "Pre-court amicable pact"},
    "Miroir de l'Adversaire": {"ar": "مرآة الخصم", "dar": "مرآة الخصم", "en": "Opponent mirror"},
    "Passeport de preuves": {"ar": "جواز الأدلة", "dar": "جواز الأدلة", "en": "Evidence passport"},
    "Veille BO automatique": {"ar": "يقظة الجريدة الرسمية التلقائية", "dar": "يقظة الجريدة الرسمية التلقائية", "en": "Automatic BO monitoring"},
    "Connecteurs prêts": {"ar": "موصلات جاهزة", "dar": "موصلات واجدين", "en": "Ready connectors"},
    "Abonnement": {"ar": "الاشتراك", "dar": "الاشتراك", "en": "Subscription"},
    "Voir l'abonnement": {"ar": "شاهد الاشتراك", "dar": "شوف الاشتراك", "en": "See subscription"},
}


TRADUCTIONS_DOMAINES = {
    "Accidents du Travail et Maladies Professionnelles": {"ar": "حوادث الشغل والأمراض المهنية", "dar": "حوادث الخدمة والأمراض المهنية", "en": "Work accidents and occupational diseases"},
    "Agriculture et Monde Rural": {"ar": "الفلاحة والعالم القروي", "dar": "الفلاحة والعالم القروي", "en": "Agriculture and rural world"},
    "Aides sociales et RSU": {"ar": "المساعدات الاجتماعية والسجل الاجتماعي الموحد", "dar": "المساعدات الاجتماعية والسجل الاجتماعي الموحد", "en": "Social aid and unified social register"},
    "Animaux Errants": {"ar": "الحيوانات الضالة", "dar": "الحيوانات الضالة", "en": "Stray animals"},
    "Artisanat": {"ar": "الصناعة التقليدية", "dar": "الصناعة التقليدية", "en": "Crafts"},
    "Associations": {"ar": "الجمعيات", "dar": "الجمعيات", "en": "Associations"},
    "Assurances": {"ar": "التأمينات", "dar": "التأمينات", "en": "Insurance"},
    "Auto-entrepreneur et indépendants": {"ar": "المقاول الذاتي والمستقلون", "dar": "المقاول الذاتي والمستقلين", "en": "Self-employed and independents"},
    "Aviation": {"ar": "الطيران", "dar": "الطيران", "en": "Aviation"},
    "Bail / Location Résidentielle": {"ar": "الكراء السكني", "dar": "الكراء السكني", "en": "Residential lease"},
    "Bail Commercial": {"ar": "الكراء التجاري", "dar": "الكراء التجاري", "en": "Commercial lease"},
    "Catastrophes Naturelles et Indemnisation": {"ar": "الكوارث الطبيعية والتعويض", "dar": "الكوارث الطبيعية والتعويض", "en": "Natural disasters and compensation"},
    "Ce Qui Se Passe dans Un Tribunal": {"ar": "ما يحدث داخل المحكمة", "dar": "شنو كيوقع داخل المحكمة", "en": "What happens in a court"},
    "Circulation et Accidents": {"ar": "السير والحوادث", "dar": "السير والحوادث", "en": "Traffic and accidents"},
    "Citoyen Face À la Police, À la Gendarmerie et aux Fonctionnaires": {"ar": "المواطن أمام الشرطة والدرك والموظفين", "dar": "المواطن قدام الشرطة والدرك والموظفين", "en": "Citizen facing police, gendarmerie and officials"},
    "Collectivités territoriales et services communaux": {"ar": "الجماعات الترابية والخدمات الجماعية", "dar": "الجماعات الترابية والخدمات الجماعية", "en": "Local authorities and municipal services"},
    "Concurrence": {"ar": "المنافسة", "dar": "المنافسة", "en": "Competition"},
    "Consommation": {"ar": "الاستهلاك", "dar": "الاستهلاك", "en": "Consumption"},
    "Constitution": {"ar": "الدستور", "dar": "الدستور", "en": "Constitution"},
    "Construction": {"ar": "البناء", "dar": "البناء", "en": "Construction"},
    "Coopératives": {"ar": "التعاونيات", "dar": "التعاونيات", "en": "Cooperatives"},
    "Copropriété des Immeubles Bâtis": {"ar": "الملكية المشتركة للعقارات المبنية", "dar": "الملكية المشتركة للعقارات المبنية", "en": "Condominium ownership"},
    "Crypto-actifs": {"ar": "الأصول المشفرة", "dar": "الأصول المشفرة", "en": "Crypto assets"},
    "Crédit et Banque": {"ar": "القرض والبنك", "dar": "القرض والبنك", "en": "Credit and banking"},
    "Culture": {"ar": "الثقافة", "dar": "الثقافة", "en": "Culture"},
    "Cybercriminalité": {"ar": "الجريمة السيبرانية", "dar": "الجريمة السيبرانية", "en": "Cybercrime"},
    "DOC, Dahir des obligations et contrats": {"ar": "قانون الالتزامات والعقود", "dar": "قانون الالتزامات والعقود", "en": "Code of obligations and contracts"},
    "Douanes et changes": {"ar": "الجمارك والصرف", "dar": "الديوانة والصرف", "en": "Customs and exchange"},
    "Droit Administratif": {"ar": "القانون الإداري", "dar": "القانون الإداري", "en": "Administrative law"},
    "Droit Commercial": {"ar": "القانون التجاري", "dar": "القانون التجاري", "en": "Commercial law"},
    "Droit Fiscal": {"ar": "القانون الجبائي", "dar": "القانون الجبائي", "en": "Tax law"},
    "Droit Pénal Spécial": {"ar": "القانون الجنائي الخاص", "dar": "القانون الجنائي الخاص", "en": "Special criminal law"},
    "Droit des Étrangers": {"ar": "قانون الأجانب", "dar": "قانون الأجانب", "en": "Foreigners law"},
    "Droit du Numérique": {"ar": "القانون الرقمي", "dar": "القانون الرقمي", "en": "Digital law"},
    "Droit foncier": {"ar": "القانون العقاري", "dar": "القانون العقاري", "en": "Land law"},
    "Droit international privé": {"ar": "القانون الدولي الخاص", "dar": "القانون الدولي الخاص", "en": "Private international law"},
    "Droit maritime": {"ar": "القانون البحري", "dar": "القانون البحري", "en": "Maritime law"},
    "Droit électoral": {"ar": "القانون الانتخابي", "dar": "القانون الانتخابي", "en": "Electoral law"},
    "Droits des MRE": {"ar": "حقوق مغاربة العالم", "dar": "حقوق مغاربة العالم", "en": "MRE rights"},
    "Décès et Démarches Après Un Décès": {"ar": "الوفاة والإجراءات بعد الوفاة", "dar": "الوفاة والإجراءات بعد الوفاة", "en": "Death and steps after death"},
    "Détention, Droits des Détenus et Après la Peine": {"ar": "الاعتقال، حقوق المعتقلين وبعد العقوبة", "dar": "الاعتقال، حقوق المعتقلين وبعد العقوبة", "en": "Detention, detainee rights and after sentence"},
    "Eau, Électricité et Télécoms": {"ar": "الماء، الكهرباء والاتصالات", "dar": "الماء، الضو والاتصالات", "en": "Water, electricity and telecoms"},
    "Enseignement Supérieur": {"ar": "التعليم العالي", "dar": "التعليم العالي", "en": "Higher education"},
    "Environnement": {"ar": "البيئة", "dar": "البيئة", "en": "Environment"},
    "Expropriation pour cause d'utilité publique": {"ar": "نزع الملكية من أجل المنفعة العامة", "dar": "نزع الملكية من أجل المنفعة العامة", "en": "Expropriation for public utility"},
    "Famille": {"ar": "العائلة", "dar": "العائلة", "en": "Family"},
    "Finance Participative": {"ar": "المالية التشاركية", "dar": "المالية التشاركية", "en": "Participatory finance"},
    "Fonction publique": {"ar": "الوظيفة العمومية", "dar": "الوظيفة العمومية", "en": "Public service"},
    "Forêts, chasse et armes": {"ar": "الغابات، الصيد والأسلحة", "dar": "الغابات، الصيد والأسلحة", "en": "Forests, hunting and weapons"},
    "Handicap": {"ar": "الإعاقة", "dar": "الإعاقة", "en": "Disability"},
    "Immobilier / Achat-vente": {"ar": "العقار والبيع والشراء", "dar": "العقار والبيع والشراء", "en": "Property purchase and sale"},
    "Influenceurs, Publicité et Commerce en Ligne": {"ar": "المؤثرون، الإشهار والتجارة الإلكترونية", "dar": "المؤثرون، الإشهار والتجارة الإلكترونية", "en": "Influencers, advertising and online commerce"},
    "Investissement": {"ar": "الاستثمار", "dar": "الاستثمار", "en": "Investment"},
    "Jeux D'argent, Loterie et Paris": {"ar": "ألعاب المال، اليانصيب والرهان", "dar": "ألعاب المال، اليانصيب والرهان", "en": "Gambling, lottery and betting"},
    "Justice des Mineurs": {"ar": "عدالة القاصرين", "dar": "عدالة القاصرين", "en": "Juvenile justice"},
    "La Responsabilite Medicale": {"ar": "المسؤولية الطبية", "dar": "المسؤولية الطبية", "en": "Medical liability"},
    "Les Professions Reglementees Hors Justice": {"ar": "المهن المنظمة خارج العدالة", "dar": "المهن المنظمة خارج العدالة", "en": "Regulated professions outside justice"},
    "Les Professions de la Justice et Leur Cadre Légal": {"ar": "مهن العدالة وإطارها القانوني", "dar": "مهن العدالة وإطارها القانوني", "en": "Justice professions and legal framework"},
    "Libertés Publiques : Manifester et Pétitionner": {"ar": "الحريات العامة : التظاهر وتقديم العرائض", "dar": "الحريات العامة : التظاهر وتقديم العرائض", "en": "Public freedoms: protest and petition"},
    "Marchés de capitaux": {"ar": "أسواق الرساميل", "dar": "أسواق الرساميل", "en": "Capital markets"},
    "Marchés publics et appels d'offres": {"ar": "الصفقات العمومية وطلبات العروض", "dar": "الصفقات العمومية وطلبات العروض", "en": "Public procurement and tenders"},
    "Mer, pêche artisanale et littoral": {"ar": "البحر، الصيد التقليدي والساحل", "dar": "البحر، الصيد التقليدي والساحل", "en": "Sea, artisanal fishing and coast"},
    "Mines, carrières et hydrocarbures": {"ar": "المناجم، المقالع والمحروقات", "dar": "المناجم، المقالع والمحروقات", "en": "Mines, quarries and hydrocarbons"},
    "Médiation et arbitrage": {"ar": "الوساطة والتحكيم", "dar": "الوساطة والتحكيم", "en": "Mediation and arbitration"},
    "Nationalité et Séjour": {"ar": "الجنسية والإقامة", "dar": "الجنسية والإقامة", "en": "Nationality and residence"},
    "Partis politiques, syndicats et grève": {"ar": "الأحزاب السياسية، النقابات والإضراب", "dar": "الأحزاب السياسية، النقابات والإضراب", "en": "Political parties, unions and strike"},
    "Personnes Âgées": {"ar": "الأشخاص المسنون", "dar": "الأشخاص المسنين", "en": "Elderly people"},
    "Presse, Médias et Liberté D'expression": {"ar": "الصحافة، الإعلام وحرية التعبير", "dar": "الصحافة، الإعلام وحرية التعبير", "en": "Press, media and freedom of expression"},
    "Prestations Sociales et CNSS": {"ar": "التعويضات الاجتماعية والصندوق الوطني للضمان الاجتماعي", "dar": "التعويضات الاجتماعية والصندوق الوطني للضمان الاجتماعي", "en": "Social benefits and CNSS"},
    "Procédure Civile": {"ar": "المسطرة المدنية", "dar": "المسطرة المدنية", "en": "Civil procedure"},
    "Procédure Pénale": {"ar": "المسطرة الجنائية", "dar": "المسطرة الجنائية", "en": "Criminal procedure"},
    "Propriété Intellectuelle": {"ar": "الملكية الفكرية", "dar": "الملكية الفكرية", "en": "Intellectual property"},
    "Protection de L'enfance": {"ar": "حماية الطفولة", "dar": "حماية الطفولة", "en": "Child protection"},
    "Protection des Données": {"ar": "حماية المعطيات", "dar": "حماية المعطيات", "en": "Data protection"},
    "Pénal": {"ar": "الجنائي", "dar": "الجنائي", "en": "Criminal"},
    "Recouvrement de créances": {"ar": "تحصيل الديون", "dar": "تحصيل الديون", "en": "Debt recovery"},
    "Retraite et pensions": {"ar": "التقاعد والمعاشات", "dar": "التقاعد والمعاشات", "en": "Retirement and pensions"},
    "SARL / Associés": {"ar": "الشركة ذات المسؤولية المحدودة والشركاء", "dar": "الشركة ذات المسؤولية المحدودة والشركاء", "en": "LLC and partners"},
    "Santé": {"ar": "الصحة", "dar": "الصحة", "en": "Health"},
    "Service Militaire": {"ar": "الخدمة العسكرية", "dar": "الخدمة العسكرية", "en": "Military service"},
    "Sociétés autres que SARL": {"ar": "شركات غير الشركة ذات المسؤولية المحدودة", "dar": "شركات غير الشركة ذات المسؤولية المحدودة", "en": "Companies other than LLC"},
    "Sport": {"ar": "الرياضة", "dar": "الرياضة", "en": "Sport"},
    "Successions / Héritage": {"ar": "الإرث والتركات", "dar": "الإرث والتركات", "en": "Succession and inheritance"},
    "Surendettement et interdit bancaire": {"ar": "المديونية المفرطة والمنع البنكي", "dar": "المديونية المفرطة والمنع البنكي", "en": "Overindebtedness and banking ban"},
    "Sécurité sanitaire des aliments": {"ar": "السلامة الصحية للمواد الغذائية", "dar": "السلامة الصحية للمواد الغذائية", "en": "Food safety"},
    "Terres Collectives, Melk et Habous": {"ar": "الأراضي الجماعية، الملك والحبوس", "dar": "الأراضي الجماعية، الملك والحبوس", "en": "Collective lands, Melk and Habous"},
    "Tourisme et Droits du Voyageur": {"ar": "السياحة وحقوق المسافر", "dar": "السياحة وحقوق المسافر", "en": "Tourism and traveller rights"},
    "Transparence, Corruption et Lanceurs D'alerte": {"ar": "الشفافية، الفساد والمبلغون", "dar": "الشفافية، الفساد والمبلغين", "en": "Transparency, corruption and whistleblowers"},
    "Transports Voyageurs": {"ar": "نقل المسافرين", "dar": "نقل المسافرين", "en": "Passenger transport"},
    "Travail": {"ar": "الشغل", "dar": "الخدمة", "en": "Work"},
    "Travail Domestique": {"ar": "الشغل المنزلي", "dar": "الخدمة المنزلية", "en": "Domestic work"},
    "Travailleurs des Plateformes": {"ar": "عمال المنصات", "dar": "عمال المنصات", "en": "Platform workers"},
    "Urbanisme": {"ar": "التعمير", "dar": "التعمير", "en": "Urban planning"},
    "VEFA et promoteurs immobiliers": {"ar": "البيع في طور الإنجاز والمنعشون العقاريون", "dar": "البيع في طور الإنجاز والمنعشون العقاريون", "en": "Off-plan sales and property developers"},
    "Victimes et indemnisation": {"ar": "الضحايا والتعويض", "dar": "الضحايا والتعويض", "en": "Victims and compensation"},
    "Violences et Protection des Victimes": {"ar": "العنف وحماية الضحايا", "dar": "العنف وحماية الضحايا", "en": "Violence and victim protection"},
    "Voisinage": {"ar": "الجوار", "dar": "الجوار", "en": "Neighbourhood"},
    "Éducation": {"ar": "التعليم", "dar": "التعليم", "en": "Education"},
    "Énergie et Solaire": {"ar": "الطاقة والطاقة الشمسية", "dar": "الطاقة والطاقة الشمسية", "en": "Energy and solar"},
    "État civil": {"ar": "الحالة المدنية", "dar": "الحالة المدنية", "en": "Civil status"},
}


def _langue(request):
    """Langue demandee, ou francais si le code est inconnu."""
    langue = request.GET.get("langue", "fr")
    return langue if langue in LANGUES else "fr"


def _indices_coches(request, nom, total):
    """Indices coches dans un formulaire, bornes a la liste
    actuelle. Les valeurs hors liste sont ignorees, jamais
    enregistrees."""
    indices = []
    for valeur in request.POST.getlist(nom):
        try:
            ordre = int(valeur)
        except (TypeError, ValueError):
            continue
        if 0 <= ordre < total:
            indices.append(ordre)
    return sorted(set(indices))


# F3 : parcours guide


@require_GET
def accueil_parcours(request):
    """GET /parcours/ : connecte, la page Mon espace Mizane avec
    les premieres etapes guidees selon le role ; sinon l'accueil
    public, soit les domaines du corpus, avec leur nombre de
    questions."""
    domaines = Domaine.objects.all().order_by("nom")
    langue = _langue(request)
    if request.user.is_authenticated:
        html = render_to_string(
            "parcours/accueil_connecte.html",
            {
                "langue": langue,
                "textes": TEXTES_ACCUEIL[langue],
                "role": getattr(request.user, "role", "citoyen"),
            },
            request=request,
        )
        return HttpResponse(html)
    html = render_to_string(
        "parcours/domaines.html",
        {
            "domaines": domaines,
            "langue": langue,
            "textes": TEXTES_ACCUEIL[langue],
        },
        request=request,
    )
    return HttpResponse(html)


@require_GET
def page_domaines(request):
    """GET /parcours/domaines/ : les 100 domaines avec filtre instantané."""
    domaines = Domaine.objects.all().order_by("nom")
    langue = _langue(request)
    html = render_to_string(
        "parcours/domaines_liste.html",
        {
            "domaines": domaines,
            "langue": langue,
            "textes": TEXTES_ACCUEIL[langue],
        },
        request=request,
    )
    return HttpResponse(html)


@require_GET
def questions_domaine(request, slug):
    """GET /parcours/domaine/<slug>/ : questions du domaine, pour
    choisir la situation exacte du parcours."""
    domaine = get_object_or_404(Domaine, slug=slug)
    questions = (
        QuestionVerifiee.objects.filter(domaine=domaine)
        .select_related("domaine")
        .order_by("numero")
    )
    paginateur = Paginator(questions, TAILLE_PAGE)
    page = paginateur.get_page(request.GET.get("page", 1))
    langue = _langue(request)
    for question in page.object_list:
        question.titre_affiche = (question.intitule_i18n or {}).get(
            langue
        ) or question.intitule
    return render(
        request,
        "parcours/questions_domaine.html",
        {
            "domaine": domaine,
            "page": page,
            "langue": langue,
        },
    )


@require_GET
def detail_parcours(request, question_id):
    """GET /parcours/question/<id>/ : le parcours complet, dans
    l'ordre (faits, delais, etapes, documents), puis la reponse en
    8 points rendue par le moteur deterministe. Sans compte, la
    lecture est possible mais les cases ne sont pas cochables :
    la progression n'est gardee que pour un citoyen connecte."""
    question = get_object_or_404(
        QuestionVerifiee.objects.select_related("domaine")
        .prefetch_related("articles"),
        pk=question_id,
    )
    langue = _langue(request)
    contenu = contenu_parcours(question, langue)
    parcours = None
    est_favori = False
    if request.user.is_authenticated:
        parcours, _ = Parcours.objects.get_or_create(
            utilisateur=request.user,
            question=question,
        )
        est_favori = Favori.objects.filter(
            utilisateur=request.user, question=question
        ).exists()
    return render(
        request,
        "parcours/parcours.html",
        {
            "question": question,
            "contenu": contenu,
            "parcours": parcours,
            "est_favori": est_favori,
            "miroir": miroir_pour_question(question),
            "langue": langue,
        },
    )


@login_required
@require_POST
def cocher_parcours(request, parcours_id):
    """POST /parcours/<id>/cocher/ : enregistre les cases cochees
    (etat complet du formulaire). Seul le proprietaire du parcours
    peut le modifier."""
    parcours = get_object_or_404(
        Parcours, pk=parcours_id, utilisateur=request.user
    )
    contenu = contenu_parcours(parcours.question)
    parcours.etapes_cochees = _indices_coches(
        request, "etapes", len(contenu["etapes"])
    )
    parcours.pieces_cochees = _indices_coches(
        request, "pieces", len(contenu["pieces"])
    )
    parcours.save(
        update_fields=["etapes_cochees", "pieces_cochees", "modifie_le"]
    )
    return redirect(
        "parcours:detail_parcours", question_id=parcours.question_id
    )


# F10 : verificateur de document avant signature


@require_GET
def accueil_verificateur(request):
    """GET /parcours/verificateur/ : domaines, pour choisir le
    sujet du document a verifier."""
    domaines = Domaine.objects.all().order_by("nom")
    return render(
        request,
        "parcours/verificateur_domaines.html",
        {"domaines": domaines, "langue": _langue(request)},
    )


def detail_verificateur(request, question_id):
    """GET : points de controle du document, tires du corpus.
    POST : enregistre les reponses et renvoie vers le resultat.
    Le verificateur ne donne ni piece ni conclusion : le resultat
    est une liste de points a controler, rien de plus."""
    question = get_object_or_404(
        QuestionVerifiee.objects.select_related("domaine"),
        pk=question_id,
    )
    langue = _langue(request)
    controles = points_controle(question, langue)
    if request.method == "POST":
        reponses = {}
        for point in controles:
            choix = request.POST.get(f"point_{point['cle']}")
            if choix in (
                VerificationF10.CHOIX_CONTROLE,
                VerificationF10.CHOIX_A_CONTROLER,
                VerificationF10.CHOIX_SANS_OBJET,
            ):
                reponses[point["cle"]] = choix
        verification = VerificationF10.objects.create(
            utilisateur=(
                request.user if request.user.is_authenticated else None
            ),
            question=question,
            reponses=reponses,
        )
        return redirect(
            "parcours:resultat_verificateur",
            verification_id=verification.pk,
        )
    return render(
        request,
        "parcours/verificateur.html",
        {
            "question": question,
            "controles": controles,
            "langue": langue,
        },
    )


@require_GET
def resultat_verificateur(request, verification_id):
    """GET /parcours/verificateur/<id>/resultat/ : liste des
    points a controler, avec leurs references BO. Aucune
    conclusion sur le fond, aucune piece produite."""
    verification = get_object_or_404(
        VerificationF10.objects.select_related("question__domaine")
        .prefetch_related("question__articles"),
        pk=verification_id,
    )
    langue = _langue(request)
    return render(
        request,
        "parcours/verificateur_resultat.html",
        {
            "verification": verification,
            "points_a_controler": verification.points_a_controler(
                langue
            ),
            "langue": langue,
        },
    )


# Comptes citoyens : historique, favoris, abonnement


@login_required
@require_GET
def mon_historique(request):
    """GET /parcours/mon-historique/ : questions posees et
    reponses consultees par le citoyen connecte, dans l'ordre
    recent d'abord. Un citoyen ne voit que son historique."""
    historique = (
        HistoriqueRecherche.objects.filter(utilisateur=request.user)
        .select_related("question_selectionnee__domaine")
        .order_by("-cree_le")
    )
    paginateur = Paginator(historique, TAILLE_PAGE)
    page = paginateur.get_page(request.GET.get("page", 1))
    return render(
        request,
        "parcours/historique.html",
        {"page": page, "langue": _langue(request)},
    )


@login_required
@require_GET
def mes_favoris(request):
    """GET /parcours/favoris/ : questions marquees en favori par
    le citoyen connecte."""
    favoris = (
        Favori.objects.filter(utilisateur=request.user)
        .select_related("question__domaine")
        .order_by("-cree_le")
    )
    paginateur = Paginator(favoris, TAILLE_PAGE)
    page = paginateur.get_page(request.GET.get("page", 1))
    return render(
        request,
        "parcours/favoris.html",
        {"page": page, "langue": _langue(request)},
    )


@login_required
@require_POST
def basculer_favori(request, question_id):
    """POST /parcours/favoris/<id>/basculer/ : ajoute le favori
    s'il est absent, le retire s'il est present. Aucun doublon
    possible (contrainte d'unicite)."""
    question = get_object_or_404(QuestionVerifiee, pk=question_id)
    favori, cree = Favori.objects.get_or_create(
        utilisateur=request.user,
        question=question,
    )
    if not cree:
        favori.delete()
    suivant = request.POST.get("suivant", "")
    if suivant.startswith("/") and not suivant.startswith("//"):
        return redirect(suivant)
    return redirect("parcours:mes_favoris")


def abonnement(request):
    """Page abonnements : prix citoyens et pros, compte requis pour
    initier un paiement en attente. Le paiement reel CMI arrive
    apres la societe. La carte Gratuite (0 DH) est une option
    temporaire pour les tests, avant la societe : un compte
    existant peut la choisir ici, sans paiement et sans
    abonnement payant."""
    from paiements.models import Abonnement as AbonnementPaiement
    from paiements.services import initier_paiement

    tarifs = settings.MIZANE_TARIFS
    role = getattr(request.user, "role", "") if request.user.is_authenticated else ""
    role_chaine = request.GET.get("role") or ""
    if not request.user.is_authenticated and role_chaine in ("avocat", "citoyen"):
        role = role_chaine
    formules = []
    for type_abonnement, libelle in AbonnementPaiement.TYPES:
        pro = type_abonnement.startswith("pro_")
        if role == "avocat" and not pro:
            continue
        if role == "citoyen" and pro:
            continue
        # Les cartes avocat n'offrent que le mensuel, comme a
        # l'inscription (decision 2026-12-08 : paliers simples et
        # clairs). Les prix trimestriels et annuels du cahier restent
        # visibles dans le comparatif des paliers, a titre d'information.
        if pro and not type_abonnement.endswith("mensuel"):
            continue
        montant = AbonnementPaiement(type_abonnement=type_abonnement).montant_reference()
        formules.append({
            "type": type_abonnement,
            "palier": next((c for c in type_abonnement if c in "123"), "") if pro else "",
            "periode": next(
                (p for p in ("trimestriel", "annuel", "mensuel") if type_abonnement.endswith(p)),
                "",
            ),
            "libelle": libelle,
            "montant_formate": f"{montant:,}".replace(",", " ") if montant is not None else "",
            "pro": pro,
        })
    if role != "avocat":
        formules.append({
            "type": "gratuit_citoyen",
            "palier": "",
            "periode": "",
            "libelle": "Formule gratuite citoyen",
            "montant_formate": "0 DH",
            "pro": False,
            "gratuit": True,
        })
    if role != "citoyen":
        formules.append({
            "type": "gratuit_avocat",
            "palier": "",
            "periode": "",
            "libelle": "Formule gratuite avocat",
            "montant_formate": "0 DH",
            "pro": True,
            "gratuit": True,
        })
    message = ""
    erreur = ""
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"{reverse('comptes:page_connexion')}?next={reverse('parcours:abonnement')}")
        type_demande = request.POST.get("type_abonnement") or ""
        if type_demande in ("gratuit_citoyen", "gratuit_avocat"):
            attendu = "citoyen" if type_demande == "gratuit_citoyen" else "avocat"
            if role != attendu:
                erreur = (
                    "Formule réservée aux citoyens."
                    if attendu == "citoyen"
                    else "Formule réservée aux avocats."
                )
            else:
                request.user.formule_gratuite = True
                request.user.save(update_fields=["formule_gratuite"])
                request.session["mizane_formule_gratuite"] = attendu
                messages.success(
                    request,
                    "Formule gratuite choisie. Ton compte est actif, bonne navigation sur Mizane.",
                )
                return redirect("comptes:page_profil")
        else:
            if role == "avocat" and not type_demande.startswith("pro_"):
                resultat = {"statut": "ERREUR", "message": "Formule réservée aux citoyens."}
            elif role == "citoyen" and type_demande.startswith("pro_"):
                resultat = {"statut": "ERREUR", "message": "Formule réservée aux avocats."}
            else:
                resultat = initier_paiement(
                    request.user,
                    type_demande,
                    request.POST.get("moyen") or "especes",
                )
            if resultat.get("statut") == "ERREUR":
                erreur = resultat.get("message") or "Paiement refusé."
            else:
                code = resultat.get("code_reference_agent") or ""
                message = f"Paiement créé en attente : {resultat.get('montant_total_dh')} DH."
                if code:
                    from datetime import timedelta

                    from django.utils import timezone

                    expiration = (timezone.localdate() + timedelta(days=7)).strftime("%d/%m/%Y")
                    message += (
                        f" Code espèces : {code}. Présente ce code chez un agent "
                        f"(Cash Plus, Wafacash ou Barid Cash) et paie le montant indiqué. "
                        f"Code valable jusqu'au {expiration}. Garde ton reçu : "
                        "l'abonnement s'active après confirmation du paiement."
                    )
    abonnements = []
    formule_gratuite_active = False
    if request.user.is_authenticated:
        abonnements = list(request.user.abonnements.all()[:5])
        formule_gratuite_active = bool(
            getattr(request.user, "formule_gratuite", False)
            or request.session.get("mizane_formule_gratuite")
        )
    # Lot 5 (test avocat live 2026-12-08) : comparatif des paliers
    # avocat, prix tires de MIZANE_TARIFS. Contenu par palier :
    # aide du formulaire d'inscription avocat (palier 1 : fiche
    # verifiee, bibliotheque, Bourse ; palier 2 : reception des
    # dossiers citoyens et MRE, cockpit et outils ; palier 3 :
    # analytics marche et exports). Decision Moulay 2026-12-08 :
    # la formule Gratuit (temporaire, le temps des tests) a TOUTES
    # les fonctionnalites du palier 3 tant que l'acces ouvert est
    # actif ; hors acces ouvert, Gratuit redevient le contenu du
    # palier 1 (cahier).
    gratuit_inclus = (
        [True, True, True, True, True, True, True, True]
        if getattr(settings, "MIZANE_ACCES_OUVERT", False)
        else [True, True, True, False, False, False, False, False]
    )
    def _prix_dh(montant):
        return f"{montant:,}".replace(",", " ") + " DH"

    fonctions_paliers = [
        "Fiche vérifiée dans l'annuaire",
        "Bibliothèque (modèles)",
        "Bourse",
        "Cockpit avocat",
        "Outils avocat (Contrôleur, Rédacteur, Traducteur)",
        "Réception des dossiers citoyens et MRE",
        "Analytics marché",
        "Exports CSV / ICS",
    ]
    comparatif_paliers = [
        {
            "nom": "Gratuit",
            "prix": "0 DH",
            "note": "Temporaire, le temps des tests",
            "inclus": gratuit_inclus,
        },
        {
            "nom": "Palier 1",
            "prix": (
                f"{_prix_dh(tarifs['pro_palier_1_mensuel_ttc_dh'])}/mois · "
                f"{_prix_dh(tarifs['pro_palier_1_trimestriel_ttc_dh'])}/3 mois · "
                f"{_prix_dh(tarifs['pro_palier_1_annuel_ttc_dh'])}/an"
            ),
            "note": "",
            "inclus": [True, True, True, False, False, False, False, False],
        },
        {
            "nom": "Palier 2",
            "prix": (
                f"{_prix_dh(tarifs['pro_palier_2_mensuel_ttc_dh'])}/mois · "
                f"{_prix_dh(tarifs['pro_palier_2_trimestriel_ttc_dh'])}/3 mois · "
                f"{_prix_dh(tarifs['pro_palier_2_annuel_ttc_dh'])}/an"
            ),
            "note": "",
            "inclus": [True, True, True, True, True, True, False, False],
        },
        {
            "nom": "Palier 3",
            "prix": (
                f"{_prix_dh(tarifs['pro_palier_3_mensuel_ttc_dh'])}/mois · "
                f"{_prix_dh(tarifs['pro_palier_3_trimestriel_ttc_dh'])}/3 mois · "
                f"{_prix_dh(tarifs['pro_palier_3_annuel_ttc_dh'])}/an"
            ),
            "note": "",
            "inclus": [True, True, True, True, True, True, True, True],
        },
    ]
    lignes_comparatif = [
        {
            "fonction": fonction,
            "inclus": [
                palier["inclus"][indice]
                for palier in comparatif_paliers
            ],
        }
        for indice, fonction in enumerate(fonctions_paliers)
    ]
    # Formule active du compte connecte, pour marquer sa carte :
    # Gratuite si le drapeau est pose, sinon le type de son
    # abonnement payant le plus recent.
    type_formule_active = None
    if formule_gratuite_active:
        type_formule_active = (
            "gratuit_avocat" if role == "avocat" else "gratuit_citoyen"
        )
    elif abonnements:
        type_formule_active = abonnements[0].type_abonnement
    return render(
        request,
        "parcours/abonnement.html",
        {
            "mensuel_dh_formate": f"{tarifs['citoyen_mensuel_ttc_dh']:,}".replace(",", " "),
            "annuel_dh_formate": f"{tarifs['citoyen_annuel_ttc_dh']:,}".replace(",", " "),
            "formules": formules,
            "role_abonnement": role,
            "abonnements": abonnements,
            "abonnement": abonnements[0] if abonnements else None,
            "formule_gratuite_active": formule_gratuite_active,
            "type_formule_active": type_formule_active,
            "message": message,
            "erreur": erreur,
            "langue": _langue(request),
            "comparatif_paliers": comparatif_paliers,
            "lignes_comparatif": lignes_comparatif,
            "frais_entree_dh_formate": _prix_dh(tarifs["frais_entree_avocat_ttc_dh"]),
        },
    )
