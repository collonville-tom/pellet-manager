from __future__ import annotations

from datetime import date, timedelta

SEASON_START_MONTH = 9

FRENCH_MONTHS: dict[int, str] = {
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


def _build_reference_calendar_slots() -> list[tuple[int, int]]:
    """Construit les 366 couples (mois, jour) du 01/09 au 31/08 (année bissextile incluse)."""
    slots: list[tuple[int, int]] = []
    current = date(2023, 9, 1)
    end = date(2024, 8, 31)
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


def resolve_season_slot_date(
    start_year: int,
    end_year: int,
    month: int,
    day: int,
) -> date | None:
    """Résout un couple (mois, jour) d'une saison de chauffe en date, ou None hors année bissextile."""
    year = start_year if month >= SEASON_START_MONTH else end_year
    try:
        return date(year, month, day)
    except ValueError:
        return None
