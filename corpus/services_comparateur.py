"""Comparateur avant-apres deterministe (paquet dev3 n 5, deuxieme
des trois axes).

Construit, pour une veille publiee et validee, la structure de
comparaison entre l'ancien texte officiel et le nouveau : textes
arabes officiels inchanges, traduction francaise quand elle existe,
segments de difference calcules de facon deterministe, bloc de
parametres changes seulement quand ils sont structures et verifies,
phrase neutre et fixe quand le texte touche un dossier de
l'utilisateur ou un domaine qu'il suit.

Regles :
- Porte unique : rien n'est construit si la veille n'est pas au
  statut « publie » avec l'avis ecrit de l'avocat recu.
- Les textes officiels sont affiches tels quels : aucun nettoyage,
  aucun controle de libelle ne s'applique a eux (un texte officiel
  contient legitimement des annees et, en couverture medicale, le
  mot « remboursement »). Les controles (motifs Miroir, conseil,
  promesses « garanti » et « rembourse », tirets) ne portent que
  sur les libelles produits par la plateforme : phrases fixes,
  reference et valeurs de parametres.
- Aucune IA generative a l'execution, aucun conseil personnalise,
  aucune prediction.
"""

import difflib
import re

from communs.constantes import LANGUE_AR, LANGUE_DARIJA, LANGUE_EN, LANGUE_FR
from corpus.models_veille import AbonnementDomaineVeille, ArchiveArticleBO
from corpus.services_veille import construire_url_bo_pdf
from dossiers.gabarits_alerte_impact import valider_libelle_deterministe

_RE_TIRET_CADRATIN = re.compile(r"[–—]")
_MOTIFS_PROMESSE_INTERDITS = (
    re.compile(r"\bgaranti\w*\b", re.IGNORECASE),
    re.compile(r"\brembours\w*\b", re.IGNORECASE),
)

PHRASES_CORRESPONDANCE_DOSSIER = {
    LANGUE_FR: (
        "Ce texte concerne une disposition associee a un element de votre dossier."
    ),
    LANGUE_AR: "يتعلق هذا النص بمقتضى مرتبط بعنصر من ملفكم.",
    LANGUE_DARIJA: "Had nass kayt3llq b chi haja kayna f lmilf dyalk.",
    LANGUE_EN: "This text relates to a provision linked to an item in your file.",
}

PHRASES_CORRESPONDANCE_THEME = {
    LANGUE_FR: "Ce texte releve d'un theme que vous suivez dans votre veille.",
    LANGUE_AR: "يندرج هذا النص ضمن مجال تتابعونه في الرصد.",
    LANGUE_DARIJA: "Had nass tab3 l domaine lli ktsiviw f rrasd.",
    LANGUE_EN: "This text falls under a topic you follow in your watch.",
}


class ErreurLibelleComparateurInterdit(Exception):
    """Levee si un libelle produit par la plateforme contient une
    promesse interdite ou un motif interdit."""


def _verifier_promesses(texte):
    for motif in _MOTIFS_PROMESSE_INTERDITS:
        if motif.search(texte):
            raise ErreurLibelleComparateurInterdit(
                f"Terme interdit detecte dans le libelle : {motif.pattern}"
            )


def nettoyer_texte_comparateur(texte: str) -> str:
    """Nettoie et valide un libelle statique produit par la
    plateforme (phrases fixes) : tirets retires, promesses
    interdites, puis controle Miroir et conseil complet."""
    propre = _RE_TIRET_CADRATIN.sub("-", texte or "").strip()
    if not propre:
        return ""
    _verifier_promesses(propre)
    valider_libelle_deterministe(propre)
    return propre


def _nettoyer_donnee(texte: str) -> str:
    """Nettoie une donnee affichee dans un libelle assemble
    (reference, valeur de parametre) : tirets retires et promesses
    interdites seulement. Le controle Miroir complet ne s'applique
    pas aux donnees, qui contiennent legitimement des dates et des
    montants (meme discipline que les gabarits de l'alerte
    d'impact et que le parcours WhatsApp guide)."""
    propre = _RE_TIRET_CADRATIN.sub("-", texte or "").strip()
    if not propre:
        return ""
    _verifier_promesses(propre)
    return propre


def est_veille_publiee_validee(veille) -> bool:
    """Porte unique : publication validee ET avis ecrit de
    l'avocat recu."""
    if veille is None:
        return False
    return getattr(veille, "statut", None) == "publie" and bool(
        getattr(veille, "avis_avocat_recu", False)
    )


def calculer_segments_diff_deterministes(texte_avant: str, texte_apres: str) -> list[dict]:
    """Segments de difference entre les deux textes officiels,
    calcules de facon deterministe. Les textes sont officiels :
    ils sont segmentes tels quels, sans nettoyage ni controle."""
    avant = texte_avant or ""
    apres = texte_apres or ""
    matcher = difflib.SequenceMatcher(None, avant, apres, autojunk=False)
    segments = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        segments.append(
            {
                "type": tag,
                "texte_avant": avant[i1:i2],
                "texte_apres": apres[j1:j2],
            }
        )
    return segments


def extraire_parametres_verifies(parametres_corpus: dict | None) -> list[dict]:
    """Retourne uniquement les parametres structures et verifies
    dans le corpus.

    Cles reconnues : delai, montant, condition,
    date_entree_en_vigueur. Une entree n'est retenue que si elle
    est un dict marque verifie=True avec une valeur non vide ;
    sinon le bloc est absent (liste vide).
    """
    if not isinstance(parametres_corpus, dict):
        return []
    cles_autorisees = ("delai", "montant", "condition", "date_entree_en_vigueur")
    sortie = []
    for cle in cles_autorisees:
        entree = parametres_corpus.get(cle)
        if isinstance(entree, dict) and entree.get("verifie") is True:
            valeur = _nettoyer_donnee(str(entree.get("valeur") or ""))
            if valeur:
                sortie.append(
                    {
                        "parametre": cle,
                        "valeur": valeur,
                        "reference_bo": _nettoyer_donnee(
                            str(entree.get("reference_bo") or "")
                        ),
                    }
                )
    return sortie


def phrase_correspondance_neutre(
    *,
    utilisateur,
    veille,
    dossier=None,
    langue: str = LANGUE_FR,
) -> str | None:
    """Phrase neutre et fixe si l'article figure dans les textes
    applicables du dossier (prioritaire) ou si le domaine est
    suivi par l'utilisateur dans sa veille. Sinon None."""
    langue_code = (
        langue
        if langue in (LANGUE_FR, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN)
        else LANGUE_FR
    )
    article = getattr(veille, "article", None)
    domaine = getattr(veille, "domaine", None) or getattr(article, "domaine", None)

    correspond_dossier = False
    if dossier is not None and article is not None:
        textes_ids = getattr(dossier, "textes_applicables", None) or []
        correspond_dossier = article.pk in set(textes_ids)

    correspond_theme = False
    if utilisateur is not None and domaine is not None:
        correspond_theme = AbonnementDomaineVeille.objects.filter(
            utilisateur=utilisateur,
            domaine=domaine,
            actif=True,
        ).exists()

    if correspond_dossier:
        return nettoyer_texte_comparateur(PHRASES_CORRESPONDANCE_DOSSIER[langue_code])
    if correspond_theme:
        return nettoyer_texte_comparateur(PHRASES_CORRESPONDANCE_THEME[langue_code])
    return None


def _nature_normalisee(veille, diff_details) -> str:
    """Nature du changement en minuscules. Le pipeline de veille
    n'emet que AJOUTE, MODIFIE et ABROGE (un article remplace par
    un nouveau texte est un MODIFIE) ; « remplace » est rabattu
    sur « modifie » par prudence."""
    nature = (
        diff_details.get("nature")
        or getattr(veille, "nature_changement", "")
        or "modifie"
    )
    nature = str(nature).strip().lower()
    if nature == "remplace":
        nature = "modifie"
    return nature


def construire_comparaison_avant_apres(
    *,
    veille,
    utilisateur=None,
    dossier=None,
    langue: str = LANGUE_FR,
    parametres_corpus: dict | None = None,
) -> dict | None:
    """Construit la structure de comparaison avant/apres,
    uniquement si la veille est publiee et validee. Les textes
    officiels sont retournes inchanges."""
    if not est_veille_publiee_validee(veille):
        return None

    diff_details = getattr(veille, "diff_details", None) or {}
    article = getattr(veille, "article", None)

    archive_plus_recente = (
        ArchiveArticleBO.objects.filter(article=article)
        .order_by("-version_numero")
        .first()
        if article is not None
        else None
    )

    texte_avant = diff_details.get("ancien_texte_arabe")
    if texte_avant is None:
        texte_avant = (
            archive_plus_recente.texte_arabe_archive
            if archive_plus_recente is not None
            else ""
        )
    texte_apres = diff_details.get("nouveau_texte_arabe")
    if texte_apres is None:
        texte_apres = getattr(veille, "texte_arabe_nouveau", "") or (
            getattr(article, "texte_arabe", "") if article is not None else ""
        )

    bo_numero = getattr(veille, "bo_numero_detecte", "") or (
        getattr(article, "bo_numero", "") if article is not None else ""
    )
    bo_date = getattr(veille, "bo_date_source", None) or (
        getattr(article, "bo_date", None) if article is not None else None
    )

    url_bo_arabe = ""
    if bo_numero and bo_date is not None:
        try:
            url_bo_arabe = construire_url_bo_pdf(bo_numero, bo_date.year, langue="ar")
        except Exception:
            url_bo_arabe = ""

    loi_num = getattr(veille, "loi_numero", "") or (
        getattr(article, "loi_numero", "") if article is not None else ""
    )
    art_num = getattr(veille, "article_numero", "") or (
        getattr(article, "article_numero", "") if article is not None else ""
    )

    reference_arabe_officielle = _nettoyer_donnee(
        f"Texte arabe officiel : Loi {loi_num}, art. {art_num}"
        f" - Bulletin officiel n° {bo_numero}"
    )

    return {
        "statut_publication": "publie",
        "avis_avocat_recu": True,
        "disposition_mobile": "empile_sur_mobile_cote_a_cote_desktop",
        "reference_arabe_officielle": reference_arabe_officielle,
        "bo_numero": bo_numero,
        "bo_date": bo_date.isoformat() if bo_date else None,
        "url_texte_arabe_bo": url_bo_arabe,
        "nature_changement": _nature_normalisee(veille, diff_details),
        "texte_avant_arabe": texte_avant or "",
        "texte_apres_arabe": texte_apres or "",
        "traduction_francaise_avant": (
            archive_plus_recente.traduction_francaise_archive
            if archive_plus_recente is not None
            else ""
        ),
        "traduction_francaise_apres": getattr(veille, "traduction_fr_nouvelle", "")
        or (getattr(article, "traduction_francaise", "") if article is not None else ""),
        "segments_diff": calculer_segments_diff_deterministes(
            texte_avant or "", texte_apres or ""
        ),
        "parametres_changes": extraire_parametres_verifies(parametres_corpus),
        "phrase_correspondance": phrase_correspondance_neutre(
            utilisateur=utilisateur,
            veille=veille,
            dossier=dossier,
            langue=langue,
        ),
    }
