from __future__ import annotations

from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from pellet_mgmt_app.forms import ConsomationCreateForm, HistoriquePaginationForm
from pellet_mgmt_app.services.historique import (
    get_consumption_selector_context,
    get_paginated_consommations,
)
from pellet_mgmt_app.services.stock import StockView, get_stock_summaries


def _parse_int_or_none(value: str | None) -> int | None:
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def _handle_consommation_post(request: HttpRequest) -> ConsomationCreateForm | None:
    """Valide et crée la consommation en POST ; retourne le formulaire invalide sinon."""
    if request.method != "POST":
        return None
    form = ConsomationCreateForm(request.POST)
    if form.is_valid():
        form.save()
        return None
    return form


def _flatten_form_errors(form: ConsomationCreateForm) -> list[str]:
    return [
        message
        for field_errors in form.errors.values()
        for message in field_errors
    ]


def _is_checkbox_checked(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"true", "on", "1"}


def _build_consommation_form_context(
    stock_summaries: list[StockView],
    invalid_form: ConsomationCreateForm | None,
) -> dict[str, Any]:
    """Assemble les options groupées, valeurs pré-remplies et erreurs du formulaire."""
    selector = get_consumption_selector_context(stock_summaries)
    if invalid_form is None:
        return {
            "pellet_type_groups": selector["pellet_type_groups"],
            "selected_pellet_type_id": selector["default_pellet_type_id"],
            "selected_date": selector["default_date"],
            "selected_is_perte": False,
            "consommation_form_errors": [],
        }
    return {
        "pellet_type_groups": selector["pellet_type_groups"],
        "selected_pellet_type_id": _parse_int_or_none(invalid_form.data.get("type")),
        "selected_date": str(invalid_form.data.get("date", "")),
        "selected_is_perte": _is_checkbox_checked(invalid_form.data.get("isPerte")),
        "consommation_form_errors": _flatten_form_errors(invalid_form),
    }


def _resolve_pagination_params(request: HttpRequest) -> tuple[int, int]:
    if request.method == "POST":
        source = request.POST if "page_size" in request.POST else request.GET
        form = HistoriquePaginationForm(source)
        return 1, form.get_page_size()
    form = HistoriquePaginationForm(request.GET)
    return form.get_page_number(), form.get_page_size()


def historique(request: HttpRequest) -> HttpResponse:
    invalid_form = _handle_consommation_post(request)
    page_number, page_size = _resolve_pagination_params(request)
    stock_summaries = get_stock_summaries()
    pagination = get_paginated_consommations(page=page_number, page_size=page_size)
    context = {
        "pelletType": stock_summaries,
        "consommations": pagination["page_obj"],
        "page_obj": pagination["page_obj"],
        "page_range": pagination["page_range"],
        "paginator_ellipsis": pagination["ellipsis"],
        "page_size": pagination["page_size"],
        "page_size_choices": pagination["page_size_choices"],
        **_build_consommation_form_context(stock_summaries, invalid_form),
    }
    return render(request, "historique.html", context)
