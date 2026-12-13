# formular de filtrare a produselor,  f  de contact și    f de adăugare a unui produs
import re
from datetime import date
from decimal import Decimal

from django import forms
from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Produs, Categorie, Brand, Ambalaj, Ingredient, TipMesaj, Departament


# LAB 5, t 3, s 2.6: validator pentru nume, prenume și subiect.
# LAB 5, t 4, s 7: funcția este folosită și în formularul ModelForm.
# LAB 5, t 3, s 2.7 (neimplementat): lipsește validatorul pentru majusculă după spațiu/cratimă.
def valideaza_text(v):
    if v and (not v[0].isupper() or not all(c.isalpha() or c in " -" for c in v)):
        raise ValidationError("Text invalid.")

# LAB 5, t 3, s 2.2: verifică prezența linkurilor în text.
# LAB 5, t 3, s 2.2 (parțial): nu verifică domeniile formate din mai multe cuvinte separate prin punct.
def are_link(v):
    return bool(re.search(r"https?://|www\.", v, re.I)) 
# LAB 5, t 3, s 2.1: verifică vârsta expeditorului.
# LAB 5, t 3, s 4.1 (parțial): există separat calculeaza_varsta; logica majoratului nu reutilizează acest helper.
def varsta(d):
    azi = timezone.localdate()
    return azi.year - d.year - ((azi.month, azi.day) < (d.month, d.day))

# LAB 5, t 3, s 4.1: calculează vârsta în ani și luni împlinite pentru fișierul JSON.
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


# LAB 5, t 2, s 1: formularul de filtrare extinde forms.Form.
# LAB 5, t 2, s 4: widgeturile sunt alese după tipul câmpului.
# LAB 5, t 2, s 6: filtrele categorie, brand, ambalaj și ingrediente sunt ForeignKey/ManyToMany.
# LAB 5, t 2, s 7-8: per_page și coloane controlează paginarea și gridul.
class FiltruProduseForm(forms.Form):
    # LAB 5, t 2, s 1: filtre pentru câmpurile numerice ID, preț, gramaj, cacao și stoc.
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
    # LAB 5, t 2, s 6: filtre pentru relațiile către celelalte modele.
    categorie = forms.ModelChoiceField(queryset=Categorie.objects.all(), required=False)
    brand = forms.ModelChoiceField(queryset=Brand.objects.all(), required=False)
    ambalaj = forms.ModelChoiceField(queryset=Ambalaj.objects.all(), required=False)
    ingrediente = forms.ModelMultipleChoiceField(queryset=Ingredient.objects.all(), required=False)
    # LAB 5, t 2, s 7: utilizatorul poate selecta câte produse apar pe pagină.
    per_page = forms.ChoiceField(choices=[(str(x), str(x)) for x in (6, 12, 18, 24, 30)], required=False, initial="6")
    # LAB 5, t 2, s 8: grid cu 1, 2 sau 3 coloane; valorile per_page sunt divizibile cu acestea.
    coloane = forms.ChoiceField(choices=[("1", "1"), ("2", "2"), ("3", "3")], required=False, initial="3")

    # LAB 5, t 2, s 9 : câmpul categorie este ascuns și primește categoria paginii.
    # ATENȚIE: datele trimise de client sunt suprascrise aici; modificarea manuală nu este raportată cu eroare.
    def __init__(self, *args, categorie_blocata=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.categorie_blocata = categorie_blocata

        # Completează automat opțiunile de afișare dacă formularul a fost trimis.
        if self.is_bound:
            self.data = self.data.copy()
            self.data.setdefault("per_page", str(settings.PROD_PER_PAG))
            self.data.setdefault("coloane", "3")

        # Împiedică schimbarea categoriei când pagina afișează o categorie fixă.
        if categorie_blocata:
            self.fields["categorie"].widget = forms.HiddenInput()
            self.fields["categorie"].initial = categorie_blocata.pk
            if self.is_bound:
                self.data = self.data.copy()
                self.data["categorie"] = str(categorie_blocata.pk)

    # LAB 5, t 2, s 5: validări între limitele minime și maxime ale filtrelor.
    def clean(self):
        d = super().clean()

        # Verifică dacă valorile minime nu sunt mai mari decât cele maxime.
        for a, b in [
            ("id_min", "id_max"), ("pret_min", "pret_max"),
            ("gramaj_min", "gramaj_max"), ("cacao_min", "cacao_max"),
            ("stoc_min", "stoc_max"), ("data_min", "data_max")
        ]:
            if d.get(a) is not None and d.get(b) is not None and d[a] > d[b]:
                self.add_error(b, "Valoare prea mică.")

        # Păstrează categoria impusă de pagina curentă.
        if self.categorie_blocata:
            d["categorie"] = self.categorie_blocata
        return d


# LAB 5, t 3, s 1: formularul de contact, cu câmpurile cerute.
# Unele detalii de prezentare sunt parțiale: lipsesc help_text-urile pentru prenume și telefon,
# eticheta explicativă pentru min_zile și eticheta mesajului care ar trebui să ceară explicit semnătura.
class ContactForm(forms.Form):
    # LAB 5, t 3, s 1.1-1.5: date de identificare și contact.
    nume = forms.CharField(max_length=10, validators=[valideaza_text])
    prenume = forms.CharField(required=False, max_length=30, validators=[valideaza_text])
    cnp = forms.CharField(required=False, min_length=13, max_length=13)
    data_nasterii = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    email = forms.EmailField()
    confirmare_email = forms.EmailField()
    telefon = forms.CharField(required=False, max_length=20)
    # LAB 5, t 3, s 1.6-1.7: tipul și departamentul sunt populate din baza de date.
    tip_mesaj = forms.ChoiceField(choices=[("", "Neselectat")])
    departament = forms.ChoiceField(choices=[("", "Neselectat")])
    # LAB 5, t 3, s 1.8-1.10: subiect, termen de așteptare și mesaj.
    subiect = forms.CharField(max_length=100, validators=[valideaza_text])
    min_zile = forms.IntegerField(min_value=1, max_value=30)
    mesaj = forms.CharField(widget=forms.Textarea(attrs={"rows": 6}))
    # LAB 5, t 3, s 1.11-1.13: maximum trei imagini, acord GDPR și cod ascuns semnat.
    imagine1 = forms.ImageField(required=False)
    imagine2 = forms.ImageField(required=False)
    imagine3 = forms.ImageField(required=False)
    gdpr = forms.BooleanField()
    cod_cerere = forms.CharField(widget=forms.HiddenInput(), max_length=200)

    # LAB 5, t 3, s 1.7: opțiunile de departament depind de tipul mesajului.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Încarcă tipurile de mesaje disponibile din baza de date.
        self.fields["tip_mesaj"].choices += [
            (t.slug, t.nume) for t in TipMesaj.objects.all()
        ]

        # Afișează numai departamentele asociate tipului de mesaj selectat.
        slug = self.data.get("tip_mesaj") if self.is_bound else self.initial.get("tip_mesaj")
        tip = TipMesaj.objects.filter(slug=slug).first() if slug else None
        if tip:
            self.fields["departament"].choices += [
                (str(d.pk), d.nume) for d in tip.departamente.all()
            ]

    # LAB 5, t 3, s 2 și 3: validările pe câmpuri și cele generale.
    #  cerința solicită metode clean_<nume_camp>; în această variantă validările sunt grupate în clean().
    def clean(self):
        d = super().clean()

        # LAB 5, t 3, s 3.1: e-mailul și confirmarea trebuie să coincidă.
        email = d.get("email", "").lower()
        confirmare = d.get("confirmare_email", "").lower()
        if email and email != confirmare:
            self.add_error("confirmare_email", "E-mailurile nu coincid.")

        # LAB 5, t 3, s 2.5: blochează adresele provenite de la servicii de e-mail temporar.
        if email.endswith(("@yopmail.com", "@guerillamail.com")):
            self.add_error("email", "E-mail temporar neacceptat.")

        # Acceptă doar numere de telefon mobil din România.
        telefon = d.get("telefon")
        if telefon and not re.fullmatch(r"(07\d{8}|\+407\d{8})", telefon):
            self.add_error("telefon", "Telefon invalid.")

        # Nu permite introducerea linkurilor în subiect.
        if d.get("subiect") and are_link(d["subiect"]):
            self.add_error("subiect", "Nu sunt permise linkuri.")

        # LAB 5, t 3, s 2.2: limitează mesajul la 5-100 cuvinte, maximum 15 caractere/cuvânt și fără linkuri.
        # LAB 5, t 3, s 2.2 (parțial): nu este verificată expresia de tip domeniu.cuvant.cuvant.
        mesaj = d.get("mesaj", "").strip()
        cuvinte = re.findall(r"[^\W_]+", mesaj)
        if not 5 <= len(cuvinte) <= 100 or any(len(c) > 15 for c in cuvinte) or are_link(mesaj):
            self.add_error("mesaj", "Mesaj invalid.")
        # LAB 5, t 3, s 3.2: verifică semnătura ca ultim cuvânt al mesajului.
        elif d.get("nume") and cuvinte[-1].lower() != d["nume"].lower():
            self.add_error("mesaj", "Semnați mesajul cu numele.")

        # LAB 5, t 3, s 2.4 și 3.4: verifică formatul CNP-ului și concordanța datei de naștere.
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

        # LAB 5, t 3, s 2.1: permite trimiterea formularului doar persoanelor majore.
        if d.get("data_nasterii") and varsta(d["data_nasterii"]) < 18:
            self.add_error("data_nasterii", "Trebuie să aveți 18 ani.")

        # LAB 5, t 3, s 2.3: nu acceptă valoarea „Neselectat” și verifică valorile din baza de date.
        tip = TipMesaj.objects.filter(slug=d.get("tip_mesaj")).first()
        dep = Departament.objects.filter(pk=d.get("departament")).first()
        if not tip:
            self.add_error("tip_mesaj", "Tip invalid.")
        if not dep:
            self.add_error("departament", "Departament invalid.")
        # LAB 5, t 3, s 3.5: verifică relația tip mesaj - departament pentru a detecta manipularea datelor.
        elif tip and not tip.departamente.filter(pk=dep.pk).exists():
            self.add_error("departament", "Departament incompatibil.")

        # LAB 5, t 3, s 3.3: verifică numărul minim de zile stabilit pentru tipul de mesaj.
        if tip and d.get("min_zile") is not None and d["min_zile"] < tip.min_zile:
            self.add_error("min_zile", f"Minim {tip.min_zile} zile.")

        # LAB 5, t 3, s 1.13 și 2.9: verifică semnătura codului și dacă acesta nu a expirat.
        try:
            cod = signing.loads(d.get("cod_cerere", ""), salt="atelier-contact", max_age=3600)
            if not isinstance(cod, dict) or "t" not in cod:
                self.add_error("cod_cerere", "Cod invalid.")
        except signing.BadSignature:
            self.add_error("cod_cerere", "Cod invalid sau expirat.")
        return d


# LAB 5, t 4, s 1-3: formular ModelForm cu câmpuri suplimentare pentru calculul prețului.
# doi validatori externi aplicați prin validators și help_text pentru cel puțin două câmpuri.
class ProdusCreateForm(forms.ModelForm):
    # LAB 5, t 4, s 3: inputuri suplimentare, care nu sunt coloane în tabelul Produs.
    cost_productie = forms.DecimalField(min_value=Decimal("0.01"), max_digits=8, decimal_places=2)
    adaos_procent = forms.DecimalField(min_value=0, max_value=300, max_digits=5, decimal_places=2)
    nume = forms.CharField(max_length=100, validators=[valideaza_text])
    gramaj_g = forms.IntegerField(min_value=20, max_value=2000)
    procent_cacao = forms.FloatField(required=False, min_value=0, max_value=100)
    stoc = forms.IntegerField(min_value=0, max_value=10000)
    taguri = forms.CharField(required=False)

    # LAB 5, t 4, s 1: Meta indică modelul Produs; fields exclude coloana pret calculată.
    class Meta:
        model = Produs
        # LAB 5, t 4, s 2: formularul afișează doar o parte dintre coloane; pret nu este inclus.
        fields = [
            "nume", "slug", "descriere", "categorie", "brand", "ambalaj",
            "gramaj_g", "procent_cacao", "tip", "stoc", "disponibil", "imagine", "taguri"
        ]
        widgets = {"descriere": forms.Textarea(attrs={"rows": 3})}

    # LAB 5, t 4, s 5 : există limite și validarea numelui, dar nu trei validatoare proprii separate.
    # LAB 5, t 4, s 6: clean() verifică relația dintre tip și procentul de cacao, respectiv cost și adaos.
    # LAB 5, t 4, s 8 : mesajele adăugate explicit sunt personalizate,
    # dar mesajele implicite ale validatorilor de câmp nu au fost suprascrise toate.
    def clean(self):
        d = super().clean()

        # LAB 5, t 4, s 5: verifică unicitatea numelui și slugului.
        for camp in ("nume", "slug"):
            valoare = d.get(camp)
            if valoare:
                cautare = {camp + "__iexact": valoare} if camp == "nume" else {camp: valoare}
                if Produs.objects.filter(**cautare).exclude(pk=self.instance.pk).exists():
                    self.add_error(camp, "Valoare deja folosită.")

        # Obligatoriu: produsele de tip tabletă trebuie să aibă procent de cacao.
        if d.get("tip") == Produs.Tip.TABLETA and d.get("procent_cacao") is None:
            self.add_error("procent_cacao", "Introduceți procentul de cacao.")

        # Calculează prețul de vânzare pe baza costului și a adaosului.
        cost, adaos = d.get("cost_productie"), d.get("adaos_procent")
        if cost is not None and adaos is not None:
            pret = cost * (1 + adaos / Decimal("100"))
            if pret > Decimal("999999.99"):
                self.add_error("adaos_procent", "Preț prea mare.")

        # Elimină tagurile duplicate și transformă-le în litere mici.
        taguri = list(dict.fromkeys(
            x.strip().lower() for x in d.get("taguri", "").split(",") if x.strip()
        ))
        d["taguri"] = taguri

        # Limitează lungimea fiecărui tag la maximum 30 de caractere.
        if any(len(x) > 30 for x in taguri):
            self.add_error("taguri", "Tag prea lung.")
        return d


# LAB 6: formularele de cont sunt forms.Form, pentru a putea combina
# câmpurile modelului User cu cele din DateUtilizator și Profil.
from django.contrib.auth.models import User
from .models import DateUtilizator, Profil


class InregistrareForm(forms.Form):
    # Câmpurile personale standard din User.
    username = forms.CharField(max_length=150, label="Nume utilizator")
    first_name = forms.CharField(max_length=150, label="Prenume")
    last_name = forms.CharField(max_length=150, label="Nume")
    email = forms.EmailField(label="Email")
    password1 = forms.CharField(widget=forms.PasswordInput, label="Parolă")
    password2 = forms.CharField(widget=forms.PasswordInput, label="Confirmă parola")

    # Cele cinci câmpuri suplimentare obligatorii.
    telefon = forms.CharField(max_length=20, label="Telefon")
    tara = forms.CharField(max_length=50, label="Țară")
    judet = forms.CharField(max_length=50, label="Județ")
    oras = forms.CharField(max_length=50, label="Oraș")
    strada = forms.CharField(max_length=100, required=False, label="Stradă")

    # Câmpurile profilului sunt opționale.
    data_nasterii = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}), label="Data nașterii")
    descriere = forms.CharField(required=False, widget=forms.Textarea, label="Descriere")
    fotografie = forms.ImageField(required=False, label="Fotografie")

    def clean_username(self):
        valoare = self.cleaned_data["username"]
        if User.objects.filter(username=valoare).exists():
            raise forms.ValidationError("Acest nume de utilizator există deja.")
        return valoare

    def clean_email(self):
        valoare = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=valoare).exists():
            raise forms.ValidationError("Acest email este deja folosit.")
        return valoare

    def clean_telefon(self):
        # Acceptă un număr românesc de forma 07xxxxxxxx sau +407xxxxxxxx.
        valoare = self.cleaned_data["telefon"]
        if not re.fullmatch(r"(?:07\d{8}|\+407\d{8})", valoare):
            raise forms.ValidationError("Introduceți un număr de telefon românesc valid.")
        return valoare

    def clean_first_name(self):
        valoare = self.cleaned_data["first_name"]
        if not valoare.replace(" ", "").isalpha():
            raise forms.ValidationError("Prenumele trebuie să conțină doar litere.")
        return valoare

    def clean_last_name(self):
        valoare = self.cleaned_data["last_name"]
        if not valoare.replace(" ", "").isalpha():
            raise forms.ValidationError("Numele trebuie să conțină doar litere.")
        return valoare

    def clean(self):
        date = super().clean()
        if date.get("password1") and date.get("password2") and date["password1"] != date["password2"]:
            self.add_error("password2", "Parolele nu coincid.")
        return date


class LoginForm(forms.Form):
    username = forms.CharField(label="Nume utilizator")
    password = forms.CharField(widget=forms.PasswordInput, label="Parolă")
    pastreaza_logat = forms.BooleanField(required=False, label="Păstrează-mă autentificat o zi")


class DateContForm(forms.Form):
    # Formularul de editare modifică atât User, cât și datele suplimentare.
    first_name = forms.CharField(max_length=150, label="Prenume")
    last_name = forms.CharField(max_length=150, label="Nume")
    email = forms.EmailField(label="Email")
    telefon = forms.CharField(max_length=20, label="Telefon")
    tara = forms.CharField(max_length=50, label="Țară")
    judet = forms.CharField(max_length=50, label="Județ")
    oras = forms.CharField(max_length=50, label="Oraș")
    strada = forms.CharField(max_length=100, required=False, label="Stradă")
    data_nasterii = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}), label="Data nașterii")
    descriere = forms.CharField(required=False, widget=forms.Textarea, label="Descriere")
    fotografie = forms.ImageField(required=False, label="Fotografie")

    def clean_telefon(self):
        valoare = self.cleaned_data["telefon"]
        if not re.fullmatch(r"(?:07\d{8}|\+407\d{8})", valoare):
            raise forms.ValidationError("Introduceți un număr de telefon românesc valid.")
        return valoare
