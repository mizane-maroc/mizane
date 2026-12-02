from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("comptes", "0008_evaluationavocat"),
        ("corpus", "0005_modeles_actes_actifs"),
    ]

    operations = [
        migrations.CreateModel(
            name="ModelePersonnelAvocat",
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
                    models.DateTimeField(auto_now_add=True, verbose_name="Cree le"),
                ),
                (
                    "modifie_le",
                    models.DateTimeField(auto_now=True, verbose_name="Modifie le"),
                ),
                ("titre", models.CharField(max_length=200, verbose_name="Titre")),
                (
                    "type_acte",
                    models.CharField(
                        choices=[
                            ("mise_en_demeure", "Mise en demeure"),
                            ("requete", "Requete"),
                            ("conclusions", "Conclusions"),
                            ("memoire_en_defense", "Memoire en defense"),
                            ("autre", "Autre document"),
                        ],
                        default="autre",
                        max_length=30,
                        verbose_name="Type d'acte",
                    ),
                ),
                ("texte", models.TextField(verbose_name="Texte du modele")),
                (
                    "avocat",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="modeles_personnels",
                        to="comptes.avocat",
                        verbose_name="Avocat proprietaire",
                    ),
                ),
            ],
            options={
                "verbose_name": "Modele personnel d'avocat",
                "verbose_name_plural": "Modeles personnels d'avocats",
                "ordering": ["-modifie_le"],
            },
        ),
    ]
