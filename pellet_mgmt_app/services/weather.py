from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from typing import Any

from django.core.cache import cache
from django.utils import timezone

DOUAI_LATITUDE = 50.3714
DOUAI_LONGITUDE = 3.0800
DOUAI_TIMEZONE = "Europe/Paris"

ARCHIVE_API_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"

REQUEST_TIMEOUT_SECONDS = 5
RECENT_WINDOW_DAYS = 7
HISTORICAL_CACHE_TTL_SECONDS = 60 * 60 * 24
RECENT_CACHE_TTL_SECONDS = 60 * 60 * 6


class WeatherFetchError(Exception):
    """Erreur levée lorsque la récupération des données météo externes échoue."""


def _request_json(base_url: str, params: dict[str, Any]) -> dict[str, Any]:
    url = f"{base_url}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise WeatherFetchError(f"Erreur réseau ou JSON Open-Meteo: {exc}") from exc

    if not isinstance(payload, dict):
        raise WeatherFetchError("Réponse Open-Meteo inattendue (objet JSON attendu).")
    return payload


def _extract_daily_lists(payload: dict[str, Any]) -> tuple[list[Any], list[Any]]:
    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise WeatherFetchError("Section 'daily' absente de la réponse Open-Meteo.")

    times = daily.get("time")
    temps = daily.get("temperature_2m_mean")
    if not isinstance(times, list) or not isinstance(temps, list) or len(times) != len(temps):
        raise WeatherFetchError("Données journalières Open-Meteo invalides.")
    return times, temps


def _parse_daily_mean_temperatures(payload: dict[str, Any]) -> dict[date, float]:
    times, temps = _extract_daily_lists(payload)
    parsed: dict[date, float] = {}
    for day_str, temp_val in zip(times, temps):
        if temp_val is None:
            continue
        try:
            parsed[date.fromisoformat(str(day_str))] = float(temp_val)
        except (TypeError, ValueError) as exc:
            raise WeatherFetchError(f"Entrée météo invalide ({day_str}: {temp_val}).") from exc
    return parsed


def _build_weather_cache_key(start_date: date, end_date: date) -> str:
    return (
        f"weather:douai:{DOUAI_LATITUDE}:{DOUAI_LONGITUDE}:"
        f"{start_date.isoformat()}:{end_date.isoformat()}"
    )


def _fetch_archive_temperatures(start_date: date, end_date: date) -> dict[date, float]:
    payload = _request_json(
        ARCHIVE_API_URL,
        {
            "latitude": DOUAI_LATITUDE,
            "longitude": DOUAI_LONGITUDE,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": "temperature_2m_mean",
            "timezone": DOUAI_TIMEZONE,
        },
    )
    return _parse_daily_mean_temperatures(payload)


def _fetch_recent_temperatures() -> dict[date, float]:
    payload = _request_json(
        FORECAST_API_URL,
        {
            "latitude": DOUAI_LATITUDE,
            "longitude": DOUAI_LONGITUDE,
            "daily": "temperature_2m_mean",
            "past_days": RECENT_WINDOW_DAYS,
            "forecast_days": 0,
            "timezone": DOUAI_TIMEZONE,
        },
    )
    return _parse_daily_mean_temperatures(payload)


def _merge_missing_temperatures(
    temperatures: dict[date, float],
    recent: dict[date, float],
    start_date: date,
    end_date: date,
) -> None:
    for day, temp_val in recent.items():
        if start_date <= day <= end_date and day not in temperatures:
            temperatures[day] = temp_val


def _complement_recent_temperatures(
    temperatures: dict[date, float],
    start_date: date,
    effective_end: date,
) -> None:
    try:
        recent = _fetch_recent_temperatures()
    except WeatherFetchError:
        return
    _merge_missing_temperatures(temperatures, recent, start_date, effective_end)


def fetch_douai_daily_mean_temperatures(
    start_date: date,
    end_date: date,
    today: date | None = None,
) -> dict[date, float]:
    """Récupère à la volée les températures moyennes quotidiennes (°C) de Douai via Open-Meteo."""
    reference_today = today if today is not None else timezone.localdate()
    effective_end = min(end_date, reference_today)
    if start_date > effective_end:
        return {}
    cache_key = _build_weather_cache_key(start_date, effective_end)
    if (cached := cache.get(cache_key)) is not None:
        return dict(cached)
    temperatures = _fetch_archive_temperatures(start_date, effective_end)
    is_recent = effective_end >= (reference_today - timedelta(days=RECENT_WINDOW_DAYS))
    if is_recent:
        _complement_recent_temperatures(temperatures, start_date, effective_end)
    ttl = RECENT_CACHE_TTL_SECONDS if is_recent else HISTORICAL_CACHE_TTL_SECONDS
    cache.set(cache_key, dict(temperatures), timeout=ttl)
    return dict(temperatures)
