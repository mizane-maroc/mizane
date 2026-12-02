"""Recu PDF unique par paiement. Un seul recu par paiement : un
second appel renvoie le meme recu. Le PDF est genere en francais
seulement, police Helvetica integree, sans rendu arabe.
"""
import logging
from io import BytesIO

from django.core.files.base import ContentFile
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from communs.pdf_arabe import (
    contient_arabe,
    enregistrer_police_arabe_reportlab,
    formater_paragraphe_arabe_pdf,
    formater_texte_arabe_pdf,
)
from paiements.models import RecuPaiement

log = logging.getLogger("mizane.paiements.recu")

MENTION = (
    "Montants en dirhams (DH) toutes taxes comprises, "
    "sans frais caches."
)


def _format_date(valeur):
    """Date au format ISO, ou chaine vide si absente."""
    if valeur is None:
        return ""
    if hasattr(valeur, "isoformat"):
        return valeur.isoformat()
    return str(valeur)


def _numero_recu(paiement, date_paiement):
    """Numero R-AAAAMMJJ-XXXXXXXX : date de confirmation puis id
    du paiement sur 8 chiffres. La date est celle du Maroc
    (timezone.localdate), pas celle UTC, pour rester coherente
    avec l'heure marocaine."""
    return "R-%s-%08d" % (
        timezone.localdate(date_paiement).strftime("%Y%m%d"),
        paiement.id,
    )


def generer_pdf_recu(paiement, numero, date_paiement):
    """PDF du recu, en francais seulement, police Helvetica."""
    abonnement = paiement.abonnement
    if abonnement is not None:
        formule = abonnement.get_type_abonnement_display()
        periode = "%s au %s" % (
            _format_date(abonnement.date_debut),
            _format_date(abonnement.date_fin),
        )
    else:
        formule = ""
        periode = ""
    lignes = [
        ("Recu de paiement Mizane", True),
        ("Numero : %s" % numero, False),
        (
            "Reference de transaction : %s"
            % (paiement.reference_transaction or ""),
            False,
        ),
        (
            "Date de paiement : %s" % _format_date(date_paiement),
            False,
        ),
        ("Formule : %s" % formule, False),
        ("Periode couverte : %s" % periode, False),
        ("Montant TTC : %s DH" % paiement.montant, False),
        (MENTION, False),
    ]
    style_titre = ParagraphStyle(
        "titre", fontName="Helvetica-Bold", fontSize=16, leading=20
    )
    style_corps = ParagraphStyle(
        "corps", fontName="Helvetica", fontSize=11, leading=15
    )
    # Libelles dynamiques pouvant contenir de l'arabe ou du
    # darija (reference de transaction, formule) : police Noto
    # Sans Arabic si le fichier est present, Helvetica sinon.
    # Le texte francais garde sa mise en page et sa police
    # habituelles, sans aucun changement.
    police_arabe = enregistrer_police_arabe_reportlab()
    style_corps_arabe = ParagraphStyle(
        "corps_arabe",
        fontName=police_arabe,
        fontSize=11,
        leading=15,
    )
    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Recu de paiement Mizane",
        author="Mizane",
    )
    histoire = []
    for texte, est_titre in lignes:
        if est_titre:
            style = style_titre
            texte_affiche = texte
        elif contient_arabe(texte):
            style = style_corps_arabe
            # Decoupage en lignes logiques AVANT bidi : couper
            # apres bidi inverserait l'ordre des lignes (defaut
            # constate sur la page de controle P2.11).
            texte_affiche = formater_paragraphe_arabe_pdf(
                texte, A4[0] - 36 * mm, police_arabe, 11
            )
        else:
            style = style_corps
            texte_affiche = texte
        histoire.append(Paragraph(texte_affiche, style))
        histoire.append(Spacer(1, 4 * mm))
    doc.build(histoire)
    donnees = tampon.getvalue()
    if not donnees.startswith(b"%PDF"):
        raise RuntimeError("PDF invalide")
    return donnees


def assurer_recu(paiement, maintenant=None):
    """Un seul recu par paiement. Si le recu existe et que son
    fichier est present, le renvoyer. Sinon generer le PDF et
    enregistrer le recu, ou regenerer le fichier manquant."""
    maintenant = maintenant or timezone.now()
    date_paiement = paiement.confirme_le or maintenant
    numero = _numero_recu(paiement, date_paiement)
    recu, _cree = RecuPaiement.objects.get_or_create(
        paiement=paiement,
        defaults={"numero": numero, "cree_le": maintenant},
    )
    if recu.pdf and recu.pdf.storage.exists(recu.pdf.name):
        return recu
    pdf_octets = generer_pdf_recu(paiement, recu.numero, date_paiement)
    recu.pdf.save(
        recu.numero + ".pdf", ContentFile(pdf_octets), save=True
    )
    return recu
