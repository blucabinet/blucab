import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cabinet", "0001_initial"),
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterField(
                    model_name="inventorysession",
                    name="default_cabinet",
                    field=models.ForeignKey(
                        blank=True,
                        default=None,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="inventory_sessions",
                        to="cabinet.usercabinet",
                        verbose_name="Default cabinet",
                    ),
                ),
            ],
        ),
    ]
