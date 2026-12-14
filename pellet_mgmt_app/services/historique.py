from __future__ import annotations

from typing import Any

from django.core.paginator import Paginator

from pellet_mgmt_app.forms import (
    HISTORIQUE_DEFAULT_PAGE_SIZE,
    HISTORIQUE_PAGE_SIZE_CHOICES,
)
from pellet_mgmt_app.models import Consomation


def _resolve_page_size(page_size: int | str | None) -> int:
    """Valide défensivement la taille de page contre la liste blanche autorisée."""
    try:
        parsed = int(page_size) if page_size is not None else HISTORIQUE_DEFAULT_PAGE_SIZE
    except (TypeError, ValueError):
        return HISTORIQUE_DEFAULT_PAGE_SIZE
    if parsed in HISTORIQUE_PAGE_SIZE_CHOICES:
        return parsed
    return HISTORIQUE_DEFAULT_PAGE_SIZE


def _resolve_page_number(page: int | str | None) -> int:
    """Normalise un numéro de page vers un entier >= 1 (repli sur 1 si invalide ou <= 0)."""
    if page is None:
        return 1
    try:
        parsed = int(str(page).strip())
    except ValueError:
        return 1
    return parsed if parsed >= 1 else 1


def get_paginated_consommations(
    page: int | str | None = 1,
    page_size: int | str | None = HISTORIQUE_DEFAULT_PAGE_SIZE,
) -> dict[str, Any]:
    """Retourne une page de consommations chargée par tranche SQL avec jointure sur PelletType."""
    resolved_page = _resolve_page_number(page)
    resolved_page_size = _resolve_page_size(page_size)
    queryset = Consomation.objects.select_related("type").order_by("-date", "-id")
    paginator = Paginator(queryset, resolved_page_size)
    page_obj = paginator.get_page(resolved_page)
    page_range = list(
        paginator.get_elided_page_range(
            number=page_obj.number,
            on_each_side=2,
            on_ends=1,
        )
    )
    return {
        "page_obj": page_obj,
        "page_range": page_range,
        "ellipsis": paginator.ELLIPSIS,
        "page_size": resolved_page_size,
        "page_size_choices": HISTORIQUE_PAGE_SIZE_CHOICES,
    }
