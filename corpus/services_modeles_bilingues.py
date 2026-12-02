"""Modeles bilingues arabe et francais a validation avocat."""

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from corpus.models import ModeleActe

MENTION_MODELE_BILINGUE = (
    "Modele de travail bilingue. L'avocat relit, adapte, signe et reste "
    "seul auteur et responsable. Mizane ne produit pas un acte final."
)

MODELES_BILINGUES = [
    {
        "domaine_modele": "moudawana",
        "type_acte": ModeleActe.TYPE_REQUETE,
        "texte_modele": (
            "Requete Moudawana. Parties : {nom}. Ville : {ville}. "
            "Objet : {objet}. Faits a verifier par l'avocat : {faits}. "
            "Pieces jointes : {pieces}. " + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "طلب في مدونة الأسرة. الأطراف: {nom}. المدينة: {ville}. "
            "الموضوع: {objet}. الوقائع التي يتحقق منها المحامي: {faits}. "
            "الوثائق المرفقة: {pieces}. نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
    {
        "domaine_modele": "travail",
        "type_acte": ModeleActe.TYPE_MISE_EN_DEMEURE,
        "texte_modele": (
            "Mise en demeure travail. Employeur : {nom}. Ville : {ville}. "
            "Objet : {objet}. Faits dates a verifier : {faits}. "
            "Pieces jointes : {pieces}. " + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "إنذار في قانون الشغل. المشغل: {nom}. المدينة: {ville}. "
            "الموضوع: {objet}. الوقائع المؤرخة التي يتحقق منها المحامي: {faits}. "
            "الوثائق المرفقة: {pieces}. نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
    {
        "domaine_modele": "baux",
        "type_acte": ModeleActe.TYPE_MISE_EN_DEMEURE,
        "texte_modele": (
            "Mise en demeure bail. Destinataire : {nom}. Ville : {ville}. "
            "Objet : {objet}. Faits dates a verifier : {faits}. "
            "Pieces jointes : {pieces}. " + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "إنذار في الكراء. المرسل إليه: {nom}. المدينة: {ville}. "
            "الموضوع: {objet}. الوقائع المؤرخة التي يتحقق منها المحامي: {faits}. "
            "الوثائق المرفقة: {pieces}. نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
    {
        "domaine_modele": "societe",
        "type_acte": ModeleActe.TYPE_REQUETE,
        "texte_modele": (
            "Requete societe. Societe ou partie : {nom}. Ville : {ville}. "
            "Objet : {objet}. Faits a verifier par l'avocat : {faits}. "
            "Pieces jointes : {pieces}. " + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "طلب في الشركات. الشركة أو الطرف: {nom}. المدينة: {ville}. "
            "الموضوع: {objet}. الوقائع التي يتحقق منها المحامي: {faits}. "
            "الوثائق المرفقة: {pieces}. نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
]


def creer_modeles_bilingues_a_valider():
    crees = []
    for definition in MODELES_BILINGUES:
        modele, cree = ModeleActe.objects.get_or_create(
            domaine_modele=definition["domaine_modele"],
            type_acte=definition["type_acte"],
            texte_modele=definition["texte_modele"],
            defaults={
                "texte_modele_ar": definition["texte_modele_ar"],
                "statut": "a_valider",
                "validation_avocat": False,
            },
        )
        if cree:
            crees.append(modele)
    return crees


def valider_modele_bilingue(modele, avocat):
    if avocat is None or not avocat.justificatif_barreau_verifie:
        raise PermissionDenied("Validation reservee aux avocats verifies.")
    if not modele.texte_modele_ar.strip():
        raise PermissionDenied("Texte arabe manquant pour ce modele bilingue.")
    modele.validation_avocat = True
    modele.date_validation_avocat = timezone.localdate()
    modele.avocat_validateur = avocat
    modele.statut = "actif"
    modele.save(
        update_fields=[
            "validation_avocat",
            "date_validation_avocat",
            "avocat_validateur",
            "statut",
            "modifie_le",
        ]
    )
    return modele
