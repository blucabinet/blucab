import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cabinet", "0002_cabinetshelf"),
        ("inventory", "0002_alter_inventorysession_default_cabinet"),
    ]

    operations = [
        migrations.AddField(
            model_name="inventorysession",
            name="default_shelf",
            field=models.ForeignKey(
                blank=True,
                default=None,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="inventory_sessions",
                to="cabinet.cabinetshelf",
                verbose_name="Default shelf",
            ),
        ),
    ]
