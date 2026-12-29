from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable

from django.db.models import Count
from django.utils import timezone

from pellet_mgmt_app.models import Consomation
from pellet_mgmt_app.services.calendar import (
    CALENDAR_LABELS,
    CALENDAR_SLOTS,
    SEASON_START_MONTH,
    format_season_label,
    get_heating_season,
    resolve_season_slot_date,
)
from pellet_mgmt_app.services.weather import (
    WeatherFetchError,
    fetch_douai_daily_mean_temperatures,
)

ROLLING_WINDOW_MIN_DAYS = 1
ROLLING_WINDOW_MAX_DAYS = 30
ROLLING_WINDOW_DAYS = 7
WEATHER_ROLLING_WINDOW_DAYS = 7

WeatherFetcher = Callable[[date, date], dict[date, float]]
_DEFAULT_WEATHER_FETCHER: Any = object()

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


@dataclass(frozen=True)
class _DashboardBuildContext:
    counts: dict[date, int]
    daily_temperatures: dict[date, float]
    reference_today: date
    weather_available: bool
    window_days: int = ROLLING_WINDOW_DAYS


def _normalize_window_days(window_days: int) -> int:
    if isinstance(window_days, bool) or not isinstance(window_days, int):
        return ROLLING_WINDOW_DAYS
    if ROLLING_WINDOW_MIN_DAYS <= window_days <= ROLLING_WINDOW_MAX_DAYS:
        return window_days
    return ROLLING_WINDOW_DAYS


def fetch_daily_normal_consumption_counts() -> dict[date, int]:
    """Agrège en une requête ORM le nombre de consommations normales par date."""
    rows = (
        Consomation.objects.filter(isPerte=False)
        .values("date")
        .annotate(total=Count("id"))
    )
    return {row["date"]: row["total"] for row in rows}


def _empty_dashboard_payload(window_days: int = ROLLING_WINDOW_DAYS) -> dict[str, Any]:
    return {
        "labels": list(CALENDAR_LABELS),
        "datasets": [],
        "weather_datasets": [],
        "seasons_summary": [],
        "has_data": False,
        "weather_available": False,
        "window_days": window_days,
    }


def _resolve_weather_fetcher(
    weather_fetcher: WeatherFetcher | None,
) -> WeatherFetcher | None:
    if weather_fetcher is _DEFAULT_WEATHER_FETCHER:
        return fetch_douai_daily_mean_temperatures
    return weather_fetcher


def _group_totals_by_season(counts: dict[date, int]) -> dict[tuple[int, int], int]:
    season_totals: dict[tuple[int, int], int] = defaultdict(int)
    for consumption_date, total in counts.items():
        season_totals[get_heating_season(consumption_date)] += total
    return season_totals


def _fetch_weather_for_seasons(
    sorted_seasons: list[tuple[int, int]],
    reference_today: date,
    weather_fetcher: WeatherFetcher | None,
) -> tuple[dict[date, float], bool]:
    if weather_fetcher is None or not sorted_seasons:
        return {}, False
    earliest_start = date(sorted_seasons[0][0], SEASON_START_MONTH, 1) - timedelta(
        days=WEATHER_ROLLING_WINDOW_DAYS - 1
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
    return (temperatures, True) if temperatures else ({}, False)


def _compute_rolling_consumption(
    counts: dict[date, int],
    current_date: date,
    window_days: int,
) -> float:
    window_sum = sum(
        counts.get(current_date - timedelta(days=offset), 0)
        for offset in range(window_days)
    )
    return round(window_sum / window_days, 2)


def _compute_rolling_temperature(
    daily_temperatures: dict[date, float],
    current_date: date,
) -> float | None:
    window_temps = [
        daily_temperatures[current_date - timedelta(days=offset)]
        for offset in range(WEATHER_ROLLING_WINDOW_DAYS)
        if (current_date - timedelta(days=offset)) in daily_temperatures
    ]
    return round(sum(window_temps) / len(window_temps), 2) if window_temps else None


def _compute_season_average_temperature(
    daily_temperatures: dict[date, float],
    season_start: date,
    cutoff_date: date,
) -> float | None:
    season_temps = [
        temp_val
        for day, temp_val in daily_temperatures.items()
        if season_start <= day <= cutoff_date
    ]
    return round(sum(season_temps) / len(season_temps), 1) if season_temps else None


def _build_preamble_counts(counts: dict[date, int], season_start: date) -> list[int]:
    preamble_len = ROLLING_WINDOW_MAX_DAYS - 1
    return [
        counts.get(season_start - timedelta(days=preamble_len - idx), 0)
        for idx in range(preamble_len)
    ]


def _compute_season_series(
    season: tuple[int, int],
    ctx: _DashboardBuildContext,
    cutoff_date: date,
) -> tuple[list[float | None], list[int | None], list[float | None]]:
    start_year, end_year = season
    series_values: list[float | None] = []
    daily_counts: list[int | None] = []
    weather_values: list[float | None] = []
    for month, day in CALENDAR_SLOTS:
        current_date = resolve_season_slot_date(start_year, end_year, month, day)
        if current_date is None or current_date > cutoff_date:
            series_values.append(None)
            daily_counts.append(None)
            if ctx.weather_available:
                weather_values.append(None)
            continue
        series_values.append(_compute_rolling_consumption(ctx.counts, current_date, ctx.window_days))
        daily_counts.append(ctx.counts.get(current_date, 0))
        if ctx.weather_available:
            weather_values.append(_compute_rolling_temperature(ctx.daily_temperatures, current_date))
    return series_values, daily_counts, weather_values


def _build_weather_season_entry(
    label: str,
    color: str,
    is_current: bool,
    weather_values: list[float | None],
    ctx: _DashboardBuildContext,
    season_start: date,
    cutoff_date: date,
) -> tuple[dict[str, Any] | None, float | None]:
    if not ctx.weather_available:
        return None, None
    avg_temp = _compute_season_average_temperature(ctx.daily_temperatures, season_start, cutoff_date)
    weather_dataset = {
        "label": label,
        "data": weather_values,
        "avg_temp": avg_temp,
        "color": color,
        "is_current": is_current,
    }
    return weather_dataset, avg_temp


def _build_consumption_dataset(
    label: str,
    color: str,
    is_current: bool,
    series_values: list[float | None],
    daily_counts: list[int | None],
    total_bags: int,
    ctx: _DashboardBuildContext,
    season_start: date,
) -> dict[str, Any]:
    return {
        "label": label,
        "data": series_values,
        "daily_counts": daily_counts,
        "preamble_counts": _build_preamble_counts(ctx.counts, season_start),
        "total_bags": total_bags,
        "color": color,
        "is_current": is_current,
    }


def _build_single_season_payload(
    index: int,
    season: tuple[int, int],
    total_bags: int,
    ctx: _DashboardBuildContext,
) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]:
    start_year, end_year = season
    label = format_season_label(season)
    color = SEASON_COLORS[index % len(SEASON_COLORS)]
    is_current = season == get_heating_season(ctx.reference_today)
    cutoff_date = min(date(end_year, 8, 31), ctx.reference_today)
    season_start = date(start_year, SEASON_START_MONTH, 1)
    series_values, daily_counts, weather_values = _compute_season_series(season, ctx, cutoff_date)
    weather_dataset, avg_temp = _build_weather_season_entry(
        label, color, is_current, weather_values, ctx, season_start, cutoff_date
    )
    dataset = _build_consumption_dataset(
        label, color, is_current, series_values, daily_counts, total_bags, ctx, season_start
    )
    summary = {"label": label, "total_bags": total_bags, "avg_temp": avg_temp, "color": color, "is_current": is_current}
    return dataset, weather_dataset, summary


def _assemble_seasons_payload(
    sorted_seasons: list[tuple[int, int]],
    season_totals: dict[tuple[int, int], int],
    ctx: _DashboardBuildContext,
) -> dict[str, Any]:
    datasets, weather_datasets, seasons_summary = [], [], []
    for index, season in enumerate(sorted_seasons):
        dataset, weather_dataset, summary = _build_single_season_payload(
            index, season, season_totals[season], ctx
        )
        datasets.append(dataset)
        if weather_dataset is not None:
            weather_datasets.append(weather_dataset)
        seasons_summary.append(summary)
    return {
        "labels": list(CALENDAR_LABELS),
        "datasets": datasets,
        "weather_datasets": weather_datasets,
        "seasons_summary": seasons_summary,
        "has_data": True,
        "weather_available": ctx.weather_available,
        "window_days": ctx.window_days,
    }


def build_seasonal_consumption_data(
    daily_counts: dict[date, int],
    today: date | None = None,
    weather_fetcher: WeatherFetcher | None = _DEFAULT_WEATHER_FETCHER,
    window_days: int = ROLLING_WINDOW_DAYS,
) -> dict[str, Any]:
    """Calcule les courbes de consommation (fenêtre 1..30 j) et météo (7 j) par saison."""
    normalized_window = _normalize_window_days(window_days)
    counts = {day: total for day, total in daily_counts.items() if total > 0}
    if not counts:
        return _empty_dashboard_payload(normalized_window)

    reference_today = today if today is not None else timezone.localdate()
    season_totals = _group_totals_by_season(counts)
    sorted_seasons = sorted(season_totals.keys())
    daily_temperatures, weather_available = _fetch_weather_for_seasons(
        sorted_seasons, reference_today, _resolve_weather_fetcher(weather_fetcher)
    )
    ctx = _DashboardBuildContext(
        counts, daily_temperatures, reference_today, weather_available, normalized_window
    )
    return _assemble_seasons_payload(sorted_seasons, season_totals, ctx)


def get_seasonal_consumption_dashboard_data(
    today: date | None = None,
    weather_fetcher: WeatherFetcher | None = _DEFAULT_WEATHER_FETCHER,
    window_days: int = ROLLING_WINDOW_DAYS,
) -> dict[str, Any]:
    """Point d'entrée service pour la vue Tableau de bord."""
    daily_counts = fetch_daily_normal_consumption_counts()
    return build_seasonal_consumption_data(
        daily_counts,
        today=today,
        weather_fetcher=weather_fetcher,
        window_days=window_days,
    )
