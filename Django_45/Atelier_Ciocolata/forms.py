
import re
from datetime import date
from decimal import Decimal

from django import forms
from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Produs, Categorie, Brand, Ambalaj, Ingredient, TipMesaj, Departament


# VALIDATORI
def valideaza_text(v):
    if v and (not v[0].isupper() or not all(c.isalpha() or c in " -" for c in v)):
        raise ValidationError("Text invalid.")

def are_link(v):
    return bool(re.search(r"https?://|\b[\w-]+(?:\.[\w-]+){2,}\b", v, re.I))

def varsta(d):
    azi = timezone.localdate()
    return azi.year - d.year - ((azi.month, azi.day) < (d.month, d.day))


def calculeaza_varsta(data_nasterii, azi=None):
    azi = azi or timezone.localdate()
    ani = azi.year - data_nasterii.year
    luni = azi.month - data_nasterii.month

    if azi.day < data_nasterii.day:
        luni -= 1
    if luni < 0:
        ani -= 1
        luni += 12

    return ani, luni


# 1. FILTRARE PRODUSE
class FiltruProduseForm(forms.Form):
    id_min = forms.IntegerField(required=False, min_value=1)
    id_max = forms.IntegerField(required=False, min_value=1)
    nume = forms.CharField(required=False, max_length=100)
    slug = forms.CharField(required=False)
    descriere = forms.CharField(required=False)
    pret_min = forms.DecimalField(required=False, min_value=0)
    pret_max = forms.DecimalField(required=False, min_value=0)
    gramaj_min = forms.IntegerField(required=False, min_value=1)
    gramaj_max = forms.IntegerField(required=False, min_value=1)
    cacao_min = forms.DecimalField(required=False, min_value=0, max_value=100)
    cacao_max = forms.DecimalField(required=False, min_value=0, max_value=100)
    tip = forms.ChoiceField(required=False, choices=[("", "Toate")] + list(Produs.Tip.choices))
    disponibil = forms.ChoiceField(required=False, choices=[("", "Oricare"), ("1", "Da"), ("0", "Nu")])
    arome = forms.CharField(required=False)
    imagine = forms.ChoiceField(required=False, choices=[("", "Oricare"), ("1", "Da"), ("0", "Nu")])
    stoc_min = forms.IntegerField(required=False, min_value=0)
    stoc_max = forms.IntegerField(required=False, min_value=0)
    taguri = forms.CharField(required=False)
    data_min = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    data_max = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    categorie = forms.ModelChoiceField(queryset=Categorie.objects.all(), required=False)
    brand = forms.ModelChoiceField(queryset=Brand.objects.all(), required=False)
    ambalaj = forms.ModelChoiceField(queryset=Ambalaj.objects.all(), required=False)
    ingrediente = forms.ModelMultipleChoiceField(queryset=Ingredient.objects.all(), required=False)
    per_page = forms.ChoiceField(choices=[(str(x), str(x)) for x in (6, 12, 18, 24, 30)], required=False, initial="6")
    coloane = forms.ChoiceField(choices=[("1", "1"), ("2", "2"), ("3", "3")], required=False, initial="3")

    def __init__(self, *args, categorie_blocata=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.categorie_blocata = categorie_blocata

        # Valori implicite pentru formularul de filtrare.
        if self.is_bound:
            self.data = self.data.copy()
            self.data.setdefault("per_page", str(settings.PROD_PER_PAG))
            self.data.setdefault("coloane", "3")

        if categorie_blocata:
            self.fields["categorie"].widget = forms.HiddenInput()
            self.fields["categorie"].initial = categorie_blocata.pk
            if self.is_bound:
                self.data = self.data.copy()
                self.data["categorie"] = str(categorie_blocata.pk)

    def clean(self):
        d = super().clean()

        # Verifică dacă minimul nu depășește maximul.
        for a, b in [
            ("id_min", "id_max"), ("pret_min", "pret_max"),
            ("gramaj_min", "gramaj_max"), ("cacao_min", "cacao_max"),
            ("stoc_min", "stoc_max"), ("data_min", "data_max")
        ]:
            if d.get(a) is not None and d.get(b) is not None and d[a] > d[b]:
                self.add_error(b, "Valoare prea mică.")

        # Categoria paginii rămâne fixă.
        if self.categorie_blocata:
            d["categorie"] = self.categorie_blocata

        return d


# 2. FORMULAR CONTACT
class ContactForm(forms.Form):
    nume = forms.CharField(max_length=10, validators=[valideaza_text])
    prenume = forms.CharField(required=False, max_length=30, validators=[valideaza_text])
    cnp = forms.CharField(required=False, min_length=13, max_length=13)
    data_nasterii = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    email = forms.EmailField()
    confirmare_email = forms.EmailField()
    telefon = forms.CharField(required=False, max_length=20)
    tip_mesaj = forms.ChoiceField(choices=[("", "Neselectat")])
    departament = forms.ChoiceField(choices=[("", "Neselectat")])
    subiect = forms.CharField(max_length=100, validators=[valideaza_text])
    min_zile = forms.IntegerField(min_value=1, max_value=30)
    mesaj = forms.CharField(widget=forms.Textarea(attrs={"rows": 6}))
    imagine1 = forms.ImageField(required=False)
    imagine2 = forms.ImageField(required=False)
    imagine3 = forms.ImageField(required=False)
    gdpr = forms.BooleanField()
    cod_cerere = forms.CharField(widget=forms.HiddenInput(), max_length=200)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Departamentele depind de tipul mesajului.
        self.fields["tip_mesaj"].choices += [
            (t.slug, t.nume) for t in TipMesaj.objects.all()
        ]

        slug = self.data.get("tip_mesaj") if self.is_bound else self.initial.get("tip_mesaj")
        tip = TipMesaj.objects.filter(slug=slug).first() if slug else None

        if tip:
            self.fields["departament"].choices += [
                (str(d.pk), d.nume) for d in tip.departamente.all()
            ]

    def clean(self):
        d = super().clean()

        # E-mailurile trebuie să coincidă.
        email = d.get("email", "").lower()
        confirmare = d.get("confirmare_email", "").lower()

        if email and email != confirmare:
            self.add_error("confirmare_email", "E-mailurile nu coincid.")

        if email.endswith(("@yopmail.com", "@guerillamail.com")):
            self.add_error("email", "E-mail temporar neacceptat.")

        # Verificare telefon și linkuri.
        telefon = d.get("telefon")
        if telefon and not re.fullmatch(r"(07\d{8}|\+407\d{8})", telefon):
            self.add_error("telefon", "Telefon invalid.")

        if d.get("subiect") and are_link(d["subiect"]):
            self.add_error("subiect", "Nu sunt permise linkuri.")

        # Mesaj: 5-100 cuvinte, maximum 15 caractere/cuvânt.
        mesaj = d.get("mesaj", "").strip()
        cuvinte = re.findall(r"[^\W_]+", mesaj)

        if not 5 <= len(cuvinte) <= 100 or any(len(c) > 15 for c in cuvinte) or are_link(mesaj):
            self.add_error("mesaj", "Mesaj invalid.")
        elif d.get("nume") and cuvinte[-1].lower() != d["nume"].lower():
            self.add_error("mesaj", "Semnați mesajul cu numele.")

        # Verificare CNP și data nașterii.
        cnp = d.get("cnp")
        if cnp:
            if not cnp.isdigit() or cnp[0] not in "1256":
                self.add_error("cnp", "CNP invalid.")
            else:
                an = int(cnp[1:3]) + (1900 if cnp[0] in "12" else 2000)
                try:
                    if date(an, int(cnp[3:5]), int(cnp[5:7])) != d.get("data_nasterii"):
                        self.add_error("cnp", "Data din CNP nu corespunde.")
                except ValueError:
                    self.add_error("cnp", "Data din CNP invalidă.")

        if d.get("data_nasterii") and varsta(d["data_nasterii"]) < 18:
            self.add_error("data_nasterii", "Trebuie să aveți 18 ani.")

        # Verifică tipul și departamentul din baza de date.
        tip = TipMesaj.objects.filter(slug=d.get("tip_mesaj")).first()
        dep = Departament.objects.filter(pk=d.get("departament")).first()

        if not tip:
            self.add_error("tip_mesaj", "Tip invalid.")

        if not dep:
            self.add_error("departament", "Departament invalid.")
        elif tip and not tip.departamente.filter(pk=dep.pk).exists():
            self.add_error("departament", "Departament incompatibil.")

        if tip and d.get("min_zile") is not None and d["min_zile"] < tip.min_zile:
            self.add_error("min_zile", f"Minim {tip.min_zile} zile.")

        # Verifică semnătura și expirarea codului.
        try:
            cod = signing.loads(d.get("cod_cerere", ""), salt="atelier-contact", max_age=3600)
            if not isinstance(cod, dict) or "t" not in cod:
                self.add_error("cod_cerere", "Cod invalid.")
        except signing.BadSignature:
            self.add_error("cod_cerere", "Cod invalid sau expirat.")

        return d


# 3. ADAUGARE PRODUS
class ProdusCreateForm(forms.ModelForm):
    cost_productie = forms.DecimalField(min_value=Decimal("0.01"), max_digits=8, decimal_places=2)
    adaos_procent = forms.DecimalField(min_value=0, max_value=300, max_digits=5, decimal_places=2)
    nume = forms.CharField(max_length=100, validators=[valideaza_text])
    gramaj_g = forms.IntegerField(min_value=20, max_value=2000)
    procent_cacao = forms.FloatField(required=False, min_value=0, max_value=100)
    stoc = forms.IntegerField(min_value=0, max_value=10000)
    taguri = forms.CharField(required=False)

    class Meta:
        model = Produs
        fields = [
            "nume", "slug", "descriere", "categorie", "brand", "ambalaj",
            "gramaj_g", "procent_cacao", "tip", "stoc", "disponibil", "imagine", "taguri"
        ]
        widgets = {"descriere": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        d = super().clean()

        # Numele și slug-ul trebuie să fie unice.
        for camp in ("nume", "slug"):
            valoare = d.get(camp)
            if valoare:
                cautare = {camp + "__iexact": valoare} if camp == "nume" else {camp: valoare}
                if Produs.objects.filter(**cautare).exclude(pk=self.instance.pk).exists():
                    self.add_error(camp, "Valoare deja folosită.")

        # Tabletele trebuie să aibă procent de cacao.
        if d.get("tip") == Produs.Tip.TABLETA and d.get("procent_cacao") is None:
            self.add_error("procent_cacao", "Introduceți procentul de cacao.")

        # Calculează prețul final.
        cost, adaos = d.get("cost_productie"), d.get("adaos_procent")
        if cost is not None and adaos is not None:
            pret = cost * (1 + adaos / Decimal("100"))
            if pret > Decimal("999999.99"):
                self.add_error("adaos_procent", "Preț prea mare.")

        # Elimină tagurile duplicate și verifică lungimea.
        taguri = list(dict.fromkeys(
            x.strip().lower() for x in d.get("taguri", "").split(",") if x.strip()
        ))
        d["taguri"] = taguri

        if any(len(x) > 30 for x in taguri):
            self.add_error("taguri", "Tag prea lung.")

        return d
