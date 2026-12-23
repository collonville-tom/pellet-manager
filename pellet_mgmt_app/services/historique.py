from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from django.core.paginator import Paginator
from django.utils import timezone

from pellet_mgmt_app.forms import (
    HISTORIQUE_DEFAULT_PAGE_SIZE,
    HISTORIQUE_PAGE_SIZE_CHOICES,
)
from pellet_mgmt_app.models import Consomation
from pellet_mgmt_app.services.stock import StockView


@dataclass(frozen=True)
class PelletTypeOption:
    """Option affichée dans le sélecteur de type de sac."""

    id: int
    label: str
    is_depleted: bool


@dataclass(frozen=True)
class PelletTypeOptionGroup:
    """Groupe d'options (<optgroup>) pour le sélecteur de type de sac."""

    label: str
    options: list[PelletTypeOption]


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


def get_last_consumed_pellet_type_id() -> int | None:
    """Retourne l'identifiant du dernier type de sac consommé ou perdu, ou None."""
    return (
        Consomation.objects.order_by("-date", "-id")
        .values_list("type_id", flat=True)
        .first()
    )


def _split_and_sort_summaries(
    stock_summaries: Sequence[StockView],
) -> tuple[list[StockView], list[StockView]]:
    """Sépare les lots en stock (FIFO) et épuisés (plus récents en tête)."""
    in_stock = sorted(
        (item for item in stock_summaries if int(item.quantite_restante) > 0),
        key=lambda item: (item.date_achat, item.id),
    )
    depleted = sorted(
        (item for item in stock_summaries if int(item.quantite_restante) <= 0),
        key=lambda item: (item.date_achat, item.id),
        reverse=True,
    )
    return in_stock, depleted


def _format_pellet_option_label(summary: StockView) -> str:
    """Formate le libellé d'une option de type de sac avec son état de stock."""
    remaining = int(summary.quantite_restante)
    if remaining > 0:
        unit = "restant" if remaining == 1 else "restants"
        return f"{summary.name} ({remaining} {unit})"
    if remaining == 0:
        return f"{summary.name} (épuisé)"
    return f"{summary.name} (épuisé : {remaining})"


def _build_option_group(
    label: str,
    items: Sequence[StockView],
    is_depleted: bool,
) -> PelletTypeOptionGroup:
    return PelletTypeOptionGroup(
        label=label,
        options=[
            PelletTypeOption(
                id=item.id,
                label=_format_pellet_option_label(item),
                is_depleted=is_depleted,
            )
            for item in items
        ],
    )


def resolve_default_pellet_type_id(
    stock_summaries: Sequence[StockView],
    last_consumed_type_id: int | None,
) -> int | None:
    """Résout le type de sac pré-sélectionné : dernier consommé en stock > FIFO > repli."""
    in_stock, depleted = _split_and_sort_summaries(stock_summaries)
    if last_consumed_type_id in {item.id for item in in_stock}:
        return last_consumed_type_id
    if in_stock:
        return in_stock[0].id
    if last_consumed_type_id in {item.id for item in depleted}:
        return last_consumed_type_id
    return depleted[0].id if depleted else None


def build_pellet_type_selector_groups(
    stock_summaries: Sequence[StockView],
) -> list[PelletTypeOptionGroup]:
    """Construit les groupes En stock (FIFO) et Épuisés sans groupe vide."""
    in_stock, depleted = _split_and_sort_summaries(stock_summaries)
    groups: list[PelletTypeOptionGroup] = []
    if in_stock:
        groups.append(_build_option_group("En stock", in_stock, is_depleted=False))
    if depleted:
        groups.append(_build_option_group("Épuisés", depleted, is_depleted=True))
    return groups


def get_default_consumption_date() -> str:
    """Retourne la date locale du jour au format ISO YYYY-MM-DD."""
    return timezone.localdate().isoformat()


def get_consumption_selector_context(
    stock_summaries: Sequence[StockView],
) -> dict[str, Any]:
    """Assemble les groupes d'options et les valeurs par défaut pour la vue."""
    last_consumed_id = get_last_consumed_pellet_type_id()
    return {
        "pellet_type_groups": build_pellet_type_selector_groups(stock_summaries),
        "default_pellet_type_id": resolve_default_pellet_type_id(
            stock_summaries,
            last_consumed_id,
        ),
        "default_date": get_default_consumption_date(),
    }
