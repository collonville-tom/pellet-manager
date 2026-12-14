import json
import urllib.error
from datetime import date
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase

from pellet_mgmt_app.services.weather import (
    WeatherFetchError,
    fetch_douai_daily_mean_temperatures,
)


class WeatherClientTest(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def _mock_urlopen_response(self, payload_dict):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(payload_dict).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False
        return mock_resp

    @patch("pellet_mgmt_app.services.weather.urllib.request.urlopen")
    def test_fetch_archive_and_memory_cache_reuse(self, mock_urlopen):
        """Vérifie le parsing Open-Meteo archive et la réutilisation du cache mémoire."""
        archive_payload = {
            "daily": {
                "time": ["2024-11-01", "2024-11-02", "2024-11-03"],
                "temperature_2m_mean": [9.5, None, 10.2],
            }
        }
        mock_urlopen.return_value = self._mock_urlopen_response(archive_payload)

        first = fetch_douai_daily_mean_temperatures(
            date(2024, 11, 1), date(2024, 11, 3), today=date(2025, 6, 1)
        )
        second = fetch_douai_daily_mean_temperatures(
            date(2024, 11, 1), date(2024, 11, 3), today=date(2025, 6, 1)
        )

        self.assertEqual(first, {date(2024, 11, 1): 9.5, date(2024, 11, 3): 10.2})
        self.assertEqual(second, first)
        self.assertEqual(mock_urlopen.call_count, 1)

    @patch("pellet_mgmt_app.services.weather.urllib.request.urlopen")
    def test_fetch_complements_recent_days_from_forecast_endpoint(self, mock_urlopen):
        """Vérifie le complément récent (past_days=7) lorsque la plage inclut les 7 derniers jours."""
        archive_payload = {
            "daily": {
                "time": ["2025-12-01", "2025-12-02"],
                "temperature_2m_mean": [4.0, None],
            }
        }
        forecast_payload = {
            "daily": {
                "time": ["2025-12-01", "2025-12-02", "2025-12-05"],
                "temperature_2m_mean": [99.0, 5.5, 6.2],
            }
        }
        mock_urlopen.side_effect = [
            self._mock_urlopen_response(archive_payload),
            self._mock_urlopen_response(forecast_payload),
        ]

        temps = fetch_douai_daily_mean_temperatures(
            date(2025, 12, 1), date(2025, 12, 7), today=date(2025, 12, 7)
        )
        self.assertEqual(
            temps,
            {
                date(2025, 12, 1): 4.0,
                date(2025, 12, 2): 5.5,
                date(2025, 12, 5): 6.2,
            },
        )
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch("pellet_mgmt_app.services.weather.urllib.request.urlopen")
    def test_fetch_raises_weather_fetch_error_without_caching_failure(self, mock_urlopen):
        """Vérifie la levée de WeatherFetchError sur erreur réseau/JSON sans mise en cache."""
        mock_urlopen.side_effect = urllib.error.URLError("timeout")
        with self.assertRaises(WeatherFetchError):
            fetch_douai_daily_mean_temperatures(
                date(2024, 11, 1), date(2024, 11, 5), today=date(2025, 6, 1)
            )

        mock_urlopen.side_effect = None
        mock_urlopen.return_value = self._mock_urlopen_response(
            {"daily": {"time": ["2024-11-01"], "temperature_2m_mean": [8.1]}}
        )
        recovered = fetch_douai_daily_mean_temperatures(
            date(2024, 11, 1), date(2024, 11, 5), today=date(2025, 6, 1)
        )
        self.assertEqual(recovered, {date(2024, 11, 1): 8.1})

        cache.clear()
        mock_urlopen.return_value = self._mock_urlopen_response({"unexpected": True})
        with self.assertRaises(WeatherFetchError):
            fetch_douai_daily_mean_temperatures(
                date(2024, 11, 1), date(2024, 11, 5), today=date(2025, 6, 1)
            )

    @patch("pellet_mgmt_app.services.weather.urllib.request.urlopen")
    def test_fetch_recent_forecast_failure_keeps_archive_data(self, mock_urlopen):
        """Vérifie qu'un échec du complément récent forecast conserve les données d'archive."""
        archive_payload = {
            "daily": {
                "time": ["2025-12-01", "2025-12-02"],
                "temperature_2m_mean": [4.5, 5.2],
            }
        }
        mock_urlopen.side_effect = [
            self._mock_urlopen_response(archive_payload),
            urllib.error.URLError("forecast down"),
        ]

        temps = fetch_douai_daily_mean_temperatures(
            date(2025, 12, 1), date(2025, 12, 7), today=date(2025, 12, 7)
        )
        self.assertEqual(temps, {date(2025, 12, 1): 4.5, date(2025, 12, 2): 5.2})
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch("pellet_mgmt_app.services.weather.urllib.request.urlopen")
    def test_fetch_future_or_inverted_range_returns_empty_without_http_call(self, mock_urlopen):
        """Vérifie le court-circuit sans appel réseau lorsque start_date > effective_end."""
        temps = fetch_douai_daily_mean_temperatures(
            date(2026, 1, 10), date(2026, 1, 20), today=date(2025, 12, 1)
        )
        self.assertEqual(temps, {})
        mock_urlopen.assert_not_called()
