from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from pellet_mgmt_app.forms import (
    PELLET_DEFAULT_WEIGHT,
    PelletTypeCreateForm,
    flatten_form_errors,
)
from pellet_mgmt_app.services.stock import get_stock_summaries

_PELLET_FORM_FIELDS: tuple[str, ...] = ("nom", "prix", "date", "poid", "stock")


def _default_pellet_type_form_values() -> dict[str, str]:
    """Retourne les valeurs pré-remplies par défaut du formulaire d'ajout de lot."""
    return {
        "nom": "",
        "prix": "",
        "date": timezone.localdate().isoformat(),
        "poid": PELLET_DEFAULT_WEIGHT,
        "stock": "",
    }


def _handle_pellet_type_post(
    request: HttpRequest,
) -> tuple[HttpResponse | None, PelletTypeCreateForm | None]:
    """Traite un POST : redirige (PRG) si valide, sinon retourne le formulaire invalide."""
    form = PelletTypeCreateForm(request.POST)
    if not form.is_valid():
        return None, form
    form.save()
    messages.success(request, "Type de sac ajouté.")
    return redirect("stock"), None


def _build_pellet_type_form_context(
    invalid_form: PelletTypeCreateForm | None,
) -> dict[str, Any]:
    """Assemble les valeurs du formulaire (défauts ou saisies) et les erreurs à afficher."""
    if invalid_form is None:
        return {
            "pellet_type_form_values": _default_pellet_type_form_values(),
            "pellet_type_form_errors": [],
        }
    return {
        "pellet_type_form_values": {
            field: str(invalid_form.data.get(field, ""))
            for field in _PELLET_FORM_FIELDS
        },
        "pellet_type_form_errors": flatten_form_errors(invalid_form),
    }


def stock(request: HttpRequest) -> HttpResponse:
    invalid_form: PelletTypeCreateForm | None = None
    if request.method == "POST":
        redirect_response, invalid_form = _handle_pellet_type_post(request)
        if redirect_response is not None:
            return redirect_response
    context = {
        "pelletType": get_stock_summaries(),
        **_build_pellet_type_form_context(invalid_form),
    }
    return render(request, "stock.html", context)
