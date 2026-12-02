"""Branchements prepares CMI et WhatsApp Business.

Le code est en place et teste en simulation. L'activation reelle
exige la societe, l'affiliation CMI et le compte WhatsApp Business.
Tant que les drapeaux restent faux, aucun envoi ni paiement reel
n'est simule comme reussi.
"""
from django.conf import settings


class BranchementNonActif(Exception):
    pass


def payer_cmi(montant, reference):
    if not getattr(settings, "MIZANE_CMI_ACTIF", False):
        raise BranchementNonActif("CMI non actif : societe et affiliation requises.")
    raise BranchementNonActif("CMI actif mais passerelle non configuree.")


def envoyer_whatsapp_business(numero, message):
    if not getattr(settings, "MIZANE_WHATSAPP_BUSINESS_ACTIF", False):
        raise BranchementNonActif("WhatsApp Business non actif : compte officiel requis.")
    raise BranchementNonActif("WhatsApp Business actif mais passerelle non configuree.")
