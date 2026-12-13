from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("info", views.info, name="info"),
    path("log", views.log, name="log"),
    path("despre", views.despre, name="despre"),
    path("istoric", views.istoric, name="istoric"),

    # LAB 4, TASK QUERYSETS, subpunctele 1-3: rute pentru lista produselor si detaliul produsului.
    # LAB 4, TASK QUERYSETS, subpunctele 7 si 10: ruta paginii fiecarei categorii.
    # LAB 5: rutele reutilizeaza listarea pentru filtre.
    path("produse/", views.produse, name="produse"),
    path("categorii/<slug:slug>/", views.categorie_produse, name="categorie"),
    path("produs/nou/", views.produs_nou, name="produs_nou"),
    path("produs/<slug:slug>/", views.produs_detaliu, name="produs_detaliu"),

    # LAB 5, TASK 3, subpunctele 1.7 și 5.5: contact, endpoint departamente și arhiva JSON pe departament.
    path("contact/", views.contact, name="contact"),
    path("contact/departamente/<slug:tip_slug>/", views.departamente_json, name="departamente_json"),
    path("mesaje/<slug:departament>/", views.mesaje, name="mesaje"),

    path("cos_virtual", views.in_lucru, {"titlu": "Coș virtual"}, name="cos_virtual"),
    path("accesare/<int:id>/", views.accesare_id, name="accesare_id"),

    # LAB 6: înregistrare, autentificare, profil și administrarea contului.
    path("inregistrare/", views.inregistrare, name="inregistrare"),
    path("login/", views.autentificare, name="login"),
    path("logout/", views.deconectare, name="logout"),
    path("profil/", views.profil, name="profil"),
    path("parola/", views.schimbare_parola, name="schimbare_parola"),
    path("modificare-date/", views.modificare_date, name="modificare_date"),
]
