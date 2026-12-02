"""Service deterministe de calcul des badges de statut sur une question MRE (lot C, C1)."""

from communs.constantes import ARTICLE_ABROGE, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN, LANGUE_FR

MENTIONS_HONNETES_C1 = {
    LANGUE_FR: {
        "sans_bo": "Reference BO en cours de verification (Pacte non genere a ce stade)",
        "sans_darija": "Traduction darija en cours de preparation",
        "sans_audio": "Audio darija non disponible pour cette question",
    },
    LANGUE_AR: {
        "sans_bo": "مرجع الجريدة الرسمية قيد التحقق حاليا",
        "sans_darija": "الترجمة بالدارجة قيد الإعداد",
        "sans_audio": "الملف الصوتي غير متوفر حاليا",
    },
    LANGUE_DARIJA: {
        "sans_bo": "Reference BO mazal makt-verifia (Pacte makay-t-generach daba)",
        "sans_darija": "Tarjama b darija mazal kat-t-w-j-d",
        "sans_audio": "L-audio makay-n-ch f had su2al daba",
    },
    LANGUE_EN: {
        "sans_bo": "Official Gazette reference under verification (Pacte not generated yet)",
        "sans_darija": "Darija translation in preparation",
        "sans_audio": "Audio not available for this question",
    },
}


def _normaliser_langue_c1(langue):
    """Normalise la langue vers fr, ar, dar ou en avec repli sur fr."""
    code = (langue or "").strip().lower()
    if code in ("darija", "dar"):
        return LANGUE_DARIJA
    if code in (LANGUE_FR, LANGUE_AR, LANGUE_EN):
        return code
    return LANGUE_FR


def _a_article_bo_lie(question):
    """Verifie si au moins un ArticleBO lie porte un bo_numero non vide et non abroge."""
    articles_mgr = getattr(question, "articles", None)
    if articles_mgr is None:
        return False
    for article in articles_mgr.all():
        bo_num = str(getattr(article, "bo_numero", "") or "").strip()
        statut = getattr(article, "statut", "")
        if bo_num and statut != ARTICLE_ABROGE:
            return True
    return False


def _a_traduction_darija(question):
    """Verifie la presence d'une traduction darija exploitable dans intitule_i18n ou points."""
    i18n = getattr(question, "intitule_i18n", None)
    if isinstance(i18n, dict):
        for cle in ("dar", "darija"):
            val = str(i18n.get(cle) or "").strip()
            if val:
                return True

    points = getattr(question, "points", None)
    if isinstance(points, dict):
        for valeur_point in points.values():
            if isinstance(valeur_point, dict):
                for cle in ("dar", "darija"):
                    val = str(valeur_point.get(cle) or "").strip()
                    if val:
                        return True
    return False


def _a_audio_darija(question, traductions_darija_ids=None):
    """Verifie la disponibilite d'un audio darija sans promesse."""
    if traductions_darija_ids is not None and getattr(question, "id", None) in traductions_darija_ids:
        return True

    audio_champ = getattr(question, "audio_darija", None) or getattr(
        question, "audio_url", None
    )
    if audio_champ:
        return True

    if hasattr(question, "traductions_darija"):
        try:
            for trad in question.traductions_darija.all():
                if getattr(trad, "audio_actif", False) or getattr(trad, "audio_fichier", None):
                    return True
        except Exception:
            return False
    return False


def construire_badges_question_mre(
    question,
    langue=LANGUE_FR,
    questions_avec_audio_ids=None,
):
    """Retourne les badges C1 et mentions honnetes sans promesse pour une question MRE."""
    langue_norm = _normaliser_langue_c1(langue)
    mentions = MENTIONS_HONNETES_C1[langue_norm]

    bo_lie = _a_article_bo_lie(question)
    darija_dispo = _a_traduction_darija(question)
    audio_dispo = _a_audio_darija(question, questions_avec_audio_ids)

    return {
        "question_id": getattr(question, "id", None),
        "langue": langue_norm,
        "bo_lie": {
            "actif": bo_lie,
            "pacte_generable": bo_lie,
            "mention": None if bo_lie else mentions["sans_bo"],
        },
        "traduction_darija": {
            "disponible": darija_dispo,
            "mention": None if darija_dispo else mentions["sans_darija"],
        },
        "audio": {
            "disponible": audio_dispo,
            "mention": None if audio_dispo else mentions["sans_audio"],
        },
    }
