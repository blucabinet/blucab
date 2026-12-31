import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cabinet", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="CabinetShelf",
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
                    "name",
                    models.CharField(max_length=100, verbose_name="Shelf Name"),
                ),
                (
                    "cabinet",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="shelves",
                        to="cabinet.usercabinet",
                        verbose_name="Cabinet",
                    ),
                ),
            ],
            options={
                "verbose_name": "Shelf",
                "verbose_name_plural": "Shelves",
                "ordering": ["name"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("cabinet", "name"),
                        name="unique_cabinet_shelf_name",
                    )
                ],
            },
        ),
    ]
