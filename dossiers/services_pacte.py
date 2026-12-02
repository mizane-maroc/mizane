"""Fiche de Rappel Légal du Pacte Amiable Pré-Tribunal (cahier des
charges, section 4.14.5).

Le citoyen génère une fiche PDF qu'il envoie sur WhatsApp à son
propriétaire ou employeur pour régler à l'amiable, avant de
transmettre le dossier complet à un avocat (F8).

Règles appliquées :
- le nom est "Fiche de Rappel Légal", sans le mot "Officiel" : le
  document est celui du citoyen, pas celui d'une autorité ;
- ton factuel ("la loi dit X"), jamais une menace : les phrases
  du cadre ne contiennent aucun des mots de MENACES_PACTE, et
  la génération le vérifie à chaque fois ;
- la citation de la loi vient du corpus vérifié (point 2, puis
  point 1 en repli), jamais reformulée ;
- le QR code renvoie vers le Bulletin officiel (sgg.gov.ma), au
  PDF de l'édition citée. Motifs d'URL confirmés par les
  téléchargements vérifiés de la Semaine 2 (rapport
  RAPPORT-BLOC1-SEMAINE2.md, section 7.1) :
  récent : /BO/AR/3111/{année}/BO_{N}_Ar.pdf ;
  ancien : /BO/bo_ar/{année}/BO_{N}_Ar.pdf.
  La bascule est placée en 2022 (dernier BO ancien vérifié :
  7043 ; premiers BO récents vérifiés : 7082 et suivants) :
  c'est une inférence, pas une règle du SGG, et elle est
  signalée comme telle dans le rapport d'intégration ;
- aucune IA générative à l'exécution : le PDF est assemblé à
  partir du corpus et des champs du formulaire, rien d'autre.

Une fiche ne peut pas être générée si la question n'a aucune
référence complète au Bulletin officiel (numéro + année) : la
fonction lève ValueError au lieu de produire un QR incertain.
"""
import io
import re
from datetime import date
from xml.sax.saxutils import escape

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from communs.pdf_arabe import (
    contient_arabe,
    enregistrer_police_arabe_reportlab,
    formater_paragraphe_arabe_pdf,
    formater_texte_arabe_pdf,
)
from corpus.models import ArticleBO, QuestionVerifiee

ANNEE_BASCULE_BO_RECENT = 2022
DOMAINE_BO = "https://www.sgg.gov.ma"
TAILLE_QR_MM = 35
LONGUEUR_MAX_CITATION = 700

TITRE_FICHE = "Fiche de Rappel Légal"

# Phrases du cadre (hors citation de la loi) : ton factuel,
# jamais une menace. La génération vérifie qu'aucun mot de
# MENACES_PACTE n'y figure.
MENACES_PACTE = [
    "poursuite",
    "tribunal",
    "plainte",
    "sanction",
    "condamn",
    "huissier",
    "avocat",
    "justice",
    "expuls",
    "saisi",
]

MOIS_FR = {
    "janvier": 1,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
}

_MOTIF_BO = re.compile(
    r"BO n°\s*(\d+)\s+du\s+(\d{1,2})\s+("
    + "|".join(MOIS_FR)
    + r")\s+(\d{4})"
)


def extraire_reference_bo(texte):
    """(numéro BO, date) trouvés dans un texte du corpus ("BO n°
    5210 du 6 mai 2004"), ou None si le texte ne donne pas la
    référence complète."""
    if not texte:
        return None
    trouve = _MOTIF_BO.search(texte)
    if not trouve:
        return None
    numero, jour, mois, annee = trouve.groups()
    return (
        numero,
        date(int(annee), MOIS_FR[mois], int(jour)),
    )


def url_bo_pdf(bo_numero, bo_annee):
    """URL du PDF de l'édition du Bulletin officiel citée, selon
    les motifs vérifiés de la Semaine 2."""
    numero = str(bo_numero).strip()
    annee = int(bo_annee)
    if annee >= ANNEE_BASCULE_BO_RECENT:
        return (
            f"{DOMAINE_BO}/BO/AR/3111/{annee}/"
            f"BO_{numero}_Ar.pdf"
        )
    return f"{DOMAINE_BO}/BO/bo_ar/{annee}/BO_{numero}_Ar.pdf"


def reference_bo_pour_question(question):
    """Meilleure référence BO utilisable pour une question : l'article
    cité dans le point 2 du corpus, avec son numéro et sa date de
    BO. Le numéro et la date viennent de la ligne de l'article
    cité lui-même, ou du point 2 quand il les donne ("BO n° N du
    JJ mois AAAA"). Le BO d'un autre article de la même loi n'est
    jamais emprunté : un article peut avoir été modifié par une
    loi publiée dans un autre BO. En repli, quand le point 2 ne
    cite aucun article, le premier article lié qui porte une
    référence complète. Renvoie None si aucune référence complète
    n'existe : la fiche ne peut alors pas être générée."""
    articles = list(
        question.articles.all().order_by(
            "loi_numero", "article_numero"
        )
    )
    texte2, _ = question.texte_point(2, "fr")
    texte2 = texte2 or ""
    cite = re.search(
        r"art(?:icle)?s?\.?\s*(\d[\w-]*)",
        texte2,
        re.IGNORECASE,
    )
    loi_citee = None
    trouve_loi = re.search(
        r"loi n°\s*([\w-]+)", texte2, re.IGNORECASE
    )
    if trouve_loi:
        loi_citee = trouve_loi.group(1)
    else:
        lois_liees = sorted(set(a.loi_numero for a in articles))
        if len(lois_liees) == 1:
            loi_citee = lois_liees[0]
    article_cite = None
    if cite and loi_citee:
        article_cite = ArticleBO.objects.filter(
            loi_numero=loi_citee,
            article_numero=cite.group(1),
        ).first()
    bo_numero = None
    bo_date = None
    if (
        article_cite
        and article_cite.bo_numero
        and article_cite.bo_date
    ):
        bo_numero = article_cite.bo_numero
        bo_date = article_cite.bo_date
    if bo_numero is None:
        reference = extraire_reference_bo(texte2)
        if reference:
            bo_numero, bo_date = reference
    article = article_cite
    if article is None:
        for candidat in articles:
            if candidat.bo_numero and candidat.bo_date:
                article = candidat
                if bo_numero is None:
                    bo_numero = candidat.bo_numero
                    bo_date = candidat.bo_date
                break
        if article is None and articles:
            article = articles[0]
    if article is None or bo_numero is None or bo_date is None:
        return None
    return {
        "article": article,
        "bo_numero": bo_numero,
        "bo_date": bo_date,
    }


def _extraire_citation_loi(question):
    """Citation de la loi pour la fiche : la traduction française
    du point 2 quand elle existe, sinon l'explication simple du
    point 1. Texte du corpus, jamais reformulé, tronqué à
    LONGUEUR_MAX_CITATION caractères sur une fin de mot."""
    texte2, _ = question.texte_point(2, "fr")
    if texte2:
        position = texte2.find("Traduction française")
        if position >= 0:
            reste = texte2[position:]
            debut = reste.find("«")
            fin = (
                reste.find("»", debut + 1)
                if debut >= 0
                else -1
            )
            if debut >= 0 and fin > debut:
                citation = reste[debut + 1 : fin].strip()
                if len(citation) > 30:
                    return _tronquer(citation)
    texte1, _ = question.texte_point(1, "fr")
    return _tronquer(" ".join((texte1 or "").split()))


def _tronquer(texte):
    """Tronque un texte à LONGUEUR_MAX_CITATION caractères, sur
    une fin de mot, avec (...) si le texte est coupé."""
    texte = " ".join(texte.split())
    if len(texte) <= LONGUEUR_MAX_CITATION:
        return texte
    coupe = texte[:LONGUEUR_MAX_CITATION].rsplit(" ", 1)[0]
    return coupe + " (...)"


def _phrases_cadre(nom_citoyen, destinataire, question, reference):
    """Phrases du cadre de la fiche, hors citation de la loi.
    C'est ce texte que le contrôle anti-menace vérifie."""
    article = reference["article"]
    bo_date = reference["bo_date"]
    return [
        TITRE_FICHE,
        "Document rédigé par le citoyen, à partir des "
        "informations vérifiées de Mizane.",
        "Ce document ne vient d'aucune autorité. Il n'a aucune "
        "valeur officielle. Il rappelle seulement ce que dit la "
        "loi, pour régler une situation à l'amiable.",
        f"De la part de : {nom_citoyen or 'Nom à compléter'}",
        f"Destinataire : {destinataire or 'Nom à compléter'}",
        f"Sujet : {question.domaine.nom}",
        "La loi dit :",
        "Référence : Loi "
        f"{article.loi_numero}, article "
        f"{article.article_numero} (Bulletin officiel "
        f"n° {reference['bo_numero']} du "
        f"{bo_date.strftime('%d/%m/%Y')}).",
        "Pour vérifier ce rappel, scannez le QR code : il "
        "renvoie vers le Bulletin officiel (sgg.gov.ma).",
        "Je souhaite régler cette situation à l'amiable.",
        f"Fait le {date.today().strftime('%d/%m/%Y')}.",
        "Fiche préparée sur Mizane, à partir d'une question "
        "vérifiée au Bulletin officiel.",
    ]


def _verifier_cadre(phrases):
    """Vérifie qu'aucune phrase du cadre ne contient un mot de
    menace. Lève ValueError avec le mot trouvé sinon."""
    texte = " ".join(phrases).lower()
    for menace in MENACES_PACTE:
        if menace in texte:
            raise ValueError(
                f"Mot de menace dans le cadre : {menace}"
            )


def _image_qr(url):
    """Image PNG du QR code vers l'URL donnée, en mémoire."""
    code = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    code.add_data(url)
    code.make(fit=True)
    image = code.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def generer_fiche_pacte(question, nom_citoyen="", destinataire=""):
    """Génère la fiche PDF du Pacte pour une question vérifiée.
    Renvoie (octets PDF, infos) avec l'URL BO utilisée. Lève
    ValueError si la question n'a aucune référence BO complète.
    """
    reference = reference_bo_pour_question(question)
    if reference is None:
        raise ValueError(
            "Aucune référence complète au Bulletin officiel "
            "pour cette question : la fiche ne peut pas être "
            "générée."
        )
    url_bo = url_bo_pdf(
        reference["bo_numero"], reference["bo_date"].year
    )
    phrases = _phrases_cadre(
        nom_citoyen, destinataire, question, reference
    )
    _verifier_cadre(phrases)
    citation = _extraire_citation_loi(question)

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=TITRE_FICHE,
    )
    style_titre = ParagraphStyle(
        "Titre", fontName="Helvetica-Bold", fontSize=16,
        leading=20, spaceAfter=4 * mm,
    )
    style_normal = ParagraphStyle(
        "Normal", fontName="Helvetica", fontSize=11,
        leading=15, spaceAfter=3 * mm,
    )
    style_citation = ParagraphStyle(
        "Citation", fontName="Helvetica-Oblique", fontSize=11,
        leading=15, spaceAfter=3 * mm,
        leftIndent=6 * mm,
    )
    # Champs dynamiques pouvant contenir de l'arabe ou du
    # darija (nom, destinataire, domaine, citation) : police
    # Noto Sans Arabic si le fichier est present, Helvetica
    # sinon. Le texte francais garde sa mise en page et sa
    # police habituelles, sans aucun changement.
    police_arabe = enregistrer_police_arabe_reportlab()
    style_arabe = ParagraphStyle(
        "Arabe", fontName=police_arabe, fontSize=11,
        leading=15, spaceAfter=3 * mm,
    )
    style_citation_arabe = ParagraphStyle(
        "CitationArabe", fontName=police_arabe, fontSize=11,
        leading=15, spaceAfter=3 * mm,
        leftIndent=6 * mm,
    )

    def _paragraphe(texte, style_fr, style_ar):
        if contient_arabe(texte):
            # Decoupage en lignes logiques AVANT bidi : couper
            # apres bidi inverserait l'ordre des lignes (defaut
            # constate sur la page de controle P2.11).
            largeur = A4[0] - 40 * mm - style_ar.leftIndent
            return Paragraph(
                formater_paragraphe_arabe_pdf(
                    texte, largeur, police_arabe, 11
                ),
                style_ar,
            )
        return Paragraph(escape(texte), style_fr)

    elements = [
        Paragraph(escape(phrases[0]), style_titre),
        _paragraphe(phrases[1], style_normal, style_arabe),
        _paragraphe(phrases[2], style_normal, style_arabe),
        _paragraphe(phrases[3], style_normal, style_arabe),
        _paragraphe(phrases[4], style_normal, style_arabe),
        _paragraphe(phrases[5], style_normal, style_arabe),
        _paragraphe(phrases[6], style_normal, style_arabe),
        _paragraphe(citation, style_citation, style_citation_arabe),
        _paragraphe(phrases[7], style_normal, style_arabe),
        Image(
            _image_qr(url_bo),
            width=TAILLE_QR_MM * mm,
            height=TAILLE_QR_MM * mm,
        ),
        Spacer(1, 3 * mm),
        Paragraph(escape(url_bo), style_normal),
        Paragraph(escape(phrases[8]), style_normal),
        Paragraph(escape(phrases[9]), style_normal),
        Paragraph(escape(phrases[10]), style_normal),
        Paragraph(escape(phrases[11]), style_normal),
    ]
    document.build(elements)
    infos = {
        "loi_numero": reference["article"].loi_numero,
        "article_numero": reference["article"].article_numero,
        "bo_numero": reference["bo_numero"],
        "bo_date": reference["bo_date"],
        "url_bo": url_bo,
    }
    return buffer.getvalue(), infos
