from django.db import migrations

MODELES = [
    (
        "mise_en_demeure",
        "{ville}, le {date}\n\nDe : {nom_expediteur}, {adresse_expediteur}\nÀ : {nom_destinataire}, {adresse_destinataire}\n\nObjet : Mise en demeure\n\nMadame, Monsieur,\n\nJe vous écris au sujet de {objet_du_litige}.\n\nLes faits sont les suivants : {faits}.\n\nMalgré mes demandes précédentes, la situation n'a pas été régularisée à ce jour.\n\nPar la présente, je vous mets en demeure de {demande_precise}, dans un délai de {delai} jours à compter de la réception de ce courrier.\n\nÀ défaut de régularisation dans ce délai, je me réserve le droit d'engager les démarches prévues par la loi pour faire valoir mes droits.\n\nVeuillez agréer, Madame, Monsieur, l'expression de mes salutations distinguées.\n\n{nom_expediteur}\n{signature}",
    ),
    (
        "requete",
        "À Monsieur le Président du {tribunal}\n\nRequête présentée par : {nom_requerant}, {adresse_requerant}\nContre : {nom_partie_adverse}, {adresse_partie_adverse}\n\nObjet : {objet_de_la_requete}\n\nMonsieur le Président,\n\nJ'ai l'honneur de vous exposer les faits suivants : {faits}.\n\nPour ces motifs, je vous demande de bien vouloir : {demandes}.\n\nJe joins à la présente les pièces suivantes : {liste_des_pieces}.\n\nFait à {ville}, le {date}.\n\n{nom_requerant}\n{signature}",
    ),
    (
        "conclusions",
        "Tribunal : {tribunal}\nDossier numéro : {numero_dossier}\n\nConclusions pour : {nom_partie}, {qualite_partie}\nContre : {nom_partie_adverse}\n\nRappel des faits : {faits}.\n\nDiscussion : {arguments}.\n\nPar ces motifs, il est demandé au tribunal de : {demandes}.\n\nFait à {ville}, le {date}.\n\n{nom_avocat}\n{signature}",
    ),
    (
        "memoire_en_defense",
        "Tribunal : {tribunal}\nDossier numéro : {numero_dossier}\n\nMémoire en défense pour : {nom_partie}, {qualite_partie}\nEn réponse à : {acte_adverse}\n\nRappel des faits : {faits}.\n\nMoyens de défense : {moyens}.\n\nPar ces motifs, il est demandé au tribunal de : {demandes}.\n\nFait à {ville}, le {date}.\n\n{nom_avocat}\n{signature}",
    ),
]


def creer_modeles(apps, schema_editor):
    ModeleActe = apps.get_model("corpus", "ModeleActe")
    for type_acte, texte in MODELES:
        ModeleActe.objects.get_or_create(
            type_acte=type_acte,
            defaults={"texte_modele": texte, "statut": "actif"},
        )


def retirer_modeles(apps, schema_editor):
    ModeleActe = apps.get_model("corpus", "ModeleActe")
    ModeleActe.objects.filter(type_acte__in=[t for t, _ in MODELES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("corpus", "0004_abonnementdomaineveille_dossier_origine_and_more"),
    ]

    operations = [
        migrations.RunPython(creer_modeles, retirer_modeles),
    ]
