from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Atelier_Ciocolata", "0002_"),
    ]

    operations = [
        migrations.AddField(
            model_name="produs",
            name="stoc",
            field=models.PositiveIntegerField(default=10),
        ),
        migrations.AddField(
            model_name="produs",
            name="taguri",
            field=ArrayField(base_field=models.CharField(max_length=30), blank=True, default=list, size=None),
        ),
    ]
