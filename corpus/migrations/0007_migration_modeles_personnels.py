from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("corpus", "0006_modelepersonnelavocat"),
    ]

    operations = [
        migrations.AddField(
            model_name="modelepersonnelavocat",
            name="statut_activation",
            field=models.CharField(
                choices=[
                    ("a_controler", "A controler avant activation"),
                    ("actif", "Actif dans le redacteur"),
                    ("archive", "Archive"),
                ],
                default="actif",
                max_length=20,
                verbose_name="Statut d'activation",
            ),
        ),
        migrations.AddField(
            model_name="modelepersonnelavocat",
            name="source_migration",
            field=models.CharField(
                choices=[
                    ("saisie", "Saisie directe"),
                    ("import_texte", "Import de texte"),
                    ("assistance", "Configuration assistee"),
                ],
                default="saisie",
                max_length=20,
                verbose_name="Source de migration",
            ),
        ),
        migrations.AddField(
            model_name="modelepersonnelavocat",
            name="date_controle_activation",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Date de controle avant activation",
            ),
        ),
        migrations.AddField(
            model_name="modelepersonnelavocat",
            name="note_controle",
            field=models.CharField(
                blank=True, max_length=255, verbose_name="Note de controle"
            ),
        ),
        migrations.AlterField(
            model_name="modelepersonnelavocat",
            name="texte",
            field=models.TextField(verbose_name="Texte du modele"),
        ),
    ]
