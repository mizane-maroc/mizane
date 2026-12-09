"""Texte corrige de la Requete generale (modele 2, type_acte
requete, domaine_modele autre) : test avocat live du 9 decembre
2026. L'ancien texte n'avait aucun placeholder pour le numero
de dossier, la qualite de la partie, les arguments ni les
moyens ; le nouveau texte est un acte structure sur le modele
des requetes bilingues (modeles 5 et 8), avec les memes
variables. Meme mecanisme RunPython que la migration 0009, dont
le dict a ete mis a jour avec le meme texte pour coherence."""
from django.db import migrations

TEXTE_REQUETE_AUTRE = (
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
    "{adresse}"
)


def appliquer_textes(apps, schema_editor):
    ModeleActe = apps.get_model("corpus", "ModeleActe")
    ModeleActe.objects.filter(
        type_acte="requete", domaine_modele="autre"
    ).update(texte_modele=TEXTE_REQUETE_AUTRE)


def retirer_textes(apps, schema_editor):
    # Migration de contenu : pas de retour en arriere, l'ancien
    # texte reste remplace (la fixture d'origine le contenait).
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("corpus", "0009_textes_modeles_redacteur"),
    ]

    operations = [
        migrations.RunPython(appliquer_textes, retirer_textes),
    ]
