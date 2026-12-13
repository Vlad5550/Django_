from django.db import migrations, models


def converteste_tagurile_in_json(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(
            'ALTER TABLE "Atelier_Ciocolata_produs" '
            'ALTER COLUMN "taguri" TYPE jsonb USING to_jsonb("taguri")'
        )


class Migration(migrations.Migration):
    dependencies = [
        ("Atelier_Ciocolata", "0005_lab6_conturi"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(converteste_tagurile_in_json, migrations.RunPython.noop),
            ],
            state_operations=[
                migrations.AlterField(
                    model_name="produs",
                    name="taguri",
                    field=models.JSONField(blank=True, default=list),
                ),
            ],
        ),
    ]
