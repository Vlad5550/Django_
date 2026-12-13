from django.conf import settings
from .models import Categorie


# LAB 4, TASK QUERYSETS, subpunctul 8: meniul ia automat doar categoriile care au produse.
# Datele firmei și categoriile care au cel puțin un produs sunt disponibile în meniu.
def company_context(request):
    return {
        "firma": settings.COMPANY_INFO,
        "ip_client": getattr(request, "ip_client", "Necunoscut"),
        "categorii_meniu": Categorie.objects.filter(produse__isnull=False).distinct(),
    }
