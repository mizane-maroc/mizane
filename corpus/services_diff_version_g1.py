"""Service deterministe de diff juridique visuel et texte en vigueur a la date du (lot G, G1)."""

from datetime import date, datetime
import difflib

from corpus.models import ArchiveArticleBO, ArticleBO

MENTION_TEXTE_ARABE_FAIT_FOI_G1 = (
    "Seul le texte arabe du Bulletin officiel fait foi ; "
    "toute traduction francaise est signalee comme traduction."
)


def _normaliser_date_g1(valeur):
    """Convertit une date, un datetime ou une chaine ISO AAAA-MM-JJ en objet date."""
    if valeur is None:
        return None
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    texte = str(valeur).strip()
    if not texte:
        return None
    return date.fromisoformat(texte)


def _date_archive_effective(archive):
    """Retourne la date de reference d'une archive (publie_le ou archive_le)."""
    dt = getattr(archive, "publie_le", None) or getattr(archive, "archive_le", None)
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return dt.date()
    if isinstance(dt, date):
        return dt
    return None


def reconstruire_texte_en_vigueur_a_date(article, date_cible):
    """Reconstruit le texte d'un ArticleBO en vigueur a la date_cible.

    Utilise l'historique ArchiveArticleBO : si des archives ont ete publiees
    apres date_cible, le texte en vigueur a cette date correspond au texte
    archive au moment de la premiere publication posterieure a date_cible.
    Sinon, l'etat courant de l'article est en vigueur a cette date.
    """
    if not isinstance(article, ArticleBO):
        raise ValueError("Un ArticleBO existant est requis.")

    cible = _normaliser_date_g1(date_cible)
    if cible is None:
        raise ValueError("Une date cible valide est requise.")

    archives = list(
        ArchiveArticleBO.objects.filter(article=article).order_by("version_numero", "id")
    )

    version_retenue = None
    texte_arabe = article.texte_arabe or ""
    traduction_fr = article.traduction_francaise or ""
    bo_numero = article.bo_numero or ""
    bo_date = article.bo_date
    bo_page = article.bo_page or ""
    source_etat = "etat_courant"

    for archive in archives:
        date_arch = _date_archive_effective(archive)
        if date_arch is not None and date_arch > cible:
            texte_arabe = archive.texte_arabe_archive or ""
            traduction_fr = archive.traduction_francaise_archive or ""
            bo_numero = archive.bo_numero or ""
            bo_date = archive.bo_date
            bo_page = archive.bo_page or ""
            version_retenue = archive.version_numero
            source_etat = "archive_version"
            break

    return {
        "article_id": article.id,
        "loi_numero": article.loi_numero,
        "article_numero": article.article_numero,
        "date_cible": cible.isoformat(),
        "source_etat": source_etat,
        "version_archive_numero": version_retenue,
        "statut_actuel_article": article.statut,
        "bo_numero": bo_numero,
        "bo_date": bo_date.isoformat() if bo_date is not None else None,
        "bo_page": bo_page,
        "texte_arabe": texte_arabe,
        "traduction_francaise": traduction_fr,
        "texte_arabe_fait_foi": True,
        "traduction_signalee_comme_traduction": True,
        "mention_regle": MENTION_TEXTE_ARABE_FAIT_FOI_G1,
    }


def construire_diff_visuel_article(
    texte_avant,
    texte_apres,
    label_avant="version_precedente",
    label_apres="version_courante",
):
    """Calcule un diff ligne par ligne deterministe entre deux versions d'un texte."""
    lignes_avant = (texte_avant or "").splitlines()
    lignes_apres = (texte_apres or "").splitlines()

    diff_unifie = list(
        difflib.unified_diff(
            lignes_avant,
            lignes_apres,
            fromfile=label_avant,
            tofile=label_apres,
            lineterm="",
        )
    )

    lignes_detail = []
    for ligne in difflib.ndiff(lignes_avant, lignes_apres):
        if ligne.startswith("- "):
            lignes_detail.append({"type": "supprime", "contenu": ligne[2:]})
        elif ligne.startswith("+ "):
            lignes_detail.append({"type": "ajoute", "contenu": ligne[2:]})
        elif ligne.startswith("  "):
            lignes_detail.append({"type": "inchangé", "contenu": ligne[2:]})

    return {
        "a_changements": bool(diff_unifie),
        "unified_diff": diff_unifie,
        "lignes": lignes_detail,
        "mention_regle": MENTION_TEXTE_ARABE_FAIT_FOI_G1,
    }


def comparer_article_a_deux_dates(article, date_avant, date_apres):
    """Compare l'etat en vigueur d'un ArticleBO entre deux dates (arabe et traduction FR)."""
    etat_avant = reconstruire_texte_en_vigueur_a_date(article, date_avant)
    etat_apres = reconstruire_texte_en_vigueur_a_date(article, date_apres)

    diff_arabe = construire_diff_visuel_article(
        texte_avant=etat_avant["texte_arabe"],
        texte_apres=etat_apres["texte_arabe"],
        label_avant=f"arabe_{etat_avant['date_cible']}",
        label_apres=f"arabe_{etat_apres['date_cible']}",
    )
    diff_traduction_fr = construire_diff_visuel_article(
        texte_avant=etat_avant["traduction_francaise"],
        texte_apres=etat_apres["traduction_francaise"],
        label_avant=f"traduction_fr_{etat_avant['date_cible']}",
        label_apres=f"traduction_fr_{etat_apres['date_cible']}",
    )

    return {
        "article_id": article.id,
        "loi_numero": article.loi_numero,
        "article_numero": article.article_numero,
        "etat_avant": etat_avant,
        "etat_apres": etat_apres,
        "diff_texte_arabe": diff_arabe,
        "diff_traduction_francaise": diff_traduction_fr,
        "texte_arabe_fait_foi": True,
        "mention_regle": MENTION_TEXTE_ARABE_FAIT_FOI_G1,
    }
