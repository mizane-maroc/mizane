"""Service deterministe de construction du badge source BO visible (lot B, B2)."""

from datetime import date, datetime

from communs.constantes import LANGUE_AR, LANGUE_DARIJA, LANGUE_EN, LANGUE_FR

MENTION_EN_COURS_DE_VERIFICATION = {
    LANGUE_FR: "source en cours de verification",
    LANGUE_AR: "المصدر قيد التحقق",
    LANGUE_DARIJA: "source en cours de verification",
    LANGUE_EN: "source under verification",
}

TITRE_FICHE_RAPPEL_LEGAL = "Fiche de Rappel Legal"


def _normaliser_langue_b2(langue):
    """Normalise le code langue vers fr, ar, dar ou en avec repli sur fr."""
    code = (langue or "").strip().lower()
    if code in ("darija", "dar"):
        return LANGUE_DARIJA
    if code in (LANGUE_FR, LANGUE_AR, LANGUE_EN):
        return code
    return LANGUE_FR


def _formater_date_iso(valeur):
    """Formate une date ou datetime en chaine ISO AAAA-MM-JJ, ou None."""
    if valeur is None:
        return None
    if isinstance(valeur, datetime):
        return valeur.date().isoformat()
    if isinstance(valeur, date):
        return valeur.isoformat()
    texte = str(valeur).strip()
    return texte if texte else None


def nettoyer_titre_document_genere(titre):
    """Garantit l'absence du mot Officiel dans un titre de document genere."""
    texte = str(titre or "").strip()
    if not texte:
        return TITRE_FICHE_RAPPEL_LEGAL
    if "officiel" in texte.lower():
        return TITRE_FICHE_RAPPEL_LEGAL
    return texte


def construire_badge_bo_depuis_article(article, langue=LANGUE_FR):
    """Construit le badge BO a partir d'un ArticleBO ou d'un dict d'attributs.

    Si le numero du BO est absent ou vide, retourne la mention explicite
    'source en cours de verification' sans inventer de badge.
    """
    langue_norm = _normaliser_langue_b2(langue)
    mention_attente = MENTION_EN_COURS_DE_VERIFICATION[langue_norm]

    if article is None:
        return {
            "valide": False,
            "est_verifie": False,
            "bo_numero": None,
            "bo_page": None,
            "date_derniere_verification": None,
            "mention": mention_attente,
            "texte_badge": mention_attente,
        }

    if isinstance(article, dict):
        bo_numero = str(article.get("bo_numero") or "").strip()
        bo_page = str(article.get("bo_page") or "").strip()
        date_verif = (
            article.get("date_derniere_verification")
            if article.get("date_derniere_verification") is not None
            else article.get("date_verification")
        )
    else:
        bo_numero = str(getattr(article, "bo_numero", "") or "").strip()
        bo_page = str(getattr(article, "bo_page") or "").strip()
        date_verif = getattr(article, "date_verification", None)

    if not bo_numero:
        return {
            "valide": False,
            "est_verifie": False,
            "bo_numero": None,
            "bo_page": bo_page or None,
            "date_derniere_verification": _formater_date_iso(date_verif),
            "mention": mention_attente,
            "texte_badge": mention_attente,
        }

    date_iso = _formater_date_iso(date_verif)
    parties = [f"BO n {bo_numero}"]
    if bo_page:
        parties.append(f"p. {bo_page}")
    if date_iso:
        parties.append(f"verifie le {date_iso}")

    return {
        "valide": True,
        "est_verifie": True,
        "bo_numero": bo_numero,
        "bo_page": bo_page or None,
        "date_derniere_verification": date_iso,
        "mention": None,
        "texte_badge": " | ".join(parties),
    }


def construire_badge_bo_question(question, langue=LANGUE_FR):
    """Construit le badge BO pour une QuestionVerifiee (et ses articles lies).

    Ne cree jamais de badge invente : prend le premier article lie portant un
    bo_numero reel en base, ou renvoie la mention d'attente de verification.
    """
    langue_norm = _normaliser_langue_b2(langue)
    mention_attente = MENTION_EN_COURS_DE_VERIFICATION[langue_norm]

    if question is None:
        return construire_badge_bo_depuis_article(None, langue=langue_norm)

    articles_mgr = getattr(question, "articles", None)
    if articles_mgr is not None:
        for article in articles_mgr.all().order_by("id"):
            badge = construire_badge_bo_depuis_article(article, langue=langue_norm)
            if badge["valide"]:
                if not badge["date_derniere_verification"]:
                    date_q = _formater_date_iso(
                        getattr(question, "date_derniere_verification", None)
                    )
                    if date_q:
                        badge["date_derniere_verification"] = date_q
                        parties = [f"BO n {badge['bo_numero']}"]
                        if badge["bo_page"]:
                            parties.append(f"p. {badge['bo_page']}")
                        parties.append(f"verifie le {date_q}")
                        badge["texte_badge"] = " | ".join(parties)
                return badge

    return {
        "valide": False,
        "est_verifie": False,
        "bo_numero": None,
        "bo_page": None,
        "date_derniere_verification": _formater_date_iso(
            getattr(question, "date_derniere_verification", None)
        ),
        "mention": mention_attente,
        "texte_badge": mention_attente,
    }


def construire_contexte_badge_ecrans(
    question=None,
    article=None,
    titre_document=None,
    langue=LANGUE_FR,
):
    """Retourne un contexte uniforme pour question, parcours, Pacte et MRE."""
    langue_norm = _normaliser_langue_b2(langue)
    if article is not None:
        badge = construire_badge_bo_depuis_article(article, langue=langue_norm)
    else:
        badge = construire_badge_bo_question(question, langue=langue_norm)

    return {
        "badge_bo": badge,
        "titre_document": nettoyer_titre_document_genere(titre_document),
        "ecrans_couverts": ["question", "parcours", "pacte", "mre"],
    }
