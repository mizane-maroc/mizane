"""Point H4 (Lot H) : continuite multilingue familiale sur le parcours MRE.

Fournit des libelles, avertissements et limites honnetes coherents sur les
4 langues de la plateforme (`fr`, `ar`, `dar`, `en`) pour l'ensemble du
parcours MRE (accueil/themes/blocs, calcul successoral theorique,
preparation du Passeport, lecture/clauses avant signature, transmission
et export PDF).

- Darija en ecriture arabe uniquement (pas de translitteration) ;
- Ne reecrit pas les services MRE deja livres aux Lots C et D.
"""
from communs.constantes import (
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
)
from communaute.services_traducteur import MENTION_OBLIGATOIRE
from dossiers.services_h1 import RAPPEL_VALIDATION_AVOCAT_OU_ADOUL
from dossiers.services_succession import ETIQUETTE_HYPOTHESE_SUCCESSION

LANGUES_PARCOURS_MRE = (
    LANGUE_FR,
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
)

CONTENU_MULTILINGUE_MRE = {
    LANGUE_FR: {
        "nom_langue": "Francais",
        "direction": "ltr",
        "titre_parcours": "Parcours familial et MRE",
        "avertissement_general": (
            "Information juridique generale : ce parcours ne remplace "
            "pas la consultation d'un avocat."
        ),
        "rappel_sans_depot_auto": (
            "Mizane n'effectue aucun depot automatique de dossier "
            "ou de piece."
        ),
        "etiquette_succession": ETIQUETTE_HYPOTHESE_SUCCESSION,
        "rappel_validation": RAPPEL_VALIDATION_AVOCAT_OU_ADOUL,
        "mention_signature": MENTION_OBLIGATOIRE,
        "limites_honnetes": [
            "Les simulations successorales sont theoriques et basees "
            "uniquement sur vos declarations.",
            "Le coffre-fort organise vos pieces mais ne constitue pas "
            "un horodatage certifie ni une preuve legale.",
            "L'analyse des clauses ne valide aucun acte et n'emet "
            "jamais d'avis favorable definitif.",
            "La transmission a un avocat palier 2 ou 3 requiert votre "
            "consentement explicite et s'effectue sans commission "
            "de courtage.",
        ],
    },
    LANGUE_AR: {
        "nom_langue": "العربية",
        "direction": "rtl",
        "titre_parcours": "المسار العائلي ومغاربة العالم",
        "avertissement_general": (
            "معلومة قانونية عامة ولا تغني عن استشارة محام."
        ),
        "rappel_sans_depot_auto": (
            "لا تقوم منصة ميزان بأي إيداع تلقائي للملفات أو الوثائق."
        ),
        "etiquette_succession": (
            "توزيع تقديري ونظري مبني على تصريحاتك فقط، ويجب التحقق "
            "منه مع محام أو عدل قبل أي إجراء."
        ),
        "rappel_validation": (
            "إعداد أولي قبل افتتاح التركة فقط؛ يجب مراجعة هذه "
            "المعطيات وتأكيدها لدى محام أو عدل."
        ),
        "mention_signature": (
            "استشر محاميا قبل التوقيع؛ لا تصادق منصة ميزان على أي "
            "وثيقة."
        ),
        "limites_honnetes": [
            "الحسابات المتعلقة بالإرث نظرية وتعتمد كليا على معطياتك "
            "المصرح بها.",
            "الفضاء الخاص بالوثائق ينظم ملفاتك ولا يعد توثيقا رسميا "
            "أو إثباتا قانونيا.",
            "قراءة البنود تنبه إلى المخاطر المحتملة ولا تصادق على "
            "صحة العقد.",
            "إحالة الملف إلى محام من الدرجة الثانية أو الثالثة تتطلب "
            "موافقتك الصريحة دون عمولة وساطة.",
        ],
    },
    LANGUE_DARIJA: {
        "nom_langue": "الدارجة",
        "direction": "rtl",
        "titre_parcours": "مسار العائلة ومغاربة العالم",
        "avertissement_general": (
            "هادي غير معلومة قانونية عامة وما كتعوضش الاستشارة "
            "مع محامي."
        ),
        "rappel_sans_depot_auto": (
            "ميزان ما كدير حتى إيداع أوتوماتيكي للملفات ولا للوثائق."
        ),
        "etiquette_succession": (
            "تقسيم نظري مبني غير على داكشي اللي قلتي، خاصك تأكده "
            "مع محامي أو عدل قبل أي خطوة."
        ),
        "rappel_validation": (
            "تحضير غير قبل فتح التركة؛ ضروري يراجعو محامي أو عدل "
            "قبل أي إجراء."
        ),
        "mention_signature": (
            "سول محامي قبل ما تسني؛ ميزان ما كتصادق على حتى وثيقة."
        ),
        "limites_honnetes": [
            "حسابات الإرث غير تقديرية ونظرية وكتعتمد على تصريحاتك.",
            "تنظيم الوثائق كيساعدك ترتب ملفك وماشي إثبات قانوني "
            "رسمي.",
            "تنبيه البنود ما كيعنيش الموافقة على العقد وما كيعطيش "
            "ضمانة قانونية.",
            "إرسال الملف لمحامي من المستوى الثاني أو الثالث كيكون "
            "بموافقتك الواضحة وبدون عمولة سمسرة.",
        ],
    },
    LANGUE_EN: {
        "nom_langue": "English",
        "direction": "ltr",
        "titre_parcours": "Family and MRE Journey",
        "avertissement_general": (
            "General legal information: this journey does not replace "
            "advice from a qualified lawyer."
        ),
        "rappel_sans_depot_auto": (
            "Mizane does not perform any automatic filing or "
            "submission of files or documents."
        ),
        "etiquette_succession": (
            "Theoretical distribution based solely on your "
            "statements; validate with a lawyer or adoul before "
            "taking any step."
        ),
        "rappel_validation": (
            "Pre-opening preparation only; have these details "
            "reviewed and confirmed by a lawyer or adoul."
        ),
        "mention_signature": (
            "Consult a lawyer before signing; Mizane never validates "
            "a document."
        ),
        "limites_honnetes": [
            "Inheritance estimates are theoretical and depend on "
            "the information you provide.",
            "Document storage helps organize your records and is not "
            "certified timestamping or legal proof.",
            "Clause checks highlight potential risks and never "
            "validate a contract.",
            "Sharing a file with a tier 2 or tier 3 lawyer requires "
            "your explicit consent with zero brokerage commission.",
        ],
    },
}


def obtenir_contexte_multilingue_mre_h4(langue=LANGUE_FR, etape=None):
    """Retourne les libelles, avertissements et limites honnetes du
    parcours MRE dans la langue demandee (`fr`, `ar`, `dar`, `en`).
    """
    if langue not in LANGUES_PARCOURS_MRE:
        raise ValueError(
            f"Langue non supportee pour le parcours MRE : {langue}"
        )

    donnees = CONTENU_MULTILINGUE_MRE[langue]
    return {
        "langue": langue,
        "nom_langue": donnees["nom_langue"],
        "direction": donnees["direction"],
        "etape": etape or "parcours_complet",
        "titre_parcours": donnees["titre_parcours"],
        "avertissement_general": donnees["avertissement_general"],
        "rappel_sans_depot_auto": donnees["rappel_sans_depot_auto"],
        "etiquette_succession": donnees["etiquette_succession"],
        "rappel_validation": donnees["rappel_validation"],
        "mention_signature": donnees["mention_signature"],
        "limites_honnetes": list(donnees["limites_honnetes"]),
    }
