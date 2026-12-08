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
            "À Monsieur le Président du {tribunal}\n\n"
            "Requête en matière de Moudawana présentée par : {nom}, {adresse}\n"
            "Qualité de la partie : {qualite_partie}\n"
            "Contre : {destinataire_nom}, {destinataire_adresse}\n\n"
            "Objet : {objet}\n"
            "Dossier numéro : {numero_dossier}\n\n"
            "Monsieur le Président,\n\n"
            "J'ai l'honneur de vous exposer les faits suivants : {faits}.\n\n"
            "Arguments : {arguments}.\n\n"
            "Moyens : {moyens}.\n\n"
            "En réponse à : {acte_adverse}.\n\n"
            "Pour ces motifs, je vous demande de bien vouloir : {demande}, "
            "dans un délai de {delai} jours.\n\n"
            "Je joins à la présente les pièces suivantes : {pieces}.\n\n"
            "Fait à {ville}, le {date}.\n\n"
            "{nom}\n"
            "{adresse}\n\n" + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "إلى السيد رئيس {tribunal}\n\n"
            "طلب في مدونة الأسرة مقدم من : {nom}، {adresse}\n"
            "صفة الطرف : {qualite_partie}\n"
            "ضد : {destinataire_nom}، {destinataire_adresse}\n\n"
            "الموضوع : {objet}\n"
            "رقم الملف : {numero_dossier}\n\n"
            "سيدي الرئيس،\n\n"
            "يشرفني أن أعرض عليكم الوقائع التالية : {faits}.\n\n"
            "الحجج : {arguments}.\n\n"
            "الوسائل : {moyens}.\n\n"
            "ردا على : {acte_adverse}.\n\n"
            "لهذه الأسباب، أطلب منكم : {demande}، في أجل {delai} يوما.\n\n"
            "أرفق بهذا الطلب الوثائق التالية : {pieces}.\n\n"
            "حرر في {ville}، بتاريخ {date}.\n\n"
            "{nom}\n"
            "{adresse}\n\n"
            "نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
    {
        "domaine_modele": "travail",
        "type_acte": ModeleActe.TYPE_MISE_EN_DEMEURE,
        "texte_modele": (
            "{ville}, le {date}\n\n"
            "De : {nom}, {adresse}\n"
            "À : {destinataire_nom}, {destinataire_adresse}\n\n"
            "Objet : {objet}\n\n"
            "Madame, Monsieur,\n\n"
            "Je vous écris au sujet de {objet}.\n\n"
            "Les faits sont les suivants : {faits}.\n\n"
            "Par la présente, je vous mets en demeure de {demande}, "
            "dans un délai de {delai} jours à compter de la réception de "
            "ce courrier.\n\n"
            "Je joins à la présente les pièces suivantes : {pieces}.\n\n"
            "À défaut de régularisation dans ce délai, je me réserve le "
            "droit d'engager les démarches prévues par la loi pour faire "
            "valoir mes droits.\n\n"
            "Veuillez agréer, Madame, Monsieur, l'expression de mes "
            "salutations distinguées.\n\n"
            "{nom}\n"
            "{adresse}\n\n" + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "{ville}، بتاريخ {date}\n\n"
            "من : {nom}، {adresse}\n"
            "إلى : {destinataire_nom}، {destinataire_adresse}\n\n"
            "الموضوع : {objet}\n\n"
            "سيدتي، سيدي،\n\n"
            "أكتب إليكم بخصوص {objet}.\n\n"
            "الوقائع هي كالتالي : {faits}.\n\n"
            "بموجب هذه الرسالة، أنذركم بـ {demande}، في أجل {delai} يوما "
            "من تاريخ استلام هذه الرسالة.\n\n"
            "أرفق بهذه الرسالة الوثائق التالية : {pieces}.\n\n"
            "وفي حال عدم التسوية داخل هذا الأجل، أحتفظ بحقي في اتخاذ "
            "الإجراءات التي يقرها القانون للدفاع عن حقوقي.\n\n"
            "وتفضلوا بقبول فائق الاحترام والتقدير.\n\n"
            "{nom}\n"
            "{adresse}\n\n"
            "نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
    {
        "domaine_modele": "baux",
        "type_acte": ModeleActe.TYPE_MISE_EN_DEMEURE,
        "texte_modele": (
            "{ville}, le {date}\n\n"
            "De : {nom}, {adresse}\n"
            "À : {destinataire_nom}, {destinataire_adresse}\n\n"
            "Objet : {objet}\n\n"
            "Madame, Monsieur,\n\n"
            "Je vous écris au sujet de {objet}.\n\n"
            "Les faits sont les suivants : {faits}.\n\n"
            "Par la présente, je vous mets en demeure de {demande}, "
            "dans un délai de {delai} jours à compter de la réception de "
            "ce courrier.\n\n"
            "Je joins à la présente les pièces suivantes : {pieces}.\n\n"
            "À défaut de régularisation dans ce délai, je me réserve le "
            "droit d'engager les démarches prévues par la loi pour faire "
            "valoir mes droits.\n\n"
            "Veuillez agréer, Madame, Monsieur, l'expression de mes "
            "salutations distinguées.\n\n"
            "{nom}\n"
            "{adresse}\n\n" + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "{ville}، بتاريخ {date}\n\n"
            "من : {nom}، {adresse}\n"
            "إلى : {destinataire_nom}، {destinataire_adresse}\n\n"
            "الموضوع : {objet}\n\n"
            "سيدتي، سيدي،\n\n"
            "أكتب إليكم بخصوص {objet}.\n\n"
            "الوقائع هي كالتالي : {faits}.\n\n"
            "بموجب هذه الرسالة، أنذركم بـ {demande}، في أجل {delai} يوما "
            "من تاريخ استلام هذه الرسالة.\n\n"
            "أرفق بهذه الرسالة الوثائق التالية : {pieces}.\n\n"
            "وفي حال عدم التسوية داخل هذا الأجل، أحتفظ بحقي في اتخاذ "
            "الإجراءات التي يقرها القانون للدفاع عن حقوقي.\n\n"
            "وتفضلوا بقبول فائق الاحترام والتقدير.\n\n"
            "{nom}\n"
            "{adresse}\n\n"
            "نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
        ),
    },
    {
        "domaine_modele": "societe",
        "type_acte": ModeleActe.TYPE_REQUETE,
        "texte_modele": (
            "À Monsieur le Président du {tribunal}\n\n"
            "Requête en matière de droit des sociétés présentée par : "
            "{nom}, {adresse}\n"
            "Qualité de la partie : {qualite_partie}\n"
            "Contre : {destinataire_nom}, {destinataire_adresse}\n\n"
            "Objet : {objet}\n"
            "Dossier numéro : {numero_dossier}\n\n"
            "Monsieur le Président,\n\n"
            "J'ai l'honneur de vous exposer les faits suivants : {faits}.\n\n"
            "Arguments : {arguments}.\n\n"
            "Moyens : {moyens}.\n\n"
            "En réponse à : {acte_adverse}.\n\n"
            "Pour ces motifs, je vous demande de bien vouloir : {demande}, "
            "dans un délai de {delai} jours.\n\n"
            "Je joins à la présente les pièces suivantes : {pieces}.\n\n"
            "Fait à {ville}, le {date}.\n\n"
            "{nom}\n"
            "{adresse}\n\n" + MENTION_MODELE_BILINGUE
        ),
        "texte_modele_ar": (
            "إلى السيد رئيس {tribunal}\n\n"
            "طلب في قانون الشركات مقدم من : {nom}، {adresse}\n"
            "صفة الطرف : {qualite_partie}\n"
            "ضد : {destinataire_nom}، {destinataire_adresse}\n\n"
            "الموضوع : {objet}\n"
            "رقم الملف : {numero_dossier}\n\n"
            "سيدي الرئيس،\n\n"
            "يشرفني أن أعرض عليكم الوقائع التالية : {faits}.\n\n"
            "الحجج : {arguments}.\n\n"
            "الوسائل : {moyens}.\n\n"
            "ردا على : {acte_adverse}.\n\n"
            "لهذه الأسباب، أطلب منكم : {demande}، في أجل {delai} يوما.\n\n"
            "أرفق بهذا الطلب الوثائق التالية : {pieces}.\n\n"
            "حرر في {ville}، بتاريخ {date}.\n\n"
            "{nom}\n"
            "{adresse}\n\n"
            "نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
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
