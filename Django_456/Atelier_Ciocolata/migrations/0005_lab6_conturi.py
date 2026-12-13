# LAB 6: tabelele pentru datele suplimentare ale contului și profilul opțional.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("Atelier_Ciocolata", "0004_lab5"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DateUtilizator",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("telefon", models.CharField(max_length=20)),
                ("tara", models.CharField(max_length=50)),
                ("judet", models.CharField(max_length=50)),
                ("oras", models.CharField(max_length=50)),
                ("strada", models.CharField(blank=True, max_length=100)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="date_suplimentare", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="Profil",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("data_nasterii", models.DateField(blank=True, null=True)),
                ("descriere", models.TextField(blank=True)),
                ("fotografie", models.ImageField(blank=True, null=True, upload_to="profiluri/")),
                ("utilizator", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="profil", to="Atelier_Ciocolata.dateutilizator")),
            ],
        ),
    ]
