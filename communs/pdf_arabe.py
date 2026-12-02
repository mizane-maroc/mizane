"""Rendu arabe et darija dans les PDF ReportLab (point P2.11).

ReportLab ne gere ni la ligature arabe ni l'ordre droite a
gauche. Chaque texte passe donc par arabic-reshaper (lettres
liees) puis par python-bidi (ordre visuel droite a gauche)
avant d'etre confie a ReportLab, avec la police Noto Sans
Arabic (licence OFL) quand son fichier est present.

Regles :
- le tiret cadratin (U+2014) et le demi-cadratin (U+2013) sont
  interdits partout : ils sont remplaces par "-" avant tout
  traitement. Les deux caracteres sont ecrits ici en
  echappement Unicode pour que ce fichier lui-meme ne les
  contienne pas ;
- un texte sans aucun caractere arabe est renvoye tel quel
  (apres suppression des tirets) : le francais garde sa police
  Helvetica habituelle ;
- si la police Noto Sans Arabic est absente, on replie sur
  Helvetica sans jamais planter.
"""
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from django.conf import settings
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import stringWidth
from xml.sax.saxutils import escape

TIRET_CADRATIN = "\u2014"
TIRET_DEMI_CADRATIN = "\u2013"

NOM_POLICE_ARABE = "NotoSansArabic"
NOM_POLICE_REPLI = "Helvetica"
FICHIER_POLICE_ARABE = (
    Path("static") / "fonts" / "NotoSansArabic-Regular.ttf"
)

# Plages Unicode considerees comme arabes : arabe de base,
# supplement, arabe etendu A, formes de presentation A et B.
PLAGES_ARABES = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)


def contient_arabe(texte):
    """Vrai si le texte contient au moins un caractere arabe."""
    if not texte:
        return False
    for caractere in texte:
        code = ord(caractere)
        for debut, fin in PLAGES_ARABES:
            if debut <= code <= fin:
                return True
    return False


def _supprimer_tirets(texte):
    """Remplace les tirets interdits par un trait d'union simple."""
    return texte.replace(TIRET_CADRATIN, "-").replace(
        TIRET_DEMI_CADRATIN, "-"
    )


def formater_texte_arabe_pdf(texte):
    """Prepare un texte pour ReportLab.

    Sans arabe : texte renvoye tel quel, tirets interdits
    supprimes. Avec arabe : lettres liees (reshaper) puis
    ordre visuel droite a gauche (bidi).
    """
    if not texte:
        return ""
    texte = _supprimer_tirets(texte)
    if not contient_arabe(texte):
        return texte
    return get_display(arabic_reshaper.reshape(texte))


def chemin_police_arabe():
    """Chemin du fichier de police, ancre a BASE_DIR."""
    return settings.BASE_DIR / FICHIER_POLICE_ARABE


def enregistrer_police_arabe_reportlab(chemin=None):
    """Enregistre Noto Sans Arabic dans ReportLab si le fichier
    existe. Renvoie le nom de police a utiliser : le nom arabe
    quand l'enregistrement a reussi, "Helvetica" sinon. Ne leve
    jamais d'exception : un repli propre vaut mieux qu'un PDF
    qui ne se genere pas."""
    if chemin is None:
        chemin = chemin_police_arabe()
    chemin = Path(chemin)
    if not chemin.is_file():
        return NOM_POLICE_REPLI
    try:
        if NOM_POLICE_ARABE not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(
                TTFont(NOM_POLICE_ARABE, str(chemin))
            )
            pdfmetrics.registerFontFamily(
                NOM_POLICE_ARABE,
                normal=NOM_POLICE_ARABE,
                bold=NOM_POLICE_ARABE,
                italic=NOM_POLICE_ARABE,
                boldItalic=NOM_POLICE_ARABE,
            )
        return NOM_POLICE_ARABE
    except Exception:
        return NOM_POLICE_REPLI


def nom_police_arabe_ou_repli():
    """Nom de la police arabe si elle est deja enregistree,
    "Helvetica" sinon. Utile pour choisir un style sans
    re-enregistrer la police a chaque appel."""
    if NOM_POLICE_ARABE in pdfmetrics.getRegisteredFontNames():
        return NOM_POLICE_ARABE
    return NOM_POLICE_REPLI


def _largeur_affichee(texte, nom_police, taille_police):
    """Largeur en points du texte tel qu'il sera dessine
    (formes de presentation arabes). En cas d'echec de mesure,
    estimation prudente pour ne jamais planter la generation
    du PDF."""
    try:
        return stringWidth(
            arabic_reshaper.reshape(_supprimer_tirets(texte)),
            nom_police,
            taille_police,
        )
    except Exception:
        return len(texte) * taille_police * 0.6


def decouper_paragraphe_arabe(texte, largeur_max, nom_police,
                              taille_police):
    """Decoupe un texte logique en lignes d'affichage, dans
    l'ordre logique, pour ReportLab.

    Sans arabe : [texte] tel quel (tirets supprimes), ReportLab
    coupe lui-meme, le francais n'a pas besoin de bidi. Avec
    arabe : chaque ligne logique est coupee sur la largeur
    disponible AVANT reshaping et bidi, puis chaque ligne est
    formatee separement. Couper apres bidi inverserait l'ordre
    des lignes : la premiere ligne affichee contiendrait la fin
    logique du paragraphe, et le texte se lirait de bas en
    haut (defaut constate sur la page de controle P2.11).
    """
    if not texte:
        return [""]
    texte = _supprimer_tirets(texte)
    if not contient_arabe(texte):
        return [texte]
    lignes = []
    for morceau in texte.split("\n"):
        mots = morceau.split(" ")
        ligne_courante = ""
        for mot in mots:
            candidat = (
                ligne_courante + " " + mot
                if ligne_courante
                else mot
            )
            if (
                ligne_courante
                and _largeur_affichee(
                    candidat, nom_police, taille_police
                )
                > largeur_max
            ):
                lignes.append(
                    formater_texte_arabe_pdf(ligne_courante)
                )
                ligne_courante = mot
            else:
                ligne_courante = candidat
        lignes.append(formater_texte_arabe_pdf(ligne_courante))
    return lignes


def formater_paragraphe_arabe_pdf(texte, largeur_max, nom_police,
                                  taille_police):
    """Texte pret pour un Paragraph ReportLab : lignes
    d'affichage dans l'ordre logique, jointes par <br/>.
    Les lignes sont echappees ici, ne pas echapper a nouveau
    a l'appel."""
    lignes = decouper_paragraphe_arabe(
        texte, largeur_max, nom_police, taille_police
    )
    return "<br/>".join(escape(ligne) for ligne in lignes)
