"""Convention d'honoraires et recu de provision prepares pour l'avocat.

Mizane prepare le document. L'avocat relit, signe et reste
responsable. Mizane ne detient jamais l'argent du client et ne
prend aucune commission sur les honoraires.
"""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from comptes.models import nettoyer_texte_simple
from dossiers.models import DocumentHonoraires

MENTION_HONORAIRES = (
    "Document prepare par Mizane pour relecture. L'avocat relit, "
    "signe et reste seul responsable. Mizane ne detient jamais "
    "l'argent du client et ne prend aucune commission."
)


def _montant(valeur):
    if valeur in (None, ""):
        return None
    try:
        montant = Decimal(str(valeur))
    except InvalidOperation as exc:
        raise ValidationError("Montant invalide.") from exc
    if montant < 0:
        raise ValidationError("Le montant ne peut pas etre negatif.")
    return montant


def _texte_document(dossier, avocat, type_document, honoraires, provision):
    nom_client = nettoyer_texte_simple(dossier.citoyen.nom_complet)
    nom_avocat = nettoyer_texte_simple(avocat.nom_complet)
    barreau_avocat = nettoyer_texte_simple(avocat.barreau)
    if type_document == DocumentHonoraires.TYPE_RECU_PROVISION:
        titre = "Recu de provision"
        corps = (
            f"Je soussigne {nom_avocat}, avocat au barreau de "
            f"{barreau_avocat}, atteste avoir recu de {nom_client} une "
            f"provision de {provision or 'montant a completer'} DH pour "
            f"le dossier {dossier.titre}. La provision est versee "
            "directement a l'avocat. Mizane ne detient pas cet argent."
        )
    else:
        titre = "Convention d'honoraires"
        corps = (
            f"Entre {nom_client} et {nom_avocat}, avocat au "
            f"barreau de {barreau_avocat}. Objet : {dossier.titre}. "
            f"Honoraires convenus : {honoraires or 'montant a completer'} DH. "
            f"Provision visee : {provision or 'aucune provision visee'} DH. "
            "Les honoraires et la provision sont regles directement "
            "entre le client et l'avocat. Mizane ne detient pas l'argent "
            "et ne prend aucune commission."
        )
    return f"{titre}\n\n{corps}\n\n{MENTION_HONORAIRES}\n\nSignature de l'avocat :"


def preparer_document_honoraires(
    dossier, avocat, type_document, montant_honoraires_mad=None, montant_provision_mad=None
):
    if dossier.avocat_id != avocat.pk:
        raise PermissionDenied("Seul l'avocat du dossier peut preparer ce document.")
    if type_document not in dict(DocumentHonoraires.TYPES):
        raise ValidationError("Type de document inconnu.")
    honoraires = _montant(montant_honoraires_mad)
    provision = _montant(montant_provision_mad)
    if type_document == DocumentHonoraires.TYPE_RECU_PROVISION and provision is None:
        raise ValidationError("Le recu de provision exige le montant recu par l'avocat.")
    document = DocumentHonoraires(
        dossier=dossier,
        avocat=avocat,
        type_document=type_document,
        montant_honoraires_mad=honoraires,
        montant_provision_mad=provision,
        texte_prepare=_texte_document(
            dossier, avocat, type_document, honoraires, provision
        ),
        statut=DocumentHonoraires.STATUT_A_RELIR,
        mizane_detient_argent=False,
    )
    document.full_clean()
    document.save()
    return document


def marquer_document_signe(document, avocat, relecture_confirmee=False):
    if document.avocat_id != avocat.pk:
        raise PermissionDenied("Seul l'avocat responsable peut signer ce document.")
    if not relecture_confirmee:
        raise ValidationError("La relecture par l'avocat doit etre confirmee avant signature.")
    document.statut = DocumentHonoraires.STATUT_SIGNE_AVOCAT
    document.date_signature = timezone.now()
    document.full_clean()
    document.save(update_fields=["statut", "date_signature", "modifie_le"])
    return document
