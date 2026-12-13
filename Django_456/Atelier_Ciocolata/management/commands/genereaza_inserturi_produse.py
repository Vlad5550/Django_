# LAB 4, TASK BONUS: genereaza comenzi SQL INSERT cu produse aleatoare,
# folosind ID-uri reale pentru categorie, brand si ambalaj si valori compatibile cu modelele.
import json
import random
import uuid
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils.text import slugify

from Atelier_Ciocolata.models import Ambalaj, Brand, Categorie, Produs


class Command(BaseCommand):
    help = "Generează comenzi SQL INSERT pentru 50 de produse (implicit)."

    def add_arguments(self, parser):
        parser.add_argument("--numar", type=int, default=50)
        parser.add_argument("--fisier", default="inserturi_produse.sql")

    def handle(self, *args, **optiuni):
        numar = optiuni["numar"]
        if numar < 1:
            raise CommandError("Numărul de produse trebuie să fie pozitiv.")

        categorii = list(Categorie.objects.values_list("pk", flat=True))
        branduri = list(Brand.objects.values_list("pk", flat=True))
        ambalaje = list(Ambalaj.objects.values_list("pk", flat=True))
        if not categorii or not branduri or not ambalaje:
            raise CommandError("Adaugă cel puțin o categorie, un brand și un ambalaj înainte.")

        tabel = connection.ops.quote_name(Produs._meta.db_table)
        campuri = [
            "nume", "slug", "descriere", "pret", "gramaj_g", "procent_cacao",
            "tip", "disponibil", "arome", "imagine", "stoc", "taguri",
            "data_adaugare", "categorie", "brand", "ambalaj",
        ]
        coloane = ", ".join(
            connection.ops.quote_name(Produs._meta.get_field(camp).column)
            for camp in campuri
        )

        def text_sql(valoare):
            return "'" + str(valoare).replace("'", "''") + "'"

        marker = uuid.uuid4().hex[:8]
        tipuri = [alegere[0] for alegere in Produs.Tip.choices]
        toate_tagurile = ["artizanal", "cadou", "lapte", "negru", "bio", "alune", "fructe", "caramel"]
        comenzi = ["-- Produse generate automat. Verifică ID-urile relațiilor înainte de rulare."]

        for i in range(1, numar + 1):
            nume = f"Ciocolată {marker} {i:03}"
            slug = slugify(nume)
            pret = f"{random.uniform(8, 120):.2f}"
            gramaj = random.choice([50, 75, 100, 150, 200, 250, 300])
            cacao = random.choice([30, 45, 50, 60, 70, 75, 85, 90])
            tip = random.choice(tipuri)
            arome = random.sample(["vanilie", "portocală", "cafea", "caramel", "alune"], 2)
            taguri = random.sample(toate_tagurile, 3)
            array_sql = "ARRAY[" + ", ".join(text_sql(tag) for tag in taguri) + "]::varchar(30)[]"
            json_sql = text_sql(json.dumps(arome, ensure_ascii=False)) + "::jsonb"
            valori = [
                text_sql(nume), text_sql(slug), text_sql("Produs artizanal generat pentru testarea magazinului."),
                pret, str(gramaj), str(cacao), text_sql(tip), "TRUE", json_sql, "NULL",
                str(random.randint(0, 30)), array_sql, "CURRENT_TIMESTAMP",
                str(random.choice(categorii)), str(random.choice(branduri)), str(random.choice(ambalaje)),
            ]
            comenzi.append(f"INSERT INTO {tabel} ({coloane}) VALUES ({', '.join(valori)});")

        fisier = Path(optiuni["fisier"])
        if not fisier.is_absolute():
            fisier = settings.BASE_DIR / fisier
        fisier.write_text("\n".join(comenzi) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Au fost generate {numar} comenzi în {fisier}"))
