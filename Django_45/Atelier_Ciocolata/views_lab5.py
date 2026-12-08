import html
import json
import os
import re
import time
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import get_valid_filename

from .forms import FiltruProduseForm, ContactForm, ProdusCreateForm, calculeaza_varsta
from .models import Produs, Categorie, TipMesaj, Departament


# LAB 5 - filtrarea tuturor câmpurilor produsului.
def _aplica_filtre(qs, date_form):
    d = date_form
    if d.get("id_min") is not None:
        qs = qs.filter(pk__gte=d["id_min"])
    if d.get("id_max") is not None:
        qs = qs.filter(pk__lte=d["id_max"])
    for camp in ("nume", "slug", "descriere"):
        if d.get(camp):
            qs = qs.filter(**{camp + "__icontains": d[camp]})
    for camp in ("pret", "gramaj_g", "procent_cacao", "stoc"):
        nume = {"gramaj_g": "gramaj", "procent_cacao": "cacao"}.get(camp, camp)
        if d.get(nume + "_min") is not None:
            qs = qs.filter(**{camp + "__gte": d[nume + "_min"]})
        if d.get(nume + "_max") is not None:
            qs = qs.filter(**{camp + "__lte": d[nume + "_max"]})
    if d.get("tip"):
        qs = qs.filter(tip=d["tip"])
    if d.get("disponibil") in ("0", "1"):
        qs = qs.filter(disponibil=(d["disponibil"] == "1"))
    if d.get("arome"):
        qs = qs.filter(arome__contains=[d["arome"]])
    if d.get("imagine") == "1":
        qs = qs.exclude(imagine="").exclude(imagine__isnull=True)
    elif d.get("imagine") == "0":
        from django.db.models import Q
        qs = qs.filter(Q(imagine="") | Q(imagine__isnull=True))
    if d.get("taguri"):
        qs = qs.filter(taguri__contains=[d["taguri"].strip().lower()])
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


def _url_pagina(request, numar, categorie=None):
    params = request.GET.copy()
    params["page"] = numar
    if categorie:
        params["categorie"] = categorie.pk
    return "?" + params.urlencode()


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


def _lista_produse(request, qs, categorie=None):
    reset = request.GET.get("reset") == "1"
    if reset:
        messages.warning(request, "Filtrele au fost resetate. Produsele se afișează din nou fără filtre.")

    form = FiltruProduseForm(
        request.GET if request.GET and not reset else None,
        categorie_blocata=categorie,
    )
    filtre_complete = False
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
                messages.info(request, "Filtrele au fost aplicate produselor afișate.")
                messages.debug(request, "Filtrarea a fost procesată de FiltruProduseForm.")
        else:
            messages.error(request, "Unele filtre nu sunt valide. Corectați câmpurile marcate.")

    # LAB 4 - tagurile se filtrează cu AND, iar sortarea este păstrată.
    tags = list(dict.fromkeys(request.GET.getlist("tag")))
    for tag in tags:
        qs = qs.filter(taguri__contains=[tag])

    coloane_sort = {"nume": "nume", "pret": "pret", "gramaj": "gramaj_g", "stoc": "stoc"}
    col = request.GET.get("col", "nume")
    sort = request.GET.get("sort", "a")
    col = col if col in coloane_sort else "nume"
    sort = sort if sort in ("a", "d") else "a"
    qs = qs.order_by(("-" if sort == "d" else "") + coloane_sort[col], "id")

    # Numărul de produse pe pagină se schimbă doar cu valori divizibile cu 1, 2 și 3.
    valori = {"6", "12", "18", "24", "30"}
    per_page = request.GET.get("per_page", str(settings.PROD_PER_PAG))
    if per_page not in valori:
        per_page = str(settings.PROD_PER_PAG)
    coloane = request.GET.get("coloane", "3")
    if coloane not in ("1", "2", "3"):
        coloane = "3"

    anterior = request.session.get("lab5_per_page")
    if anterior and anterior != per_page:
        messages.warning(request, "Ați schimbat numărul de produse pe pagină. După repaginare puteți sări peste produse sau să le revedeți.")
    request.session["lab5_per_page"] = per_page

    paginator = Paginator(qs, int(per_page))
    pagina = paginator.get_page(request.GET.get("page"))
    items = [{
        "produs": p,
        "taguri_link": [{"nume": t, "url": _url_tag(request, t, categorie=categorie)} for t in p.taguri],
        "stoc_limitat": p.stoc < settings.STOC_MIN,
    } for p in pagina]

    return render(request, "Atelier_Ciocolata/produse.html", {
        "produse_afisate": items,
        "categorie_curenta": categorie,
        "taguri_active": [{"nume": t, "url": _url_tag(request, t, True, categorie)} for t in tags],
        "page_obj": pagina,
        "pagini": [{"numar": n, "url": _url_pagina(request, n, categorie)} for n in paginator.page_range],
        "total_produse": paginator.count,
        "inceput": pagina.start_index() if paginator.count else 0,
        "sfarsit": pagina.end_index() if paginator.count else 0,
        "url_anterioara": _url_pagina(request, pagina.previous_page_number(), categorie) if pagina.has_previous() else None,
        "url_urmatoare": _url_pagina(request, pagina.next_page_number(), categorie) if pagina.has_next() else None,
        "coloana": col,
        "sortare": sort,
        "nr_coloane": coloane,
        "per_page": per_page,
        "filtru_form": form,
        "stoc_min": settings.STOC_MIN,
        "filtre_complete": filtre_complete,
    })


def produse(request):
    qs = Produs.objects.select_related("categorie", "brand", "ambalaj").prefetch_related("ingrediente")
    return _lista_produse(request, qs)


def categorie_produse(request, slug):
    categorie = get_object_or_404(Categorie, slug=slug)
    qs = Produs.objects.filter(categorie=categorie).select_related("categorie", "brand", "ambalaj")
    return _lista_produse(request, qs, categorie)


def _url_tag_toate_produsele(request, tag):
    params = request.GET.copy()
    params.pop("page", None)
    tags = params.getlist("tag")
    if tag not in tags:
        tags.append(tag)
    params.setlist("tag", tags)
    return reverse("produse") + "?" + params.urlencode()


def produs_detaliu(request, slug):
    produs = get_object_or_404(
        Produs.objects.select_related("categorie", "brand", "ambalaj").prefetch_related("ingrediente"),
        slug=slug,
    )
    similare = Produs.objects.filter(categorie=produs.categorie).exclude(pk=produs.pk).order_by("?")[:4]
    return render(request, "Atelier_Ciocolata/produs_detaliu.html", {
        "produs": produs,
        "similare": similare,
        "taguri_link": [{"nume": t, "url": _url_tag_toate_produsele(request, t)} for t in produs.taguri],
        "stoc_limitat": produs.stoc < settings.STOC_MIN,
    })


# Codul ascuns este semnat de server și expiră după o oră.
def genereaza_cod_cerere():
    return signing.dumps({"t": int(time.time())}, salt="atelier-contact")


def departamente_json(request, tip_slug):
    tip = get_object_or_404(TipMesaj, slug=tip_slug)
    date = list(tip.departamente.values("id", "nume"))
    return JsonResponse(date, safe=False)


def _mesaj_html(text):
    paragrafe = []
    for linie in text.splitlines():
        linie = re.sub(r"\s{2,}", " ", linie.strip())
        if not linie:
            continue
        linie = re.sub(
            r"([.!?]+)(\s*)([a-zăâîșț])",
            lambda m: m.group(1) + m.group(2) + m.group(3).upper(),
            linie,
        )
        paragrafe.append("<p>" + html.escape(linie) + "</p>")
    return "\n".join(paragrafe)


def _creeaza_folder(cale):
    try:
        os.mkdir(cale)
    except FileExistsError:
        pass


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.cleaned_data
            departament = d["departament"]
            tip = d["tip_mesaj"]
            acum = timezone.localtime(timezone.now())
            timestamp = int(time.time())
            urgent = d["min_zile"] == tip.min_zile
            ani, luni = calculeaza_varsta(d["data_nasterii"], timezone.localdate())

            imagini = []
            imagini_campuri = {}
            for i in range(1, 4):
                imagine = d.get(f"imagine{i}")
                url = ""
                if imagine:
                    nume = get_valid_filename(Path(imagine.name).name)
                    cale = default_storage.save(
                        f"contact/{departament.slug}/{timestamp}_{i}_{nume}", imagine
                    )
                    url = settings.MEDIA_URL + cale
                    imagini.append(url)
                imagini_campuri[f"imagine{i}"] = url

            date_json = {
                "nume": d["nume"],
                "prenume": d["prenume"],
                "cnp": d["cnp"],
                "data_nasterii": f"{ani} ani și {luni} luni",
                "email": d["email"],
                "telefon": d["telefon"],
                "tip_mesaj": tip.nume,
                "tip_mesaj_slug": tip.slug,
                "departament": departament.nume,
                "departament_slug": departament.slug,
                "subiect": d["subiect"],
                "min_zile": d["min_zile"],
                "mesaj": _mesaj_html(d["mesaj"]),
                "imagini": imagini,
                **imagini_campuri,
                "gdpr": d["gdpr"],
                "cod_cerere": d["cod_cerere"],
                "urgent": urgent,
                "ip": request.META.get("HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", "Necunoscut")).split(",")[0].strip(),
                "data_primire": acum.isoformat(),
            }

            # Folderul principal și folderul departamentului sunt create la nevoie.
            folder = Path(__file__).resolve().parent / "Mesaje_nerezolvate"
            _creeaza_folder(folder)
            for dept in Departament.objects.all():
                _creeaza_folder(folder / dept.slug)
            folder_departament = folder / departament.slug
            sufix = "_urgent" if urgent else ""
            nume_fisier = f"mesaj_{timestamp}{sufix}.json"
            with open(folder_departament / nume_fisier, "w", encoding="utf-8") as f:
                json.dump(date_json, f, ensure_ascii=False, indent=2)

            messages.success(request, "Mesajul a fost trimis cu succes. Vă vom răspunde în termenul indicat.")
            return redirect("contact")

        messages.error(request, "Mesajul nu a fost trimis. Verificați câmpurile evidențiate.")
    else:
        form = ContactForm(initial={"cod_cerere": genereaza_cod_cerere()})
        messages.debug(request, "Pagina de contact a fost deschisă; formularul a primit un cod semnat.")

    return render(request, "Atelier_Ciocolata/contact.html", {"form": form})


def mesaje(request, departament):
    dept = get_object_or_404(Departament, slug=departament)
    folder = Path(__file__).resolve().parent / "Mesaje_nerezolvate" / dept.slug
    an, luna, zi = request.GET.get("an"), request.GET.get("luna"), request.GET.get("zi")
    data_cautata = None
    try:
        if zi and not (an and luna):
            raise ValueError
        if luna and not an:
            raise ValueError
        if an:
            data_cautata = date(int(an), int(luna or 1), int(zi or 1))
    except (ValueError, TypeError):
        messages.error(request, "Data trebuie introdusă ca an, an+luna sau an+luna+zi.")
        data_cautata = None

    messages.info(request, f"Arhiva este filtrată pentru departamentul {dept.nume} și data selectată.")
    rezultate = []
    if folder.exists():
        for fisier in sorted(folder.glob("mesaj_*.json"), reverse=True):
            try:
                with open(fisier, encoding="utf-8") as f:
                    date_mesaj = json.load(f)
                data_mesaj = datetime.fromisoformat(date_mesaj["data_primire"]).date()
                if an and data_cautata:
                    if data_mesaj.year != int(an):
                        continue
                    if luna and data_mesaj.month != int(luna):
                        continue
                    if zi and data_mesaj.day != int(zi):
                        continue
                date_mesaj["clasa_tip"] = date_mesaj.get("tip_mesaj_slug", "general")
                date_mesaj["nume_fisier"] = fisier.name
                rezultate.append(date_mesaj)
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                continue

    return render(request, "Atelier_Ciocolata/mesaje.html", {
        "departament": dept,
        "mesaje": rezultate,
        "an": an or "",
        "luna": luna or "",
        "zi": zi or "",
    })


def produs_nou(request):
    if request.method == "POST":
        form = ProdusCreateForm(request.POST, request.FILES)
        if form.is_valid():
            produs = form.save(commit=False)
            cost = form.cleaned_data["cost_productie"]
            adaos = form.cleaned_data["adaos_procent"]
            produs.pret = (cost * (1 + adaos / Decimal("100"))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            produs.save()
            form.save_m2m()
            messages.success(request, f"Produsul a fost adăugat. Prețul calculat este {produs.pret} lei.")
            return redirect(produs.get_absolute_url())
        messages.error(request, "Produsul nu a fost salvat. Verificați câmpurile.")
    else:
        form = ProdusCreateForm()
        messages.debug(request, "Formularul de adăugare produs a fost deschis.")
    return render(request, "Atelier_Ciocolata/produs_nou.html", {"form": form})
