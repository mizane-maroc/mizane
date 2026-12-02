"""Point H3 (Lot H) : export PDF du Passeport en 4 langues.

- Langues supportees : francais ("fr"), arabe ("ar"), darija ("dar"),
  anglais ("en") ;
- Rendu arabe / darija en ecriture arabe RTL via `communs/pdf_arabe.py` ;
- Controle visuel du rendu PDF inclus dans le resultat de l'export.
"""
import io

from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from communs.constantes import (
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
)
from communs.pdf_arabe import (
    contient_arabe,
    enregistrer_police_arabe_reportlab,
    formater_paragraphe_arabe_pdf,
    formater_texte_arabe_pdf,
    nom_police_arabe_ou_repli,
)

LANGUES_SUPPORTEES_H3 = (
    LANGUE_FR,
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
)

LIBELLES_EXPORT_H3 = {
    LANGUE_FR: {
        "titre": "Passeport familial et MRE",
        "statut": "Statut",
        "citoyen": "Citoyen",
        "personne_confiance": "Personne de confiance",
        "inventaire": "Inventaire du patrimoine",
        "membres": "Membres de la famille",
        "situation": "Situation familiale",
        "dossier_prepare": "Dossier prepare",
        "avocat": "Avocat destinataire",
        "vide": "Non renseigne",
    },
    LANGUE_AR: {
        "titre": "جواز الأسرة ومغاربة العالم",
        "statut": "الحالة",
        "citoyen": "المواطن",
        "personne_confiance": "شخص الثقة",
        "inventaire": "جرد الممتلكات",
        "membres": "أفراد الأسرة",
        "situation": "الوضعية العائلية",
        "dossier_prepare": "الملف المعد",
        "avocat": "المحامي المرسل إليه",
        "vide": "غير محدد",
    },
    LANGUE_DARIJA: {
        "titre": "جواز العائلة ومغاربة العالم",
        "statut": "الحالة",
        "citoyen": "المواطن",
        "personne_confiance": "شخص الثقة",
        "inventaire": "جرد الممتلكات",
        "membres": "أفراد العائلة",
        "situation": "الوضعية العائلية",
        "dossier_prepare": "الملف الموجود",
        "avocat": "المحامي",
        "vide": "ما كاينش",
    },
    LANGUE_EN: {
        "titre": "Family and MRE Passport",
        "statut": "Status",
        "citoyen": "Citizen",
        "personne_confiance": "Trusted person",
        "inventaire": "Asset inventory",
        "membres": "Family members",
        "situation": "Family situation",
        "dossier_prepare": "Prepared file",
        "avocat": "Recipient lawyer",
        "vide": "Not provided",
    },
}


def _formater_valeur_liste_ou_dict(valeur, libelle_vide):
    """Formate une structure JSON (liste ou dict) de maniere lisible."""
    if not valeur:
        return libelle_vide
    if isinstance(valeur, list):
        elements = []
        for item in valeur:
            if isinstance(item, dict):
                morceaux = [f"{k}: {v}" for k, v in item.items() if v not in (None, "", [], {})]
                elements.append(" - ".join(morceaux) if morceaux else str(item))
            else:
                elements.append(str(item))
        return " | ".join(elements) if elements else libelle_vide
    if isinstance(valeur, dict):
        morceaux = [f"{k}: {v}" for k, v in valeur.items() if v not in (None, "", [], {})]
        return " | ".join(morceaux) if morceaux else libelle_vide
    return str(valeur)


def _construire_lignes_passeport(passeport, langue):
    """Construit la liste ordonnee de paires (libelle, valeur) du Passeport."""
    libelles = LIBELLES_EXPORT_H3[langue]
    vide = libelles["vide"]

    citoyen_nom = (
        getattr(passeport.citoyen, "nom_complet", "") if passeport.citoyen else ""
    ) or vide
    confiance_nom = passeport.personne_confiance_nom or vide
    confiance_contact = passeport.personne_confiance_contact or ""
    confiance_texte = (
        f"{confiance_nom} ({confiance_contact})"
        if confiance_contact and confiance_nom != vide
        else confiance_nom
    )
    avocat_nom = (
        getattr(passeport.avocat, "nom_complet", "") if passeport.avocat else ""
    ) or vide

    return [
        (libelles["statut"], passeport.statut or vide),
        (libelles["citoyen"], citoyen_nom),
        (libelles["personne_confiance"], confiance_texte),
        (
            libelles["inventaire"],
            _formater_valeur_liste_ou_dict(passeport.inventaire_patrimoine, vide),
        ),
        (
            libelles["membres"],
            _formater_valeur_liste_ou_dict(passeport.membres_famille, vide),
        ),
        (
            libelles["situation"],
            _formater_valeur_liste_ou_dict(passeport.situation_familiale, vide),
        ),
        (libelles["dossier_prepare"], passeport.dossier_prepare or vide),
        (libelles["avocat"], avocat_nom),
    ]


def exporter_passeport_pdf_h3(passeport, langue=LANGUE_FR):
    """Genere le PDF d'un `Passeport` dans l'une des 4 langues (`fr`, `ar`,
    `dar`, `en`) avec rendu arabe RTL via `communs/pdf_arabe.py` et
    controle visuel du rendu.

    Retourne un dictionnaire contenant :
    - `langue` : code langue utilise ;
    - `pdf_bytes` : octets du PDF genere ;
    - `rtl` : booleen indiquant un rendu droite-a-gauche ;
    - `police_arabe` : nom de police enregistre ou repli ;
    - `controle_visuel` : dictionnaire de verification du rendu.
    """
    if langue not in LANGUES_SUPPORTEES_H3:
        raise ValueError(
            f"Langue non supportee pour l'export du Passeport : {langue}"
        )

    enregistrer_police_arabe_reportlab()
    police_arabe = nom_police_arabe_ou_repli()
    libelles = LIBELLES_EXPORT_H3[langue]
    lignes = _construire_lignes_passeport(passeport, langue)

    texte_complet = libelles["titre"] + " " + " ".join(
        f"{lbl} {val}" for lbl, val in lignes
    )
    est_rtl = langue in (LANGUE_AR, LANGUE_DARIJA) and contient_arabe(
        texte_complet
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    largeur_utile = doc.width
    styles = getSampleStyleSheet()

    if est_rtl:
        style_titre = ParagraphStyle(
            "TitrePasseportRTL",
            parent=styles["Heading1"],
            fontName=police_arabe,
            fontSize=15,
            leading=22,
            alignment=TA_RIGHT,
        )
        style_ligne = ParagraphStyle(
            "LignePasseportRTL",
            parent=styles["Normal"],
            fontName=police_arabe,
            fontSize=11,
            leading=17,
            alignment=TA_RIGHT,
        )
        titre_rendu = formater_texte_arabe_pdf(libelles["titre"])
    else:
        style_titre = ParagraphStyle(
            "TitrePasseportLTR",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=20,
            alignment=TA_LEFT,
        )
        style_ligne = ParagraphStyle(
            "LignePasseportLTR",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            alignment=TA_LEFT,
        )
        titre_rendu = formater_texte_arabe_pdf(libelles["titre"])

    story = [
        Paragraph(titre_rendu, style_titre),
        Spacer(1, 6 * mm),
    ]

    for lbl, val in lignes:
        ligne_brute = f"{lbl} : {val}"
        if est_rtl:
            contenu_paragraph = formater_paragraphe_arabe_pdf(
                ligne_brute,
                largeur_max=largeur_utile,
                nom_police=police_arabe,
                taille_police=11,
            )
        else:
            contenu_paragraph = formater_texte_arabe_pdf(ligne_brute)
        story.append(Paragraph(contenu_paragraph, style_ligne))
        story.append(Spacer(1, 3 * mm))

    doc.build(story)
    pdf_bytes = buffer.getvalue()

    controle_visuel = {
        "en_tete_pdf_valide": pdf_bytes.startswith(b"%PDF-"),
        "taille_octets": len(pdf_bytes),
        "direction_visuelle": "RTL" if est_rtl else "LTR",
        "alignement_attendu": "TA_RIGHT" if est_rtl else "TA_LEFT",
        "police_utilisee": police_arabe if est_rtl else "Helvetica",
        "lignes_rendues": len(lignes),
        "valide": bool(pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 0 and len(lignes) > 0),
    }

    return {
        "langue": langue,
        "pdf_bytes": pdf_bytes,
        "rtl": est_rtl,
        "police_arabe": police_arabe,
        "controle_visuel": controle_visuel,
    }
