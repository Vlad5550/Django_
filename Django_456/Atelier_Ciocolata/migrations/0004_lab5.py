from django.db import migrations, models
import django.db.models.deletion


def adauga_date(apps, schema_editor):
    Departament = apps.get_model("Atelier_Ciocolata", "Departament")
    TipMesaj = apps.get_model("Atelier_Ciocolata", "TipMesaj")

    departamente = {}
    for nume, slug in [
        ("Administrație", "administratie"),
        ("QA", "qa"),
        ("Comenzi", "comenzi"),
        ("Angajări", "angajari"),
        ("Suport", "suport"),
    ]:
        departamente[slug], _ = Departament.objects.get_or_create(slug=slug, defaults={"nume": nume})

    tipuri = [
        ("Reclamație", "reclamatie", 2, ["administratie", "qa", "comenzi"]),
        ("Întrebare", "intrebare", 2, ["suport", "qa"]),
        ("Review", "review", 4, ["qa", "administratie"]),
        ("Cerere", "cerere", 4, ["angajari", "administratie", "comenzi"]),
        ("Programare", "programare", 2, ["comenzi", "suport"]),
    ]
    for nume, slug, min_zile, lista in tipuri:
        tip, _ = TipMesaj.objects.get_or_create(
            slug=slug, defaults={"nume": nume, "min_zile": min_zile}
        )
        tip.departamente.set([departamente[s] for s in lista])


def sterge_date(apps, schema_editor):
    TipMesaj = apps.get_model("Atelier_Ciocolata", "TipMesaj")
    Departament = apps.get_model("Atelier_Ciocolata", "Departament")
    TipMesaj.objects.all().delete()
    Departament.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("Atelier_Ciocolata", "0003_produs_stoc_taguri")]

    operations = [
        migrations.CreateModel(
            name="Departament",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nume", models.CharField(max_length=60, unique=True)),
                ("slug", models.SlugField(max_length=70, unique=True)),
            ],
            options={"ordering": ["nume"]},
        ),
        migrations.CreateModel(
            name="TipMesaj",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nume", models.CharField(max_length=60, unique=True)),
                ("slug", models.SlugField(max_length=70, unique=True)),
                ("min_zile", models.PositiveSmallIntegerField(default=2)),
            ],
            options={"ordering": ["nume"]},
        ),
        migrations.AddField(
            model_name="tipmesaj",
            name="departamente",
            field=models.ManyToManyField(related_name="tipuri_mesaj", to="Atelier_Ciocolata.departament"),
        ),
        migrations.RunPython(adauga_date, sterge_date),
    ]
