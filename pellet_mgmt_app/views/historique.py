from __future__ import annotations

from django.http import HttpRequest, HttpResponse, QueryDict
from django.shortcuts import render

from pellet_mgmt_app.forms import HistoriquePaginationForm
from pellet_mgmt_app.models import Consomation, PelletType
from pellet_mgmt_app.services.historique import get_paginated_consommations
from pellet_mgmt_app.services.stock import get_stock_summaries


def _create_consommation_from_post(post_data: QueryDict) -> None:
    pellet_type = PelletType.objects.get(pk=post_data.get("type"))
    Consomation.objects.create(
        type=pellet_type,
        date=post_data.get("date"),
        isPerte=post_data.get("isPerte") or False,
    )


def _resolve_pagination_params(request: HttpRequest) -> tuple[int, int]:
    if request.method == "POST":
        source = request.POST if "page_size" in request.POST else request.GET
        form = HistoriquePaginationForm(source)
        return 1, form.get_page_size()
    form = HistoriquePaginationForm(request.GET)
    return form.get_page_number(), form.get_page_size()


def historique(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        _create_consommation_from_post(request.POST)
    page_number, page_size = _resolve_pagination_params(request)
    pagination = get_paginated_consommations(page=page_number, page_size=page_size)
    context = {
        "pelletType": get_stock_summaries(),
        "consommations": pagination["page_obj"],
        "page_obj": pagination["page_obj"],
        "page_range": pagination["page_range"],
        "paginator_ellipsis": pagination["ellipsis"],
        "page_size": pagination["page_size"],
        "page_size_choices": pagination["page_size_choices"],
    }
    return render(request, "historique.html", context)
