from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from django.db.models import Count
from django.utils import timezone

from pellet_mgmt_app.models import Consomation

SEASON_START_MONTH = 9
ROLLING_WINDOW_DAYS = 7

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


def build_seasonal_consumption_data(
    daily_counts: dict[date, int],
    today: date | None = None,
) -> dict[str, Any]:
    """Calcule les courbes de moyenne glissante sur 7 jours par saison de chauffe."""
    reference_today = today if today is not None else timezone.localdate()

    counts = {day: total for day, total in daily_counts.items() if total > 0}
    if not counts:
        return {
            "labels": list(CALENDAR_LABELS),
            "datasets": [],
            "seasons_summary": [],
            "has_data": False,
        }

    season_totals: dict[tuple[int, int], int] = defaultdict(int)
    for consumption_date, total in counts.items():
        season_totals[get_heating_season(consumption_date)] += total

    datasets: list[dict[str, Any]] = []
    seasons_summary: list[dict[str, Any]] = []

    for index, season in enumerate(sorted(season_totals.keys())):
        start_year, end_year = season
        season_label = format_season_label(season)
        color = SEASON_COLORS[index % len(SEASON_COLORS)]
        cutoff_date = min(date(end_year, 8, 31), reference_today)

        series_values: list[float | None] = []
        for month, day in CALENDAR_SLOTS:
            year = start_year if month >= SEASON_START_MONTH else end_year
            try:
                current_date = date(year, month, day)
            except ValueError:
                series_values.append(None)
                continue

            if current_date > cutoff_date:
                series_values.append(None)
                continue

            window_sum = sum(
                counts.get(current_date - timedelta(days=offset), 0)
                for offset in range(ROLLING_WINDOW_DAYS)
            )
            series_values.append(round(window_sum / ROLLING_WINDOW_DAYS, 2))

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
                "color": color,
            }
        )

    return {
        "labels": list(CALENDAR_LABELS),
        "datasets": datasets,
        "seasons_summary": seasons_summary,
        "has_data": True,
    }


def get_seasonal_consumption_dashboard_data(
    today: date | None = None,
) -> dict[str, Any]:
    """Point d'entrée service pour la vue Tableau de bord."""
    daily_counts = fetch_daily_normal_consumption_counts()
    return build_seasonal_consumption_data(daily_counts, today=today)
