from __future__ import annotations

from django.contrib import messages
from django.http import HttpRequest, HttpResponse, QueryDict
from django.shortcuts import redirect, render

from pellet_mgmt_app.models import PelletType
from pellet_mgmt_app.services.stock import get_stock_summaries


def _create_pellet_type_from_post(post_data: QueryDict) -> None:
    PelletType.objects.create(
        name=post_data.get("nom"),
        date_achat=post_data.get("date"),
        prix_unite=post_data.get("prix"),
        poid_sac=post_data.get("poid"),
        quantite_initiale=post_data.get("stock"),
    )


def stock(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        _create_pellet_type_from_post(request.POST)
        messages.success(request, "Type de sac ajouté.")
        return redirect("stock")
    context = {"pelletType": get_stock_summaries()}
    return render(request, "stock.html", context)
