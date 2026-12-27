from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0001_initial"),
        ("main", "0108_remove_inventoryscan_unique_inventory_session_ean_and_more"),
    ]

    operations = [
        migrations.AlterModelTable(
            name="usercabinet",
            table="cabinet_usercabinet",
        ),
    ]
