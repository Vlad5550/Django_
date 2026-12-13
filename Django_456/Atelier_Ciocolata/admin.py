import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils.html import format_html
from django.urls import reverse_lazy

from .models import (
    Categorie, Brand, Ambalaj, Ingredient, SediuCompanie,
    Produs, LotProductie, TipMesaj, Departament,
)


# LAB 4, TASK ADMIN, subpunctul 10: prima actiune custom exporta selectia in CSV.
@admin.action(description="Exportă produsele selectate în CSV")
def exporta_csv(modeladmin, request, queryset):
    raspuns = HttpResponse(content_type="text/csv; charset=utf-8")
    raspuns["Content-Disposition"] = 'attachment; filename="produse.csv"'
    scriitor = csv.writer(raspuns)
    scriitor.writerow(["Nume", "Categorie", "Brand", "Preț", "Stoc", "Disponibil"])

    for produs in queryset.select_related("categorie", "brand"):
        scriitor.writerow([
            produs.nume, produs.categorie.nume, produs.brand.nume,
            produs.pret, produs.stoc, produs.disponibil,
        ])

    return raspuns


# LAB 4, TASK ADMIN, subpunctul 10: a doua actiune actualizeaza disponibilitatea produselor selectate.
@admin.action(description="Marchează produsele selectate ca indisponibile")
def marcheaza_indisponibile(modeladmin, request, queryset):
    queryset.update(disponibil=False)


class LotInline(admin.TabularInline):
    model = LotProductie
    extra = 0


@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctul 3: cautare dupa doua campuri, cu text explicativ.
    list_display = ("nume", "slug", "culoare", "sigla", "ordine", "numar_produse")
    search_fields = ("nume", "descriere")
    search_help_text = "Caută după numele sau descrierea categoriei."
    # LAB 4, TASK ADMIN, subpunctul 5: filtru lateral pentru categorii.
    list_filter = ("ordine",)
    prepopulated_fields = {"slug": ("nume",)}

    @admin.display(description="Produse")
    def numar_produse(self, obj):
        return obj.produse.count()


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctul 3: campurile de cautare ale modelului Brand.
    list_display = ("nume", "tara_origine", "site_web")
    search_fields = ("nume", "tara_origine")
    search_help_text = "Caută după numele brandului sau țara de origine."


@admin.register(Ambalaj)
class AmbalajAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctele 3 si 5: cautare si filtre laterale.
    list_display = ("nume", "material", "capacitate_buc", "reciclabil")
    list_filter = ("material", "reciclabil")
    search_fields = ("nume", "material")
    search_help_text = "Caută după numele ambalajului sau material."


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctele 3 si 5: cautare si filtru lateral.
    list_display = ("nume", "origine", "certificat_bio")
    list_filter = ("certificat_bio",)
    search_fields = ("nume", "origine")
    search_help_text = "Caută după numele ingredientului sau origine."


@admin.register(SediuCompanie)
class SediuAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctul 3: cautare dupa nume si adresa.
    list_display = ("nume", "adresa", "telefon", "email", "sediu_principal")
    list_filter = ("sediu_principal",)
    search_fields = ("nume", "adresa")
    search_help_text = "Caută după numele sediului sau adresă."
    inlines = (LotInline,)


@admin.register(Produs)
class ProdusAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctul 1: ordinea coloanelor este personalizata;
    # tara_brand afiseaza un atribut al brandului legat prin ForeignKey (one-to-many).
    list_display = (
        "nume", "categorie", "brand", "tara_brand", "pret_formatat",
        "stoc", "tip", "disponibil",
    )
    list_filter = ("categorie", "brand", "tip", "disponibil")
    # LAB 4, TASK ADMIN, subpunctul 3: cautare dupa doua campuri + search_help_text.
    search_fields = ("nume", "descriere")
    search_help_text = "Caută după numele sau descrierea produsului."
    # LAB 4, TASK ADMIN, subpunctul 5: filtre laterale pentru produsele afisate.
    prepopulated_fields = {"slug": ("nume",)}
    filter_horizontal = ("ingrediente",)
    readonly_fields = ("data_adaugare",)
    list_select_related = ("categorie", "brand", "ambalaj")
    inlines = (LotInline,)
    # LAB 4, TASK ADMIN, subpunctul 4: produsele sunt ordonate descrescator dupa pret.
    ordering = ("-pret",)
    # LAB 4, TASK ADMIN, subpunctul 6: tabelul afiseaza cate 5 produse pe pagina.
    list_per_page = 5
    # LAB 4, TASK ADMIN, subpunctul 10: doua actiuni custom pentru inregistrarile selectate.
    actions = (exporta_csv, marcheaza_indisponibile)

    # LAB 4, TASK ADMIN, subpunctul 7: campurile sunt impartite in sectiuni,
    # iar sectiunea collapse contine campuri optionale.
    fieldsets = (
        ("Date produs", {
            "fields": (
                "nume", "slug", "categorie", "brand", "ambalaj",
                "pret", "gramaj_g", "tip", "stoc", "disponibil",
            )
        }),
        ("Detalii opționale", {
            "classes": ("collapse",),
            "fields": ("descriere", "procent_cacao", "arome", "imagine", "taguri", "ingrediente"),
        }),
        ("Date sistem", {"fields": ("data_adaugare",)}),
    )

    # LAB 4, TASK ADMIN, subpunctul 2: decoratorul admin.display personalizeaza antetul coloanei.
    @admin.display(description="Țara brandului")
    def tara_brand(self, obj):
        return obj.brand.tara_origine or "—"

    # LAB 4, TASK ADMIN, subpunctul 2: admin.display + format_html afiseaza pretul formatat.
    @admin.display(description="Preț")
    def pret_formatat(self, obj):
        return format_html('<strong style="color:#9b4b25">{} lei</strong>', obj.pret)


@admin.register(LotProductie)
class LotAdmin(admin.ModelAdmin):
    # LAB 4, TASK ADMIN, subpunctele 3 si 5: cautare in doua campuri relationale si filtre laterale.
    list_display = ("nr_lot", "produs", "sediu", "data_productie", "data_expirare", "cantitate")
    list_filter = ("data_productie", "sediu")
    search_fields = ("produs__nume", "sediu__nume")
    search_help_text = "Caută după numele produsului sau numele sediului."
    list_select_related = ("produs", "sediu")


# LAB 4, TASK ADMIN, subpunctul 8: personalizeaza titlul tabului, antetul,
# titlul paginii principale si linkul View site catre homepage-ul magazinului.
admin.site.site_header = "Atelierul de Ciocolată | Administrare"
admin.site.site_title = "Administrare Atelierul de Ciocolată"
admin.site.index_title = "Panou de administrare"
admin.site.site_url = reverse_lazy("index")


# LAB 5: configurarea tipurilor de mesaje și a departamentelor.
@admin.register(Departament)
class DepartamentAdmin(admin.ModelAdmin):
    list_display = ("nume", "slug")
    search_fields = ("nume", "slug")
    search_help_text = "Caută după numele sau slug-ul departamentului."


@admin.register(TipMesaj)
class TipMesajAdmin(admin.ModelAdmin):
    list_display = ("nume", "min_zile")
    list_filter = ("min_zile",)
    search_fields = ("nume", "slug")
    search_help_text = "Caută după numele sau slug-ul tipului de mesaj."
    filter_horizontal = ("departamente",)
