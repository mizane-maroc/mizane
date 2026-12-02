"""Migration Lot J1 : ajout du champ est_validateur_bo sur Avocat."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("comptes", "0004_lot4_f8_pilote"),
    ]

    operations = [
        migrations.AddField(
            model_name="avocat",
            name="est_validateur_bo",
            field=models.BooleanField(
                default=False,
                verbose_name="Avocat validateur BO",
            ),
        ),
    ]
