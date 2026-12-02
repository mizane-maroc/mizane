"""Lien et QR de paiement Mobile Money. Le lien pointe vers
l'agregateur sandbox provisoire ; jamais en production.
"""
from urllib.parse import urlencode

from django.conf import settings
from reportlab.graphics import renderSVG
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.units import mm


def generer_lien_paiement_mobile_money(paiement):
    """Lien de paiement avec le montant exact. Leve une erreur
    explicite si l'URL de l'agregateur n'est pas configuree :
    jamais de lien invente."""
    base = getattr(settings, "MIZANE_URL_AGREGATEUR_PAIEMENT", "")
    if not base:
        raise ValueError(
            "URL de l'agregateur de paiement non configuree "
            "(MIZANE_URL_AGREGATEUR_PAIEMENT)."
        )
    requete = urlencode(
        {
            "commande": paiement.id,
            "montant": str(paiement.montant),
            "devise": "MAD",
        }
    )
    return "%s?%s" % (base, requete)


def generer_qr_svg(lien):
    """QR code du lien, en SVG."""
    widget = QrCodeWidget(lien)
    x0, y0, x1, y1 = widget.getBounds()
    taille = 50 * mm
    dessin = Drawing(
        taille,
        taille,
        transform=[
            taille / (x1 - x0),
            0,
            0,
            taille / (y1 - y0),
            0,
            0,
        ],
    )
    dessin.add(widget)
    return renderSVG.drawToString(dessin)
