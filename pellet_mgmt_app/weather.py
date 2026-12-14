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
    query = urllib.parse.urlencode(params)
    url = f"{base_url}?{query}"
    try:
        with urllib.request.urlopen(url, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            raw_body = response.read().decode("utf-8")
            payload = json.loads(raw_body)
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


def _parse_daily_mean_temperatures(payload: dict[str, Any]) -> dict[date, float]:
    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise WeatherFetchError("Section 'daily' absente de la réponse Open-Meteo.")

    times = daily.get("time")
    temps = daily.get("temperature_2m_mean")
    if (
        not isinstance(times, list)
        or not isinstance(temps, list)
        or len(times) != len(temps)
    ):
        raise WeatherFetchError("Données journalières Open-Meteo invalides.")

    parsed: dict[date, float] = {}
    for day_str, temp_val in zip(times, temps):
        if temp_val is None:
            continue
        try:
            day = date.fromisoformat(str(day_str))
            parsed[day] = float(temp_val)
        except (TypeError, ValueError) as exc:
            raise WeatherFetchError(f"Entrée météo invalide ({day_str}: {temp_val}).") from exc
    return parsed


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

    cache_key = (
        f"weather:douai:{DOUAI_LATITUDE}:{DOUAI_LONGITUDE}:"
        f"{start_date.isoformat()}:{effective_end.isoformat()}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return dict(cached)

    archive_payload = _request_json(
        ARCHIVE_API_URL,
        {
            "latitude": DOUAI_LATITUDE,
            "longitude": DOUAI_LONGITUDE,
            "start_date": start_date.isoformat(),
            "end_date": effective_end.isoformat(),
            "daily": "temperature_2m_mean",
            "timezone": DOUAI_TIMEZONE,
        },
    )
    temperatures = _parse_daily_mean_temperatures(archive_payload)

    is_recent = effective_end >= (reference_today - timedelta(days=RECENT_WINDOW_DAYS))
    if is_recent:
        try:
            recent_payload = _request_json(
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
            recent_temperatures = _parse_daily_mean_temperatures(recent_payload)
            for day, temp_val in recent_temperatures.items():
                if start_date <= day <= effective_end and day not in temperatures:
                    temperatures[day] = temp_val
        except WeatherFetchError:
            # Le complément récent est optionnel : on conserve les données d'archive déjà reçues.
            pass

    ttl = RECENT_CACHE_TTL_SECONDS if is_recent else HISTORICAL_CACHE_TTL_SECONDS
    cache.set(cache_key, dict(temperatures), timeout=ttl)
    return dict(temperatures)
