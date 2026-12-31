import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cabinet", "0002_cabinetshelf"),
        ("main", "0110_move_usercabinet_to_cabinet"),
    ]

    operations = [
        migrations.AddField(
            model_name="movieuserlist",
            name="shelf",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                to="cabinet.cabinetshelf",
                verbose_name="Shelf",
            ),
        ),
    ]
