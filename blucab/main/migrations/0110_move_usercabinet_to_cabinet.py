import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cabinet", "0001_initial"),
        ("inventory", "0002_alter_inventorysession_default_cabinet"),
        ("main", "0109_rename_usercabinet_table"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterField(
                    model_name="movieuserlist",
                    name="cabinet",
                    field=models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to="cabinet.usercabinet",
                        verbose_name="Cabinet",
                    ),
                ),
                migrations.DeleteModel(
                    name="UserCabinet",
                ),
            ],
        ),
    ]
