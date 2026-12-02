"""Service deterministe de check-list documents depuis l'etranger et consulat (lot D, D1)."""

from communs.constantes import LANGUE_AR, LANGUE_DARIJA, LANGUE_EN, LANGUE_FR

SOURCE_CONSULAIRE_PUBLIQUE = "consulat.ma"
DATE_REFERENCE_SOURCE_D1 = "2026-11-19"

AVERTISSEMENTS_D1 = {
    LANGUE_FR: (
        "Information generale sourcee et datee (source : consulat.ma, date : 2026-11-19). "
        "Aucune promesse de rendez-vous consulaire ni conseil personnalise certain."
    ),
    LANGUE_AR: (
        "معلومة عامة مؤرخة وموثقة (المصدر : consulat.ma، التاريخ : 2026-11-19). "
        "لا يتضمن ذلك أي وعد بموعد قنصلي أو استشارة شخصية مؤكدة."
    ),
    LANGUE_DARIJA: (
        "معلومة عامة موثقة ومؤرخة (المصدر : consulat.ma، التاريخ : 2026-11-19). "
        "ما كاين لا وعد بموعد فالقنصلية ولا استشارة شخصية مؤكدة."
    ),
    LANGUE_EN: (
        "Dated and sourced general information (source: consulat.ma, date: 2026-11-19). "
        "No consular appointment promise or guaranteed personalized legal advice."
    ),
}

DEMARCHES_CONSULAIRES_D1 = {
    "inscription_consulaire": {
        LANGUE_FR: {
            "titre": "Inscription consulaire",
            "details": "Verification de l'immatriculation aupres du consulat competent selon le pays de residence.",
        },
        LANGUE_AR: {
            "titre": "التسجيل القنصلي",
            "details": "التحقق من التسجيل لدى القنصلية المختصة حسب بلد الإقامة.",
        },
        LANGUE_DARIJA: {
            "titre": "التسجيل فالقنصلية",
            "details": "التحقق من التسجيل فالقنصلية المعنية على حساب بلد الإقامة.",
        },
        LANGUE_EN: {
            "titre": "Consular registration",
            "details": "Check registration status with the competent consulate based on country of residence.",
        },
    },
    "legalisation": {
        LANGUE_FR: {
            "titre": "Legalisation des actes et documents",
            "details": "Verification des exigences de legalisation ou d'apostille selon les actes produits depuis l'etranger.",
        },
        LANGUE_AR: {
            "titre": "المصادقة على الوثائق والعقود",
            "details": "التحقق من شروط المصادقة أو الإشهاد على الوثائق الصادرة من الخارج.",
        },
        LANGUE_DARIJA: {
            "titre": "المصادقة على الوثائق",
            "details": "التحقق من شروط المصادقة على حساب الوثائق اللي جاية من برا.",
        },
        LANGUE_EN: {
            "titre": "Document legalization",
            "details": "Check legalization or apostille requirements for documents issued abroad.",
        },
    },
    "procuration": {
        LANGUE_FR: {
            "titre": "Procuration (wakala)",
            "details": "Preparation des pieces d'identite et elements necessaires pour etablir une procuration.",
        },
        LANGUE_AR: {
            "titre": "الوكالة",
            "details": "إعداد وثائق الهوية والمعطيات اللازمة لتحرير وكالة.",
        },
        LANGUE_DARIJA: {
            "titre": "الوكالة",
            "details": "توجاد وثائق الهوية والمعلومات الضرورية باش تقاد وكالة.",
        },
        LANGUE_EN: {
            "titre": "Power of attorney (procuration)",
            "details": "Prepare identification documents and required details to draw up a power of attorney.",
        },
    },
}


def _normaliser_langue_d1(langue):
    """Normalise le code langue vers fr, ar, dar ou en avec repli sur fr."""
    code = (langue or "").strip().lower()
    if code in ("darija", "dar"):
        return LANGUE_DARIJA
    if code in (LANGUE_FR, LANGUE_AR, LANGUE_EN):
        return code
    return LANGUE_FR


def construire_checklist_documents_etranger(
    pays_residence="",
    langue=LANGUE_FR,
    citoyen=None,
):
    """Construit la check-list documentaire depuis l'etranger et consulat selon pays_residence."""
    langue_norm = _normaliser_langue_d1(langue)
    pays_effectif = str(pays_residence or "").strip()
    if not pays_effectif and citoyen is not None:
        pays_effectif = str(getattr(citoyen, "pays_residence", "") or "").strip()

    etapes = []
    for cle, libelles_langue in DEMARCHES_CONSULAIRES_D1.items():
        contenu = libelles_langue.get(langue_norm) or libelles_langue[LANGUE_FR]
        etapes.append(
            {
                "code": cle,
                "titre": contenu["titre"],
                "details": contenu["details"],
            }
        )

    return {
        "pays_residence": pays_effectif or None,
        "langue": langue_norm,
        "source": SOURCE_CONSULAIRE_PUBLIQUE,
        "date_source": DATE_REFERENCE_SOURCE_D1,
        "promesse_rendez_vous_consulaire": False,
        "conseil_personnalise_certain": False,
        "avertissement": AVERTISSEMENTS_D1[langue_norm],
        "elements": etapes,
    }
