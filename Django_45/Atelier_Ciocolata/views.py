import html
import json
import os
import re
import time
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from itertools import count
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import get_valid_filename

from .forms import ContactForm, FiltruProduseForm, ProdusCreateForm, calculeaza_varsta
from .models import Categorie, Departament, Produs, TipMesaj


# LAB 2,   1:
# Lista globală păstrează accesările în memoria serverului.
# Se golește la repornirea serverului.
ACCESARI = []


class Accesare:

    # LAB 1,  4:
    # Contor comun pentru ID-uri autoincrementate.
    _contor = count(1)

    # LAB 1,   3 și 7:
    # Numele zilelor și lunilor în limba română.
    ZILE = ["Luni", "Marți", "Miercuri", "Joi", "Vineri", "Sâmbătă", "Duminică"]
    LUNI = ["Ianuarie", "Februarie", "Martie", "Aprilie", "Mai", "Iunie",
            "Iulie", "August", "Septembrie", "Octombrie", "Noiembrie", "Decembrie"]

    # LAB 1,  4:
    # Constructorul inițializează obiectul și atributele sale.
    def __init__(self, ip_client, url, parametri=None):
        self.id = next(self._contor)
        self.ip_client = ip_client
        self.url = url
        self.parametri = parametri if parametri is not None else {}
        self.data = timezone.localtime(timezone.now())

    # LAB 1,  5:
    # Returnează parametrii ca listă de tupluri (nume, valoare).
    # QueryDict și getlist() permit păstrarea valorilor parametrilor repetați.
    def lista_parametri(self):
        rezultat = []

        for nume in self.parametri:
            if isinstance(self.parametri, QueryDict):
                valori = self.parametri.getlist(nume)
                valoare = valori[0] if len(valori) == 1 else valori
            else:
                valoare = self.parametri.get(nume)

            rezultat.append((nume, valoare))

        return rezultat

    # LAB 1,  6:
    # Returnează URL-ul complet 
    def string_url(self):
        return self.url
    # calea paginii
    def pagina(self):
        return urlsplit(self.url).path

    # LAB 1,  3 și 7:
    # Formatează data folosind numele românești ale zilelor și lunilor.
    def data_text(self, format="%A, %d %B %Y"):
        data = self.data

        inlocuiri = {
            "%A": self.ZILE[data.weekday()],
            "%B": self.LUNI[data.month - 1],
            "%d": f"{data.day:02d}",
            "%Y": str(data.year),
            "%H": f"{data.hour:02d}",
            "%M": f"{data.minute:02d}",
            "%S": f"{data.second:02d}",
        }

        rezultat = format
        for directiva, valoare in inlocuiri.items():
            rezultat = rezultat.replace(directiva, valoare)

        return rezultat

    # LAB 1,  10:
    # Parametrul data decide dacă se afișează data, ora sau ambele.
    def calculeaza_data(self, format="%A, %d %B %Y", data=""):
        titlu = "Data și ora"

        if data == "zi":
            titlu = "Data"
            format = "%d %B %Y"
        elif data == "timp":
            titlu = "Ora"
            format = "%H:%M:%S"

        text = self.data_text(format)
        return f'<section class="panel"><h2>{titlu}</h2><p>{text}</p></section>'

    # LAB 1,  9:
    # __str__ definește reprezentarea textuală a obiectului.
    def __str__(self):
        return (
            f"id: {self.id}\n"
            f"ip_client: {self.ip_client}\n"
            f"string_url: {self.string_url()}\n"
            f"pagina: {self.pagina()}\n"
            f"calculeaza_data: {self.calculeaza_data()}\n"
            f"lista_parametri: {self.lista_parametri()}"
        )



# LAB 1 și LAB 2,   2:
# FUNCȚII VIEW PENTRU PAGINI
def index(request):
    return render(request, "Atelier_Ciocolata/index.html")


# LAB 1,  2, 3, 7 și 10:
# Folosește obiectul creat de middleware și parametrul GET "data".
def info(request):
    return render(request, "Atelier_Ciocolata/info.html", {
        "data_html": request.accesare.calculeaza_data(
            data=request.GET.get("data", "")
        )
    })


# LAB 2, 1,5;    2,7.
def despre(request):
    return render(request, "Atelier_Ciocolata/despre.html")


def istoric(request):
    return render(request, "Atelier_Ciocolata/istoric.html")


# LAB 2, 2, 10:
# Pagină generică pentru funcționalitățile neimplementate.
def in_lucru(request, titlu="Pagină"):
    return render(request, "Atelier_Ciocolata/in_lucru.html", {"titlu": titlu})


# LAB 2, 1,4:
# SELECTAREA VALORII UNUI CÂMP PENTRU TABEL

# Dicționarul permite asocierea numelui unui câmp cu valoarea sa.
def valoare_camp(accesare, camp):
    campuri = {
        "id": accesare.id,
        "ip_client": accesare.ip_client,
        "url": accesare.string_url(),
        "string_url": accesare.string_url(),
        "pagina": accesare.pagina(),
        "parametri": accesare.lista_parametri(),
        "data": accesare.data_text("%d %B %Y, %H:%M:%S"),
        "calculeaza_data": accesare.data_text("%d %B %Y, %H:%M:%S"),
        "lista_parametri": accesare.lista_parametri(),
    }

    return campuri[camp]


# LAB 2, 1,   1-5:
# functia principala a jurnalului
def log(request):

    #  1: implicit, sunt selectate toate accesările.
    toate = list(ACCESARI)
    selectate = toate
    mesaje = []

    #  2: selectarea după ID-uri primite prin URL.
    # getlist() acceptă parametri repetați, iar split() separă ID-urile prin virgulă.
    if "iduri" in request.GET:

        iduri = []

        for valoare in request.GET.getlist("iduri"):
            for id in valoare.split(","):
                try:
                    iduri.append(int(id.strip()))
                except ValueError:
                    mesaje.append(f"ID invalid: {id}")

        # dict.fromkeys() elimină duplicatele și păstrează ordinea,
        # exceptând situația în care dubluri=true.
        if request.GET.get("dubluri", "false") != "true":
            iduri = list(dict.fromkeys(iduri))

        selectate = []
        # Caută fiecare ID în lista accesărilor.
        # for-else execută else dacă nu s-a întâlnit break.
        for id in iduri:
            for a in toate:
                if a.id == id:
                    selectate.append(a)
                    break
            else:
                mesaje.append(f"Nu exista accesarea cu id-ul {id}")

    #  3: selectarea ultimelor N accesări.
    elif "ultimele" in request.GET:
        try:
            n = int(request.GET["ultimele"])

            if n < 0:
                raise ValueError

            if n > len(toate):
                mesaje.append(
                    f"Exista doar {len(toate)} accesari fata de {n} accesari cerute"
                )
                selectate = toate
            else:
                # Slicing-ul [-n:] selectează ultimele N elemente.
                # Pentru n=0 folosim [] deoarece [-0:] ar returna toată lista.
                selectate = toate[-n:] if n > 0 else []

        except ValueError:
            mesaje.append(
                "Parametrul ultimele trebuie sa fie un numar intreg nenegativ."
            )
            selectate = []

    #  4: câmpurile permise pentru afișarea în tabel.
    campuri = [
        "id", "ip_client", "url", "string_url", "pagina",
        "parametri", "data", "calculeaza_data", "lista_parametri"
    ]

    # Dicționar pentru transformarea numelor tehnice în etichete lizibile.
    etichete = {
        "id": "ID",
        "ip_client": "IP client",
        "url": "URL",
        "string_url": "String URL",
        "pagina": "Pagina",
        "parametri": "Parametri",
        "data": "Data",
        "calculeaza_data": "Calculeaza data",
        "lista_parametri": "Lista parametri"
    }

    # Citește coloanele solicitate prin parametrul GET "tabel".
    tabel = request.GET.get("tabel", "")
    coloane = []

    if tabel == "tot":
        coloane = campuri

    elif tabel:
        coloane = tabel.split(",")

        # any() verifică dacă există cel puțin un câmp invalid.
        if any(c not in campuri for c in coloane):
            mesaje.append("Campuri invalide pentru tabel")
            coloane = []

    # Construiește rândurile tabelului folosind valorile câmpurilor selectate.
    randuri = []

    for a in selectate:
        rand = []
        for c in coloane:
            rand.append(valoare_camp(a, c))
        randuri.append(rand)

    #  5: statistici privind paginile accesate.        Dicționarul numarari memorează pagina și numărul ei de accesări.
    numarari = {}

    for a in toate:
        pagina = a.pagina()
        numarari[pagina] = numarari.get(pagina, 0) + 1

    # min() și max() identifică paginile   cu cele mai puține,  respectiv cele mai multe accesări.
    pagina_minima = min(numarari, key=numarari.get) if numarari else "-"
    pagina_maxima = max(numarari, key=numarari.get) if numarari else "-"

    # Numără valorile parametrilor GET și reține numele acestora.
    nume_parametri = list(request.GET.keys())
    nr_parametri = sum(len(request.GET.getlist(p)) for p in nume_parametri)

    # Modurile de afișare: "nr" sau "detalii".
    accesari = request.GET.get("accesari", "")
    detalii = []

    for a in toate:
        detalii.append((a.id, a.data_text("%d %B %Y, %H:%M:%S")))

    # Transmite datele calculate către template-ul log.html.
    return render(request, "Atelier_Ciocolata/log.html", {
        "accesari": selectate,
        "total": len(toate),
        "mesaje": mesaje,

        "mod_nr": accesari == "nr",
        "mod_detalii": accesari == "detalii",
        "detalii": detalii,

        "nume_parametri": nume_parametri,
        "nr_parametri": nr_parametri,

        "coloane": [etichete[c] for c in coloane],
        "randuri_tabel": randuri,
        "afiseaza_tabel": bool(tabel and coloane),

        "pagina_minima": pagina_minima,
        "pagina_maxima": pagina_maxima,
    })

# LAB 2,   1,  5:
# re_path transmite ID-ul capturat ca string.
# Căutăm accesarea și afișăm pagina individuală.
def accesare_id(request, id):
    id = int(id)

    for accesare in ACCESARI:
        if accesare.id == id:
            return render(
                request,
                "Atelier_Ciocolata/accesare.html",
                {"accesare": accesare}
            )

    # Dacă ID-ul nu există, returnează eroarea HTTP 404.
    raise Http404("Accesarea nu exista")

# LAB 5 - TASK 2.1, 2.4, 2.6: Filtrează câmpurile produselor.
def _aplica_filtre(qs, d):
    if d.get("id_min") is not None:
        qs = qs.filter(pk__gte=d["id_min"])
    if d.get("id_max") is not None:
        qs = qs.filter(pk__lte=d["id_max"])

    # Filtre text.
    for camp in ("nume", "slug", "descriere"):
        if d.get(camp):
            qs = qs.filter(**{camp + "__icontains": d[camp]})

    # Filtre numerice, cu minim și maxim.
    for camp in ("pret", "gramaj_g", "procent_cacao", "stoc"):
        nume = {"gramaj_g": "gramaj", "procent_cacao": "cacao"}.get(camp, camp)
        for limita, operator in (("min", "gte"), ("max", "lte")):
            if d.get(nume + "_" + limita) is not None:
                qs = qs.filter(**{camp + "__" + operator: d[nume + "_" + limita]})

    # Filtre ChoiceField și BooleanField.
    if d.get("tip"):
        qs = qs.filter(tip=d["tip"])
    if d.get("disponibil") in ("0", "1"):
        qs = qs.filter(disponibil=d["disponibil"] == "1")

    # Filtre pentru arome, imagini și taguri.
    if d.get("arome"):
        qs = qs.filter(arome__contains=[d["arome"]])
    if d.get("imagine") == "1":
        qs = qs.exclude(imagine="").exclude(imagine__isnull=True)
    elif d.get("imagine") == "0":
        from django.db.models import Q
        qs = qs.filter(Q(imagine="") | Q(imagine__isnull=True))
    if d.get("taguri"):
        qs = qs.filter(taguri__contains=[d["taguri"].strip().lower()])

    # Filtre pentru dată și ForeignKey.
    if d.get("data_min"):
        qs = qs.filter(data_adaugare__date__gte=d["data_min"])
    if d.get("data_max"):
        qs = qs.filter(data_adaugare__date__lte=d["data_max"])
    for camp in ("categorie", "brand", "ambalaj"):
        if d.get(camp):
            qs = qs.filter(**{camp: d[camp]})
    if d.get("ingrediente"):
        qs = qs.filter(ingrediente__in=d["ingrediente"]).distinct()

    return qs

# LAB 5 - TASK 2.3: Păstrează parametrii URL la paginare.
def _url_pagina(request, numar, categorie=None):
    params = request.GET.copy()
    params["page"] = numar
    if categorie:
        params["categorie"] = categorie.pk
    return "?" + params.urlencode()


# LAB 4: Adaugă sau elimină taguri din URL.
def _url_tag(request, tag, elimina=False, categorie=None):
    params = request.GET.copy()
    params.pop("page", None)
    if categorie:
        params["categorie"] = categorie.pk
    tags = params.getlist("tag")
    if elimina:
        tags = [t for t in tags if t != tag]
    elif tag not in tags:
        tags.append(tag)
    params.setlist("tag", tags) if tags else params.pop("tag", None)
    return request.path + ("?" + params.urlencode() if params else "")

# LAB 5 - TASK 2.1-2.10: Filtrează, sortează și paginează produsele.
def _lista_produse(request, qs, categorie=None):
    # TASK 2.10: Resetează filtrele după confirmarea din template.
    reset = request.GET.get("reset") == "1"
    if reset:
        messages.warning(request, "Filtrele au fost resetate. Produsele se afișează din nou fără filtre.")

    # TASK 2.9: Blochează categoria curentă; verificarea serverului este în formular.
    form = FiltruProduseForm(
        request.GET if request.GET and not reset else None,
        categorie_blocata=categorie
    )
    filtre_complete = False

    # TASK 2.5: Validările personalizate sunt definite în FiltruProduseForm.
    if form.is_bound:
        if form.is_valid():
            qs = _aplica_filtre(qs, form.cleaned_data)
            filtre_complete = True
            if any(request.GET.get(k) for k in (
                "id_min", "id_max", "nume", "slug", "descriere", "pret_min", "pret_max",
                "gramaj_min", "gramaj_max", "cacao_min", "cacao_max", "tip", "disponibil",
                "arome", "imagine", "stoc_min", "stoc_max", "taguri", "data_min", "data_max",
                "categorie", "brand", "ambalaj", "ingrediente",
            )):
                # TASK 1: Info și debug pentru aplicarea filtrelor.
                messages.info(request, "Filtrele au fost aplicate produselor afișate.")
                messages.debug(request, "Filtrarea a fost procesată de FiltruProduseForm.")
        else:
            messages.error(request, "Unele filtre nu sunt valide. Corectați câmpurile marcate.")

    # LAB 4: Aplică toate tagurile selectate.
    tags = list(dict.fromkeys(request.GET.getlist("tag")))
    for tag in tags:
        qs = qs.filter(taguri__contains=[tag])

    # TASK 2.3: Păstrează sortarea produselor.
    coloane_sort = {"nume": "nume", "pret": "pret", "gramaj": "gramaj_g", "stoc": "stoc"}
    col = request.GET.get("col", "nume")
    sort = request.GET.get("sort", "a")
    col = col if col in coloane_sort else "nume"
    sort = sort if sort in ("a", "d") else "a"
    qs = qs.order_by(("-" if sort == "d" else "") + coloane_sort[col], "id")

    # TASK 2.7-2.8: Paginare și coloane fără rânduri incomplete.
    valori = {"6", "12", "18", "24", "30"}
    per_page = request.GET.get("per_page", str(settings.PROD_PER_PAG))
    per_page = per_page if per_page in valori else str(settings.PROD_PER_PAG)
    coloane = request.GET.get("coloane", "3")
    coloane = coloane if coloane in ("1", "2", "3") else "3"

    # TASK 2.7: Avertizează când se schimbă numărul de produse pe pagină.
    anterior = request.session.get("lab5_per_page")
    if anterior and anterior != per_page:
        messages.warning(request, "Ați schimbat numărul de produse pe pagină. După repaginare puteți sări peste produse sau să le revedeți.")
    request.session["lab5_per_page"] = per_page

    # TASK 2.2: Afișează produsele filtrate sau mesajul de listă goală.
    paginator = Paginator(qs, int(per_page))
    pagina = paginator.get_page(request.GET.get("page"))
    if form.is_bound and form.is_valid() and paginator.count == 0:
        messages.info(request, "Nu există produse care să corespundă filtrelor.")

    items = [{
        "produs": p,
        "taguri_link": [{"nume": t, "url": _url_tag(request, t, categorie=categorie)} for t in p.taguri],
        "stoc_limitat": p.stoc < settings.STOC_MIN,
    } for p in pagina]

    return render(request, "Atelier_Ciocolata/produse.html", {
        "produse_afisate": items, "categorie_curenta": categorie,
        "taguri_active": [{"nume": t, "url": _url_tag(request, t, True, categorie)} for t in tags],
        "page_obj": pagina,
        "pagini": [{"numar": n, "url": _url_pagina(request, n, categorie)} for n in paginator.page_range],
        "total_produse": paginator.count,
        "inceput": pagina.start_index() if paginator.count else 0,
        "sfarsit": pagina.end_index() if paginator.count else 0,
        "url_anterioara": _url_pagina(request, pagina.previous_page_number(), categorie) if pagina.has_previous() else None,
        "url_urmatoare": _url_pagina(request, pagina.next_page_number(), categorie) if pagina.has_next() else None,
        "coloana": col, "sortare": sort, "nr_coloane": coloane, "per_page": per_page,
        "filtru_form": form, "stoc_min": settings.STOC_MIN, "filtre_complete": filtre_complete,
    })

# TASK 2.1: Afișează toate produsele cu formular de filtrare.
def produse(request):
    qs = Produs.objects.select_related("categorie", "brand", "ambalaj").prefetch_related("ingrediente")
    return _lista_produse(request, qs)

# TASK 2.9: Afișează produsele categoriei selectate.
def categorie_produse(request, slug):
    categorie = get_object_or_404(Categorie, slug=slug)
    qs = Produs.objects.filter(categorie=categorie).select_related("categorie", "brand", "ambalaj")
    return _lista_produse(request, qs, categorie)

# LAB 4: Construiește linkul pentru produsele cu același tag.
def _url_tag_toate_produsele(request, tag):
    params = request.GET.copy()
    params.pop("page", None)
    tags = params.getlist("tag")
    if tag not in tags:
        tags.append(tag)
    params.setlist("tag", tags)
    return reverse("produse") + "?" + params.urlencode()

# Afișează detaliile produsului.
def produs_detaliu(request, slug):
    produs = get_object_or_404(
        Produs.objects.select_related("categorie", "brand", "ambalaj").prefetch_related("ingrediente"),
        slug=slug,
    )
    similare = Produs.objects.filter(categorie=produs.categorie).exclude(pk=produs.pk).order_by("?")[:4]
    return render(request, "Atelier_Ciocolata/produs_detaliu.html", {
        "produs": produs, "similare": similare,
        "taguri_link": [{"nume": t, "url": _url_tag_toate_produsele(request, t)} for t in produs.taguri],
        "stoc_limitat": produs.stoc < settings.STOC_MIN,
    })

# TASK 3.1.13: Generează codul semnat pentru cererea de contact.
def genereaza_cod_cerere():
    return signing.dumps({"t": int(time.time())}, salt="atelier-contact")

# TASK 3.1.7: Returnează departamentele pentru tipul de mesaj ales.
def departamente_json(request, tip_slug):
    tip = get_object_or_404(TipMesaj, slug=tip_slug)
    return JsonResponse(list(tip.departamente.values("id", "nume")), safe=False)

# TASK 3.4.2-3: Transformă mesajul în paragrafe HTML și corectează majusculele.
def _mesaj_html(text):
    paragrafe = []
    for linie in text.splitlines():
        linie = re.sub(r"\s{2,}", " ", linie.strip())
        if linie:
            linie = re.sub(r"([.!?]+)(\s*)([a-zăâîșț])",
                           lambda m: m.group(1) + m.group(2) + m.group(3).upper(), linie)
            paragrafe.append("<p>" + html.escape(linie) + "</p>")
    return "\n".join(paragrafe)

# TASK 3.5.1: Creează folderul dacă nu există.
def _creeaza_folder(cale):
    try:
        os.mkdir(cale)
    except FileExistsError:
        pass


# TASK 3.1-3.5: Gestionează formularul și salvarea mesajului.
def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.cleaned_data
            departament = Departament.objects.get(pk=d["departament"])
            tip = TipMesaj.objects.get(slug=d["tip_mesaj"])
            acum, timestamp = timezone.localtime(timezone.now()), int(time.time())
            # TASK 3.4.1 și 3.4.4: Calculează vârsta și marchează mesajul urgent.
            urgent = d["min_zile"] == tip.min_zile
            ani, luni = calculeaza_varsta(d["data_nasterii"], timezone.localdate())
            imagini, imagini_campuri = [], {}
            # TASK 3.1.11: Salvează maximum trei imagini.
            for i in range(1, 4):
                imagine = d.get(f"imagine{i}")
                url = ""
                if imagine:
                    nume = get_valid_filename(Path(imagine.name).name)
                    cale = default_storage.save(f"contact/{departament.slug}/{timestamp}_{i}_{nume}", imagine)
                    url = settings.MEDIA_URL + cale
                    imagini.append(url)
                imagini_campuri[f"imagine{i}"] = url
            # TASK 3.4 și 3.5.2-4: Pregătește datele pentru fișierul JSON.
            date_json = {
                "nume": d["nume"], "prenume": d["prenume"], "cnp": d["cnp"],
                "data_nasterii": f"{ani} ani și {luni} luni", "email": d["email"],
                "telefon": d["telefon"], "tip_mesaj": tip.nume, "tip_mesaj_slug": tip.slug,
                "departament": departament.nume, "departament_slug": departament.slug,
                "subiect": d["subiect"], "min_zile": d["min_zile"],
                "mesaj": _mesaj_html(d["mesaj"]), "imagini": imagini, **imagini_campuri,
                "gdpr": d["gdpr"], "cod_cerere": d["cod_cerere"], "urgent": urgent,
                "ip": request.META.get("HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", "Necunoscut")).split(",")[0].strip(),
                "data_primire": acum.isoformat(),
            }
            # TASK 3.5.1 și 3.5.3: Creează folderele și numele fișierului.
            folder = Path(__file__).resolve().parent / "Mesaje_nerezolvate"
            _creeaza_folder(folder)
            for dept in Departament.objects.all():
                _creeaza_folder(folder / dept.slug)
            nume_fisier = f"mesaj_{timestamp}{'_urgent' if urgent else ''}.json"
            # TASK 3.5.2-4: Salvează datele mesajului în JSON.
            with open(folder / departament.slug / nume_fisier, "w", encoding="utf-8") as f:
                json.dump(date_json, f, ensure_ascii=False, indent=2)
            # TASK 1: Mesaj de succes la trimiterea formularului.
            messages.success(request, "Mesajul a fost trimis cu succes. Vă vom răspunde în termenul indicat.")
            return redirect("contact")

        # TASK 1: Mesaj de eroare la completarea incorectă a formularului.
        messages.error(request, "Mesajul nu a fost trimis. Verificați câmpurile evidențiate.")
    else:
        form = ContactForm(initial={"cod_cerere": genereaza_cod_cerere()})
        # TASK 1: Mesaj debug la deschiderea formularului.
        messages.debug(request, "Pagina de contact a fost deschisă; formularul a primit un cod semnat.")

    return render(request, "Atelier_Ciocolata/contact.html", {"form": form})

# TASK 3.5.5-6: Afișează mesajele unui departament și marchează tipurile/urgența.
def mesaje(request, departament):
    dept = get_object_or_404(Departament, slug=departament)
    folder = Path(__file__).resolve().parent / "Mesaje_nerezolvate" / dept.slug
    an, luna, zi = request.GET.get("an"), request.GET.get("luna"), request.GET.get("zi")
    data_cautata, rezultate = None, []
    # TASK 3.5.5: Verifică formatul datei.
    try:
        if zi and not (an and luna) or luna and not an:
            raise ValueError
        if an:
            data_cautata = date(int(an), int(luna or 1), int(zi or 1))
    except (ValueError, TypeError):
        messages.error(request, "Data trebuie introdusă ca an, an+luna sau an+luna+zi.")

    # TASK 1: Mesaj info pentru arhiva departamentului.
    messages.info(request, f"Arhiva este filtrată pentru departamentul {dept.nume} și data selectată.")

    # Citește mesajele și aplică filtrul de dată.
    if folder.exists():
        for fisier in sorted(folder.glob("mesaj_*.json"), reverse=True):
            try:
                with open(fisier, encoding="utf-8") as f:
                    date_mesaj = json.load(f)
                data_mesaj = datetime.fromisoformat(date_mesaj["data_primire"]).date()
                if an and data_cautata:
                    if data_mesaj.year != int(an) or (luna and data_mesaj.month != int(luna)) or (zi and data_mesaj.day != int(zi)):
                        continue
                date_mesaj["clasa_tip"] = date_mesaj.get("tip_mesaj_slug", "general")
                date_mesaj["nume_fisier"] = fisier.name
                rezultate.append(date_mesaj)
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                continue

    return render(request, "Atelier_Ciocolata/mesaje.html", {
        "departament": dept, "mesaje": rezultate,
        "an": an or "", "luna": luna or "", "zi": zi or "",
    })

# TASK 4.1-4.10: Adaugă produs folosind ModelForm și calculează prețul.
def produs_nou(request):
    if request.method == "POST":
        form = ProdusCreateForm(request.POST, request.FILES)
        if form.is_valid():
            # TASK 4.10: Folosește commit=False pentru câmpurile adiționale.
            produs = form.save(commit=False)
            cost, adaos = form.cleaned_data["cost_productie"], form.cleaned_data["adaos_procent"]

            # TASK 4.3: Calculează prețul din cost și adaos.
            produs.pret = (cost * (1 + adaos / Decimal("100"))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            produs.save()
            form.save_m2m()

            # TASK 1: Mesaj de succes după adăugarea produsului.
            messages.success(request, f"Produsul a fost adăugat. Prețul calculat este {produs.pret} lei.")
            return redirect(produs.get_absolute_url())

        # TASK 1: Mesaj de eroare la date invalide.
        messages.error(request, "Produsul nu a fost salvat. Verificați câmpurile.")
    else:
        form = ProdusCreateForm()
        # TASK 1: Mesaj debug la deschiderea formularului.
        messages.debug(request, "Formularul de adăugare produs a fost deschis.")

    return render(request, "Atelier_Ciocolata/produs_nou.html", {"form": form})


# Pagină pentru erorile 404.
def pagina_404(request, exception):
    return render(request, "Atelier_Ciocolata/404.html", status=404)