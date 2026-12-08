from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("info", views.info, name="info"),
    path("log", views.log, name="log"),
    path("despre", views.despre, name="despre"),
    path("istoric", views.istoric, name="istoric"),

    # LAB 4 + LAB 5 - magazin, filtre, sortare și paginare.
    path("produse/", views.produse, name="produse"),
    path("categorii/<slug:slug>/", views.categorie_produse, name="categorie"),
    path("produs/nou/", views.produs_nou, name="produs_nou"),
    path("produs/<slug:slug>/", views.produs_detaliu, name="produs_detaliu"),

    # LAB 5 - contact, departamente dinamice și mesaje salvate JSON.
    path("contact/", views.contact, name="contact"),
    path("contact/departamente/<slug:tip_slug>/", views.departamente_json, name="departamente_json"),
    path("mesaje/<slug:departament>/", views.mesaje, name="mesaje"),

    path("cos_virtual", views.in_lucru, {"titlu": "Coș virtual"}, name="cos_virtual"),
    path("accesare/<int:id>/", views.accesare_id, name="accesare_id"),
]
