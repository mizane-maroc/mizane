from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("communaute", "0004_sessioncrise"),
    ]

    operations = [
        migrations.AlterField(
            model_name="notebourse",
            name="statut",
            field=models.CharField(
                choices=[
                    ("brouillon", "Brouillon"),
                    ("publie", "Publie"),
                    ("retire", "Retire"),
                ],
                default="brouillon",
                max_length=20,
                verbose_name="Statut",
            ),
        ),
        migrations.AddField(
            model_name="notebourse",
            name="statut_relecture",
            field=models.CharField(
                choices=[
                    ("non_relue", "Non relue"),
                    ("en_relecture", "En relecture"),
                    ("relue", "Relue"),
                    ("a_corriger", "A corriger"),
                ],
                default="non_relue",
                max_length=20,
                verbose_name="Statut de relecture",
            ),
        ),
        migrations.AddField(
            model_name="notebourse",
            name="date_relecture",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="Date de relecture"
            ),
        ),
        migrations.AddField(
            model_name="notebourse",
            name="date_mise_a_jour_contenu",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Date de mise a jour du contenu",
            ),
        ),
        migrations.AddField(
            model_name="notebourse",
            name="date_retrait",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="Date de retrait"
            ),
        ),
        migrations.AddField(
            model_name="notebourse",
            name="motif_retrait",
            field=models.CharField(
                blank=True, max_length=255, verbose_name="Motif de retrait"
            ),
        ),
        migrations.CreateModel(
            name="SignalementNoteBourse",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "cree_le",
                    models.DateTimeField(
                        auto_now_add=True, verbose_name="Cree le"
                    ),
                ),
                (
                    "modifie_le",
                    models.DateTimeField(
                        auto_now=True, verbose_name="Modifie le"
                    ),
                ),
                (
                    "motif",
                    models.CharField(
                        choices=[
                            ("inexact", "Information inexacte"),
                            ("obsolete", "Information obsolete"),
                            (
                                "secret_client",
                                "Secret client ou donnee sensible",
                            ),
                            ("hors_sujet", "Hors sujet"),
                            ("autre", "Autre motif"),
                        ],
                        default="autre",
                        max_length=30,
                        verbose_name="Motif",
                    ),
                ),
                ("detail", models.TextField(blank=True, verbose_name="Detail")),
                (
                    "statut",
                    models.CharField(
                        choices=[
                            ("ouvert", "Ouvert"),
                            ("traite", "Traite"),
                        ],
                        default="ouvert",
                        max_length=20,
                        verbose_name="Statut",
                    ),
                ),
                (
                    "date_traitement",
                    models.DateTimeField(
                        blank=True,
                        null=True,
                        verbose_name="Date de traitement",
                    ),
                ),
                (
                    "avocat_rapporteur",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="signalements_bourse",
                        to="comptes.avocat",
                        verbose_name="Avocat rapporteur",
                    ),
                ),
                (
                    "note",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="signalements",
                        to="communaute.notebourse",
                        verbose_name="Note signalee",
                    ),
                ),
            ],
            options={
                "verbose_name": "Signalement note Bourse",
                "verbose_name_plural": "Signalements notes Bourse",
                "ordering": ["-cree_le"],
            },
        ),
    ]
