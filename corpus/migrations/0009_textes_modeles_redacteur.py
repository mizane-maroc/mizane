"""Textes des modeles d'actes corriges (test avocat live du
8 decembre 2026) : l'objet saisi remplit l'en-tete, les pieces
sont inserees, la signature n'est plus dupliquee, les modeles
bilingues deviennent des actes structures avec accents, et tous
les champs du formulaire sont utilises.

Les textes sont aussi repris dans la fixture
(fixtures/mizane-donnees.jsonl.gz), qui est la source relue a
chaque demarrage, et dans
corpus/services_modeles_bilingues.py pour les modeles bilingues.
"""
from django.db import migrations

MENTION_BILINGUE = (
    "Modele de travail bilingue. L'avocat relit, adapte, signe et reste "
    "seul auteur et responsable. Mizane ne produit pas un acte final."
)
MENTION_BILINGUE_AR = (
    "نموذج عمل يراجعه المحامي ويوقعه ويبقى المسؤول عنه."
)

# (type_acte, domaine_modele) : (texte francais, texte arabe ou "")
TEXTES_MODELES = {
    ("mise_en_demeure", "autre"): (
        "{ville}, le {date}\n\n"
        "De : {nom_expediteur}, {adresse_expediteur}\n"
        "À : {nom_destinataire}, {adresse_destinataire}\n\n"
        "Objet : {objet_du_litige}\n\n"
        "Madame, Monsieur,\n\n"
        "Je vous écris au sujet de {objet_du_litige}.\n\n"
        "Les faits sont les suivants : {faits}.\n\n"
        "Malgré mes demandes précédentes, la situation n'a pas été "
        "régularisée à ce jour.\n\n"
        "Par la présente, je vous mets en demeure de {demande_precise}, "
        "dans un délai de {delai} jours à compter de la réception de "
        "ce courrier.\n\n"
        "Je joins à la présente les pièces suivantes : {pieces}.\n\n"
        "À défaut de régularisation dans ce délai, je me réserve le "
        "droit d'engager les démarches prévues par la loi pour faire "
        "valoir mes droits.\n\n"
        "Veuillez agréer, Madame, Monsieur, l'expression de mes "
        "salutations distinguées.\n\n"
        "{nom_expediteur}",
        "",
    ),
    ("requete", "autre"): (
        "À Monsieur le Président du {tribunal}\n\n"
        "Requête présentée par : {nom}, {adresse}\n"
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
        "{adresse}",
        "",
    ),
    ("conclusions", "autre"): (
        "Tribunal : {tribunal}\n"
        "Dossier numéro : {numero_dossier}\n\n"
        "Conclusions pour : {nom_partie}, {qualite_partie}\n"
        "Contre : {nom_partie_adverse}, {adresse_partie_adverse}\n\n"
        "Objet : {objet_du_litige}\n\n"
        "En réponse à : {acte_adverse}\n\n"
        "Rappel des faits : {faits}.\n\n"
        "Discussion : {arguments}.\n\n"
        "Moyens : {moyens}.\n\n"
        "Délai sollicité : {delai} jours.\n\n"
        "Par ces motifs, il est demandé au tribunal de : {demandes}.\n\n"
        "Pièces jointes : {pieces}.\n\n"
        "Fait à {ville}, le {date}.\n\n"
        "{nom_avocat}\n"
        "{adresse_expediteur}",
        "",
    ),
    ("memoire_en_defense", "autre"): (
        "Tribunal : {tribunal}\n"
        "Dossier numéro : {numero_dossier}\n\n"
        "Mémoire en défense pour : {nom_partie}, {qualite_partie}\n"
        "En réponse à : {acte_adverse}\n\n"
        "Objet : {objet_du_litige}\n\n"
        "Rappel des faits : {faits}.\n\n"
        "Moyens de défense : {moyens}.\n\n"
        "Par ces motifs, il est demandé au tribunal de : {demandes}.\n\n"
        "Pièces jointes : {pieces}.\n\n"
        "Fait à {ville}, le {date}.\n\n"
        "{nom_avocat}\n"
        "{adresse_expediteur}",
        "",
    ),
    ("requete", "moudawana"): (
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
        "{adresse}\n\n" + MENTION_BILINGUE,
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
        "{adresse}\n\n" + MENTION_BILINGUE_AR,
    ),
    ("mise_en_demeure", "travail"): (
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
        "{adresse}\n\n" + MENTION_BILINGUE,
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
        "{adresse}\n\n" + MENTION_BILINGUE_AR,
    ),
    ("mise_en_demeure", "baux"): (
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
        "{adresse}\n\n" + MENTION_BILINGUE,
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
        "{adresse}\n\n" + MENTION_BILINGUE_AR,
    ),
    ("requete", "societe"): (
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
        "{adresse}\n\n" + MENTION_BILINGUE,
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
        "{adresse}\n\n" + MENTION_BILINGUE_AR,
    ),
}


def appliquer_textes(apps, schema_editor):
    ModeleActe = apps.get_model("corpus", "ModeleActe")
    for (type_acte, domaine_modele), (texte_fr, texte_ar) in (
        TEXTES_MODELES.items()
    ):
        ModeleActe.objects.filter(
            type_acte=type_acte, domaine_modele=domaine_modele
        ).update(texte_modele=texte_fr, texte_modele_ar=texte_ar)


def retirer_textes(apps, schema_editor):
    # Migration de contenu : pas de retour en arriere, les anciens
    # textes restent remplaces (la fixture d'origine les contenait).
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("corpus", "0008_modeleacte_avocat_validateur_and_more"),
    ]

    operations = [
        migrations.RunPython(appliquer_textes, retirer_textes),
    ]
