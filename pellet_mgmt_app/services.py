from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Callable

from django.core.paginator import Paginator
from django.db.models import Count
from django.utils import timezone

from pellet_mgmt_app.forms import (
    HISTORIQUE_DEFAULT_PAGE_SIZE,
    HISTORIQUE_PAGE_SIZE_CHOICES,
)
from pellet_mgmt_app.models import Consomation
from pellet_mgmt_app.weather import (
    WeatherFetchError,
    fetch_douai_daily_mean_temperatures,
)

SEASON_START_MONTH = 9
ROLLING_WINDOW_DAYS = 7

WeatherFetcher = Callable[[date, date], dict[date, float]]
_DEFAULT_WEATHER_FETCHER: Any = object()

FRENCH_MONTHS = {
    1: "janv.",
    2: "févr.",
    3: "mars",
    4: "avr.",
    5: "mai",
    6: "juin",
    7: "juil.",
    8: "août",
    9: "sept.",
    10: "oct.",
    11: "nov.",
    12: "déc.",
}

SEASON_COLORS = [
    "#0d6efd",
    "#dc3545",
    "#198754",
    "#fd7e14",
    "#6f42c1",
    "#20c997",
    "#d63384",
    "#0dcaf0",
]


def _build_reference_calendar_slots() -> list[tuple[int, int]]:
    """Construit les 366 couples (mois, jour) du 01/09 au 31/08 (année bissextile incluse)."""
    start = date(2023, 9, 1)
    end = date(2024, 8, 31)
    slots: list[tuple[int, int]] = []
    current = start
    while current <= end:
        slots.append((current.month, current.day))
        current += timedelta(days=1)
    return slots


CALENDAR_SLOTS: list[tuple[int, int]] = _build_reference_calendar_slots()
CALENDAR_LABELS: list[str] = [
    f"{day:02d} {FRENCH_MONTHS[month]}" for month, day in CALENDAR_SLOTS
]


def get_heating_season(target_date: date) -> tuple[int, int]:
    """Retourne la saison de chauffe (année_début, année_fin) associée à une date."""
    if target_date.month >= SEASON_START_MONTH:
        return (target_date.year, target_date.year + 1)
    return (target_date.year - 1, target_date.year)


def format_season_label(season: tuple[int, int]) -> str:
    """Formate une saison sous la forme 'YYYY-(YYYY+1)'."""
    return f"{season[0]}-{season[1]}"


def fetch_daily_normal_consumption_counts() -> dict[date, int]:
    """Agrège en une requête ORM le nombre de consommations normales par date."""
    rows = (
        Consomation.objects.filter(isPerte=False)
        .values("date")
        .annotate(total=Count("id"))
    )
    return {row["date"]: row["total"] for row in rows}


def _fetch_weather_for_seasons(
    sorted_seasons: list[tuple[int, int]],
    reference_today: date,
    weather_fetcher: WeatherFetcher | None,
) -> tuple[dict[date, float], bool]:
    if weather_fetcher is None or not sorted_seasons:
        return {}, False

    earliest_start = date(sorted_seasons[0][0], SEASON_START_MONTH, 1) - timedelta(
        days=ROLLING_WINDOW_DAYS - 1
    )
    latest_cutoff = max(
        min(date(end_year, 8, 31), reference_today) for _, end_year in sorted_seasons
    )
    if earliest_start > latest_cutoff:
        return {}, False

    try:
        temperatures = weather_fetcher(earliest_start, latest_cutoff)
    except WeatherFetchError:
        return {}, False

    if not temperatures:
        return {}, False
    return temperatures, True


def build_seasonal_consumption_data(
    daily_counts: dict[date, int],
    today: date | None = None,
    weather_fetcher: WeatherFetcher | None = _DEFAULT_WEATHER_FETCHER,
) -> dict[str, Any]:
    """Calcule les courbes de consommation et de température moyenne (lissées sur 7 jours) par saison."""
    reference_today = today if today is not None else timezone.localdate()
    resolved_fetcher: WeatherFetcher | None = (
        fetch_douai_daily_mean_temperatures
        if weather_fetcher is _DEFAULT_WEATHER_FETCHER
        else weather_fetcher
    )

    counts = {day: total for day, total in daily_counts.items() if total > 0}
    if not counts:
        return {
            "labels": list(CALENDAR_LABELS),
            "datasets": [],
            "weather_datasets": [],
            "seasons_summary": [],
            "has_data": False,
            "weather_available": False,
        }

    season_totals: dict[tuple[int, int], int] = defaultdict(int)
    for consumption_date, total in counts.items():
        season_totals[get_heating_season(consumption_date)] += total

    sorted_seasons = sorted(season_totals.keys())
    daily_temperatures, weather_available = _fetch_weather_for_seasons(
        sorted_seasons, reference_today, resolved_fetcher
    )

    datasets: list[dict[str, Any]] = []
    weather_datasets: list[dict[str, Any]] = []
    seasons_summary: list[dict[str, Any]] = []

    for index, season in enumerate(sorted_seasons):
        start_year, end_year = season
        season_label = format_season_label(season)
        color = SEASON_COLORS[index % len(SEASON_COLORS)]
        season_start = date(start_year, SEASON_START_MONTH, 1)
        cutoff_date = min(date(end_year, 8, 31), reference_today)

        series_values: list[float | None] = []
        weather_values: list[float | None] = []

        for month, day in CALENDAR_SLOTS:
            year = start_year if month >= SEASON_START_MONTH else end_year
            try:
                current_date = date(year, month, day)
            except ValueError:
                series_values.append(None)
                if weather_available:
                    weather_values.append(None)
                continue

            if current_date > cutoff_date:
                series_values.append(None)
                if weather_available:
                    weather_values.append(None)
                continue

            window_sum = sum(
                counts.get(current_date - timedelta(days=offset), 0)
                for offset in range(ROLLING_WINDOW_DAYS)
            )
            series_values.append(round(window_sum / ROLLING_WINDOW_DAYS, 2))

            if weather_available:
                window_temps = [
                    daily_temperatures[current_date - timedelta(days=offset)]
                    for offset in range(ROLLING_WINDOW_DAYS)
                    if (current_date - timedelta(days=offset)) in daily_temperatures
                ]
                weather_values.append(
                    round(sum(window_temps) / len(window_temps), 2)
                    if window_temps
                    else None
                )

        avg_temp: float | None = None
        if weather_available:
            season_temps = [
                temp_val
                for day, temp_val in daily_temperatures.items()
                if season_start <= day <= cutoff_date
            ]
            if season_temps:
                avg_temp = round(sum(season_temps) / len(season_temps), 1)
            weather_datasets.append(
                {
                    "label": season_label,
                    "data": weather_values,
                    "avg_temp": avg_temp,
                    "color": color,
                }
            )

        total_bags = season_totals[season]
        datasets.append(
            {
                "label": season_label,
                "data": series_values,
                "total_bags": total_bags,
                "color": color,
            }
        )
        seasons_summary.append(
            {
                "label": season_label,
                "total_bags": total_bags,
                "avg_temp": avg_temp,
                "color": color,
            }
        )

    return {
        "labels": list(CALENDAR_LABELS),
        "datasets": datasets,
        "weather_datasets": weather_datasets,
        "seasons_summary": seasons_summary,
        "has_data": True,
        "weather_available": weather_available,
    }


def get_seasonal_consumption_dashboard_data(
    today: date | None = None,
    weather_fetcher: WeatherFetcher | None = _DEFAULT_WEATHER_FETCHER,
) -> dict[str, Any]:
    """Point d'entrée service pour la vue Tableau de bord."""
    daily_counts = fetch_daily_normal_consumption_counts()
    return build_seasonal_consumption_data(
        daily_counts,
        today=today,
        weather_fetcher=weather_fetcher,
    )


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
