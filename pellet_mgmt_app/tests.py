from django.core.cache import cache
from django.db import connection
from django.test import TestCase, Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
import json
import re
import urllib.error
from unittest.mock import MagicMock, patch
from .forms import (
    HISTORIQUE_DEFAULT_PAGE_SIZE,
    HISTORIQUE_PAGE_SIZE_CHOICES,
    HistoriquePaginationForm,
)
from .models import PelletType, Consomation
from .services import (
    CALENDAR_SLOTS,
    build_seasonal_consumption_data,
    get_heating_season,
    get_paginated_consommations,
    get_seasonal_consumption_dashboard_data,
)
from .views import StockView
from .weather import WeatherFetchError, fetch_douai_daily_mean_temperatures
from datetime import date, timedelta

class PelletModelTest(TestCase):
    def setUp(self):
        self.pellet_type = PelletType.objects.create(
            name="Pellet Premium",
            date_achat=date.today(),
            prix_unite=5.50,
            poid_sac=15,
            quantite_initiale=100
        )

    def test_pellet_type_creation(self):
        """Vérifie la création d'un type de pellet avec les bonnes valeurs."""
        self.assertEqual(self.pellet_type.name, "Pellet Premium")
        self.assertEqual(float(self.pellet_type.prix_unite), 5.50)
        self.assertEqual(self.pellet_type.quantite_initiale, 100)

    def test_consommation_creation(self):
        """Vérifie la création d'une consommation liée à un type de pellet."""
        consomation = Consomation.objects.create(
            type=self.pellet_type,
            date=date.today(),
            isPerte=False
        )
        self.assertEqual(consomation.type.name, "Pellet Premium")
        self.assertFalse(consomation.isPerte)

class StockLogicTest(TestCase):
    def setUp(self):
        self.pellet_type = PelletType.objects.create(
            name="Test Stock",
            quantite_initiale=10
        )
        # 2 consommations normales
        Consomation.objects.create(type=self.pellet_type, isPerte=False)
        Consomation.objects.create(type=self.pellet_type, isPerte=False)
        # 1 perte
        Consomation.objects.create(type=self.pellet_type, isPerte=True)

    def test_stock_calculation(self):
        """Vérifie que la logique de calcul du stock dans StockView est correcte."""
        stock_view = StockView(self.pellet_type)
        stock_view.update_stat()
        
        self.assertEqual(stock_view.quantite_consomme, 2)
        self.assertEqual(stock_view.perte, 1)
        self.assertEqual(stock_view.quantite_restante, 7) # 10 - 2 - 1

class ViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet View Test",
            quantite_initiale=50
        )

    def test_stock_page_status_code(self):
        """Vérifie que la page de stock est accessible."""
        response = self.client.get(reverse('stock'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pellet View Test")

    def test_historique_page_status_code(self):
        """Vérifie que la page d'historique est accessible."""
        response = self.client.get(reverse('historique'))
        self.assertEqual(response.status_code, 200)

    def test_add_pellet_type_post(self):
        """Vérifie l'ajout d'un type de pellet via POST."""
        data = {
            'nom': 'Nouveau Pellet',
            'prix': '6.00',
            'stock': '20',
            'poid': '15',
            'date': '2023-10-27'
        }
        response = self.client.post(reverse('stock'), data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(PelletType.objects.filter(name='Nouveau Pellet').exists())

    def test_add_consommation_post(self):
        """Vérifie l'ajout d'une consommation via POST."""
        data = {
            'type': self.pellet_type.id,
            'date': '2023-10-27',
            'isPerte': '' # False par défaut ou vide
        }
        response = self.client.post(reverse('historique'), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Consomation.objects.filter(type=self.pellet_type).count(), 1)


class SeasonalConsumptionServiceTest(TestCase):
    def setUp(self):
        self.pellet_type = PelletType.objects.create(
            name="Pellet Saisons",
            quantite_initiale=500,
        )
        weather_patcher = patch(
            "pellet_mgmt_app.services.fetch_douai_daily_mean_temperatures",
            return_value={},
        )
        self.mock_weather = weather_patcher.start()
        self.addCleanup(weather_patcher.stop)

    def test_heating_season_boundaries(self):
        """Vérifie le rattachement d'une date à sa saison de chauffe (01/09 -> 31/08)."""
        self.assertEqual(get_heating_season(date(2024, 11, 15)), (2024, 2025))
        self.assertEqual(get_heating_season(date(2025, 2, 10)), (2024, 2025))
        self.assertEqual(get_heating_season(date(2025, 8, 31)), (2024, 2025))
        self.assertEqual(get_heating_season(date(2025, 9, 1)), (2025, 2026))

    def test_empty_or_losses_only_returns_no_data(self):
        """Vérifie l'état vide sans consommation normale (base vide ou uniquement pertes)."""
        empty_result = get_seasonal_consumption_dashboard_data(today=date(2025, 12, 1))
        self.assertFalse(empty_result["has_data"])
        self.assertEqual(empty_result["datasets"], [])
        self.assertEqual(empty_result["seasons_summary"], [])

        Consomation.objects.create(
            type=self.pellet_type,
            date=date(2025, 11, 10),
            isPerte=True,
        )
        losses_only_result = get_seasonal_consumption_dashboard_data(
            today=date(2025, 12, 1)
        )
        self.assertFalse(losses_only_result["has_data"])
        self.assertEqual(losses_only_result["datasets"], [])

    def test_excludes_losses_from_rolling_average_and_totals(self):
        """Vérifie l'exclusion des pertes dans la courbe lissée et le total saison."""
        start_day = date(2025, 11, 1)
        for offset in range(7):
            Consomation.objects.create(
                type=self.pellet_type,
                date=start_day + timedelta(days=offset),
                isPerte=False,
            )
        for offset in range(3):
            Consomation.objects.create(
                type=self.pellet_type,
                date=start_day + timedelta(days=offset),
                isPerte=True,
            )

        result = get_seasonal_consumption_dashboard_data(today=date(2025, 11, 15))
        self.assertTrue(result["has_data"])
        self.assertEqual(len(result["datasets"]), 1)
        dataset = result["datasets"][0]
        self.assertEqual(dataset["label"], "2025-2026")
        self.assertEqual(dataset["total_bags"], 7)

        nov_7_idx = CALENDAR_SLOTS.index((11, 7))
        self.assertEqual(dataset["data"][nov_7_idx], 1.0)

    def test_rolling_average_exact_values_and_season_boundary_continuity(self):
        """Vérifie le calcul exact de la moyenne glissante sur 7 jours et la continuité fin août -> 1er sept."""
        # 7 sacs consécutifs du 26 août au 1er septembre 2024
        for offset in range(7):
            Consomation.objects.create(
                type=self.pellet_type,
                date=date(2024, 8, 26) + timedelta(days=offset),
                isPerte=False,
            )
        # 4 sacs sur la semaine se terminant le 10 janvier 2025
        for day_num in (4, 6, 8, 10):
            Consomation.objects.create(
                type=self.pellet_type,
                date=date(2025, 1, day_num),
                isPerte=False,
            )

        result = get_seasonal_consumption_dashboard_data(today=date(2025, 8, 31))
        datasets_by_label = {d["label"]: d for d in result["datasets"]}
        self.assertIn("2023-2024", datasets_by_label)
        self.assertIn("2024-2025", datasets_by_label)

        # Continuité sur le 1er septembre 2024 (fenêtre 26/08..01/09 = 7 sacs -> 1.0)
        sept_1_idx = CALENDAR_SLOTS.index((9, 1))
        self.assertEqual(datasets_by_label["2024-2025"]["data"][sept_1_idx], 1.0)
        # Totaux strictement par saison : 6 en août 2024 (2023-2024), 5 en 2024-2025
        self.assertEqual(datasets_by_label["2023-2024"]["total_bags"], 6)
        self.assertEqual(datasets_by_label["2024-2025"]["total_bags"], 5)

        # 4 sacs sur 7 jours au 10 janvier 2025 -> round(4/7, 2) = 0.57
        jan_10_idx = CALENDAR_SLOTS.index((1, 10))
        self.assertEqual(datasets_by_label["2024-2025"]["data"][jan_10_idx], 0.57)

    def test_leap_year_alignment_and_current_season_truncation(self):
        """Vérifie l'alignement du 29 février / 1er mars et la troncature à today."""
        Consomation.objects.create(
            type=self.pellet_type, date=date(2024, 2, 29), isPerte=False
        )
        Consomation.objects.create(
            type=self.pellet_type, date=date(2025, 3, 1), isPerte=False
        )

        # today = 1er mars 2025 : saison 2024-2025 tronquée après le 01/03
        result = get_seasonal_consumption_dashboard_data(today=date(2025, 3, 1))
        datasets_by_label = {d["label"]: d for d in result["datasets"]}

        feb_29_idx = CALENDAR_SLOTS.index((2, 29))
        mar_1_idx = CALENDAR_SLOTS.index((3, 1))
        mar_2_idx = CALENDAR_SLOTS.index((3, 2))

        self.assertEqual(len(result["labels"]), 366)
        # 2023-2024 (bissextile) a une valeur au 29/02 et au 01/03
        self.assertEqual(datasets_by_label["2023-2024"]["data"][feb_29_idx], 0.14)
        self.assertEqual(datasets_by_label["2023-2024"]["data"][mar_1_idx], 0.14)
        # 2024-2025 (non bissextile) a None au 29/02, valeur au 01/03, None après today
        self.assertIsNone(datasets_by_label["2024-2025"]["data"][feb_29_idx])
        self.assertEqual(datasets_by_label["2024-2025"]["data"][mar_1_idx], 0.14)
        self.assertIsNone(datasets_by_label["2024-2025"]["data"][mar_2_idx])

    def test_build_seasonal_consumption_data_orders_seasons_chronologically(self):
        """Vérifie le tri chronologique des saisons."""
        result = build_seasonal_consumption_data(
            {
                date(2025, 10, 1): 2,
                date(2023, 10, 1): 1,
                date(2024, 10, 1): 3,
            },
            today=date(2025, 12, 1),
        )
        labels = [d["label"] for d in result["datasets"]]
        self.assertEqual(labels, ["2023-2024", "2024-2025", "2025-2026"])

    def test_weather_rolling_average_season_avg_and_leap_alignment(self):
        """Vérifie la moyenne glissante 7j météo, la moyenne par saison, le 29/02 et la troncature."""
        Consomation.objects.create(
            type=self.pellet_type, date=date(2024, 2, 29), isPerte=False
        )
        Consomation.objects.create(
            type=self.pellet_type, date=date(2025, 3, 1), isPerte=False
        )

        sample_temps = {
            # 7 jours consécutifs finissant le 2024-02-29 : 2..8 °C -> moyenne = 5.0 °C
            date(2024, 2, 23): 2.0,
            date(2024, 2, 24): 3.0,
            date(2024, 2, 25): 4.0,
            date(2024, 2, 26): 5.0,
            date(2024, 2, 27): 6.0,
            date(2024, 2, 28): 7.0,
            date(2024, 2, 29): 8.0,
            # Saison 2024-2025 : fenêtre incomplète (2 jours mesurés -> moyenne 10.5 °C)
            date(2025, 2, 28): 10.0,
            date(2025, 3, 1): 11.0,
        }

        result = get_seasonal_consumption_dashboard_data(
            today=date(2025, 3, 1),
            weather_fetcher=lambda start, end: sample_temps,
        )
        self.assertTrue(result["weather_available"])
        weather_by_label = {d["label"]: d for d in result["weather_datasets"]}
        summary_by_label = {s["label"]: s for s in result["seasons_summary"]}

        feb_29_idx = CALENDAR_SLOTS.index((2, 29))
        mar_1_idx = CALENDAR_SLOTS.index((3, 1))
        mar_2_idx = CALENDAR_SLOTS.index((3, 2))
        oct_1_idx = CALENDAR_SLOTS.index((10, 1))

        # Fenêtre complète de 7 jours au 29/02/2024 -> 5.0 °C
        self.assertEqual(weather_by_label["2023-2024"]["data"][feb_29_idx], 5.0)
        # Fenêtre vide au 01/10/2023 -> None
        self.assertIsNone(weather_by_label["2023-2024"]["data"][oct_1_idx])
        # Saison non bissextile : 29/02 = None, 01/03 = moyenne des 2 mesures (10.5 °C), 02/03 (après today) = None
        self.assertIsNone(weather_by_label["2024-2025"]["data"][feb_29_idx])
        self.assertEqual(weather_by_label["2024-2025"]["data"][mar_1_idx], 10.5)
        self.assertIsNone(weather_by_label["2024-2025"]["data"][mar_2_idx])

        # Moyennes globales par saison arrondies au dixième
        self.assertEqual(summary_by_label["2023-2024"]["avg_temp"], 5.0)
        self.assertEqual(summary_by_label["2024-2025"]["avg_temp"], 10.5)

    def test_weather_not_called_when_dashboard_empty(self):
        """Vérifie qu'aucun appel météo n'est déclenché sans consommation normale."""
        called = False

        def tracking_fetcher(start, end):
            nonlocal called
            called = True
            return {}

        result = get_seasonal_consumption_dashboard_data(
            today=date(2025, 12, 1),
            weather_fetcher=tracking_fetcher,
        )
        self.assertFalse(result["has_data"])
        self.assertFalse(result["weather_available"])
        self.assertFalse(called)

    def test_weather_fetch_error_degrades_gracefully(self):
        """Vérifie la dégradation gracieuse si le service météo échoue."""
        Consomation.objects.create(
            type=self.pellet_type, date=date(2025, 11, 1), isPerte=False
        )

        def failing_fetcher(start, end):
            raise WeatherFetchError("API indisponible")

        result = get_seasonal_consumption_dashboard_data(
            today=date(2025, 12, 1),
            weather_fetcher=failing_fetcher,
        )
        self.assertTrue(result["has_data"])
        self.assertFalse(result["weather_available"])
        self.assertEqual(result["weather_datasets"], [])
        self.assertEqual(len(result["datasets"]), 1)
        self.assertIsNone(result["seasons_summary"][0]["avg_temp"])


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

    @patch("pellet_mgmt_app.weather.urllib.request.urlopen")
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

    @patch("pellet_mgmt_app.weather.urllib.request.urlopen")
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
        # 2025-12-01 conserve la valeur archive (4.0), les dates manquantes sont complétées
        self.assertEqual(
            temps,
            {
                date(2025, 12, 1): 4.0,
                date(2025, 12, 2): 5.5,
                date(2025, 12, 5): 6.2,
            },
        )
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch("pellet_mgmt_app.weather.urllib.request.urlopen")
    def test_fetch_raises_weather_fetch_error_without_caching_failure(self, mock_urlopen):
        """Vérifie la levée de WeatherFetchError sur erreur réseau/JSON sans mise en cache."""
        mock_urlopen.side_effect = urllib.error.URLError("timeout")
        with self.assertRaises(WeatherFetchError):
            fetch_douai_daily_mean_temperatures(
                date(2024, 11, 1), date(2024, 11, 5), today=date(2025, 6, 1)
            )

        # Un appel ultérieur réessaye (l'erreur n'a pas été mise en cache)
        mock_urlopen.side_effect = None
        mock_urlopen.return_value = self._mock_urlopen_response(
            {"daily": {"time": ["2024-11-01"], "temperature_2m_mean": [8.1]}}
        )
        recovered = fetch_douai_daily_mean_temperatures(
            date(2024, 11, 1), date(2024, 11, 5), today=date(2025, 6, 1)
        )
        self.assertEqual(recovered, {date(2024, 11, 1): 8.1})

        # JSON malformé / schéma invalide
        cache.clear()
        mock_urlopen.return_value = self._mock_urlopen_response({"unexpected": True})
        with self.assertRaises(WeatherFetchError):
            fetch_douai_daily_mean_temperatures(
                date(2024, 11, 1), date(2024, 11, 5), today=date(2025, 6, 1)
            )


class DashboardViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet Dashboard",
            quantite_initiale=300,
        )
        weather_patcher = patch(
            "pellet_mgmt_app.services.fetch_douai_daily_mean_temperatures",
            return_value={
                date(2024, 11, 1): 10.4,
                date(2025, 11, 1): 8.2,
            },
        )
        self.mock_weather = weather_patcher.start()
        self.addCleanup(weather_patcher.stop)

    def test_dashboard_url_resolution(self):
        """Vérifie que l'URL nommée dashboard pointe vers /pellet_mgmt_app/dashboard/."""
        self.assertEqual(reverse('dashboard'), '/pellet_mgmt_app/dashboard/')

    def test_dashboard_empty_state_without_normal_consumption(self):
        """Vérifie l'affichage de l'état vide (base vide ou uniquement pertes)."""
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aucune donn")
        self.assertNotContains(response, 'id="seasonal-consumption-data"')

        Consomation.objects.create(
            type=self.pellet_type,
            date=date(2025, 11, 1),
            isPerte=True,
        )
        response_losses = self.client.get(reverse('dashboard'))
        self.assertEqual(response_losses.status_code, 200)
        self.assertContains(response_losses, "Aucune donn")
        self.assertNotContains(response_losses, 'id="seasonal-consumption-data"')

    def test_dashboard_renders_seasons_totals_and_json_excluding_losses(self):
        """Vérifie le rendu du graphique, des totaux par saison et l'exclusion des pertes."""
        for day_offset in range(3):
            Consomation.objects.create(
                type=self.pellet_type,
                date=date(2024, 11, 1) + timedelta(days=day_offset),
                isPerte=False,
            )
        for day_offset in range(2):
            Consomation.objects.create(
                type=self.pellet_type,
                date=date(2025, 11, 1) + timedelta(days=day_offset),
                isPerte=False,
            )
        Consomation.objects.create(
            type=self.pellet_type,
            date=date(2025, 11, 1),
            isPerte=True,
        )

        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="seasonalConsumptionChart"')
        self.assertContains(response, '2024-2025')
        self.assertContains(response, '2025-2026')

        html = response.content.decode('utf-8')
        match = re.search(
            r'<script id="seasonal-consumption-data" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        payload = json.loads(match.group(1))
        self.assertEqual(len(payload["labels"]), 366)
        totals = {d["label"]: d["total_bags"] for d in payload["datasets"]}
        self.assertEqual(totals, {"2024-2025": 3, "2025-2026": 2})

    def test_navigation_contains_dashboard_link(self):
        """Vérifie que le lien Tableau de bord apparaît dans la barre de navigation."""
        for route_name in ('stock', 'historique', 'dashboard'):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'href="/pellet_mgmt_app/dashboard/"')
            self.assertContains(response, 'Tableau de bord')

    def test_dashboard_rejects_post_with_405(self):
        """Vérifie que la vue dashboard rejette les requêtes POST avec un statut 405."""
        initial_count = Consomation.objects.count()
        response = self.client.post(reverse('dashboard'), {})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(Consomation.objects.count(), initial_count)

    def test_dashboard_renders_season_visibility_toggles_and_smoothing(self):
        """Vérifie les interrupteurs d'affichage par saison et la configuration de lissage graphique."""
        Consomation.objects.create(
            type=self.pellet_type,
            date=date(2024, 11, 1),
            isPerte=False,
        )
        Consomation.objects.create(
            type=self.pellet_type,
            date=date(2025, 11, 1),
            isPerte=False,
        )

        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode('utf-8')

        # Interrupteurs par saison cochés par défaut et indexés
        self.assertContains(response, 'class="form-check-input season-toggle"')
        self.assertContains(response, 'data-season-index="0"')
        self.assertContains(response, 'data-season-index="1"')
        self.assertContains(response, 'aria-label="Afficher la saison 2024-2025"')
        self.assertContains(response, 'aria-label="Afficher la saison 2025-2026"')
        toggles = re.findall(r'<input[^>]*class="form-check-input season-toggle"[^>]*>', html, re.DOTALL)
        self.assertEqual(len(toggles), 2)
        for toggle_tag in toggles:
            self.assertIn('checked', toggle_tag)

        # Lissage anti-escalier et synchronisation légende/switch
        self.assertContains(response, 'smoothCenteredSeries')
        self.assertContains(response, "cubicInterpolationMode: 'monotone'")
        self.assertContains(response, 'tension: 0.4')
        self.assertContains(response, 'setSeasonVisibility')
        self.assertContains(response, 'setDatasetVisibility')

    def test_dashboard_renders_weather_chart_and_season_avg_temperature(self):
        """Vérifie l'affichage du second graphique météo, des weather_datasets JSON et de la moyenne °C."""
        Consomation.objects.create(
            type=self.pellet_type, date=date(2024, 11, 1), isPerte=False
        )
        Consomation.objects.create(
            type=self.pellet_type, date=date(2025, 11, 1), isPerte=False
        )

        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="seasonalWeatherChart"')
        self.assertContains(response, 'Temp&eacute;rature moyenne (&deg;C)')
        self.assertContains(response, '10,4 &deg;C')
        self.assertContains(response, '8,2 &deg;C')

        html = response.content.decode('utf-8')
        match = re.search(
            r'<script id="seasonal-consumption-data" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        payload = json.loads(match.group(1))
        weather_labels = [d["label"] for d in payload["weather_datasets"]]
        self.assertEqual(weather_labels, ["2024-2025", "2025-2026"])

    def test_dashboard_weather_unavailable_degrades_gracefully(self):
        """Vérifie la dégradation gracieuse (HTTP 200 + alerte + tiret) si Open-Meteo échoue."""
        Consomation.objects.create(
            type=self.pellet_type, date=date(2025, 11, 1), isPerte=False
        )
        self.mock_weather.side_effect = WeatherFetchError("Service hors ligne")

        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="seasonalConsumptionChart"')
        self.assertNotContains(response, 'id="seasonalWeatherChart"')
        self.assertContains(response, 'temporairement indisponibles')
        self.assertContains(response, '&mdash;')

    def test_dashboard_empty_state_does_not_call_weather_service(self):
        """Vérifie qu'aucun appel météo n'est effectué sur le tableau de bord vide."""
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.mock_weather.assert_not_called()


class HistoriquePaginationFormTest(TestCase):
    def test_defaults_when_unbound_or_empty(self):
        """Vérifie les valeurs par défaut (page 1, taille 25) sans paramètres."""
        self.assertEqual(HISTORIQUE_PAGE_SIZE_CHOICES, (10, 25, 50, 100))
        self.assertEqual(HISTORIQUE_DEFAULT_PAGE_SIZE, 25)

        unbound = HistoriquePaginationForm()
        self.assertEqual(unbound.get_page_number(), 1)
        self.assertEqual(unbound.get_page_size(), 25)

        empty = HistoriquePaginationForm({})
        self.assertTrue(empty.is_valid())
        self.assertEqual(empty.get_page_number(), 1)
        self.assertEqual(empty.get_page_size(), 25)

    def test_accepts_every_allowed_page_size(self):
        """Vérifie la validation de chaque taille de page autorisée."""
        for size in (10, 25, 50, 100):
            form = HistoriquePaginationForm({"page": "3", "page_size": str(size)})
            self.assertTrue(form.is_valid())
            self.assertEqual(form.get_page_number(), 3)
            self.assertEqual(form.get_page_size(), size)

    def test_falls_back_to_default_for_invalid_page_size(self):
        """Vérifie le repli sur 25 pour toute taille invalide, négative ou hors liste."""
        for invalid_size in ("abc", "", "0", "-10", "15", "9999"):
            form = HistoriquePaginationForm({"page": "2", "page_size": invalid_size})
            self.assertEqual(form.get_page_size(), 25)
            self.assertEqual(form.get_page_number(), 2)

    def test_normalizes_invalid_or_non_positive_page_to_one(self):
        """Vérifie le repli en page 1 pour toute valeur non numérique ou <= 0."""
        for raw_page, expected in (("abc", 1), ("0", 1), ("-3", 1), ("  4  ", 4), ("   ", 1)):
            form = HistoriquePaginationForm({"page": raw_page, "page_size": "50"})
            self.assertEqual(form.get_page_number(), expected)
            self.assertEqual(form.get_page_size(), 50)


class HistoriquePaginationServiceTest(TestCase):
    def setUp(self):
        self.pellet_a = PelletType.objects.create(name="Pellet A", quantite_initiale=200)
        self.pellet_b = PelletType.objects.create(name="Pellet B", quantite_initiale=200)

    def test_executes_only_two_bounded_sql_queries_without_n_plus_one(self):
        """Vérifie que le service exécute exactement 2 requêtes SQL bornées (COUNT + JOIN/LIMIT/OFFSET)."""
        Consomation.objects.bulk_create(
            [
                Consomation(
                    type=self.pellet_a if i % 2 == 0 else self.pellet_b,
                    date=date(2025, 1, 1) + timedelta(days=i),
                    isPerte=(i % 5 == 0),
                )
                for i in range(35)
            ]
        )

        with CaptureQueriesContext(connection) as ctx:
            result = get_paginated_consommations(page=2, page_size=10)
            names = [item.type.name for item in result["page_obj"]]

        self.assertEqual(len(names), 10)
        self.assertEqual(len(ctx), 2)
        select_sql = ctx[1]["sql"].upper()
        self.assertIn("JOIN", select_sql)
        self.assertIn("LIMIT 10", select_sql)
        self.assertIn("OFFSET 10", select_sql)

    def test_deterministic_order_on_same_date_without_duplicates_or_gaps(self):
        """Vérifie l'ordre déterministe (-date, -id) entre pages sur une même date."""
        same_day = date(2025, 11, 15)
        created = [
            Consomation.objects.create(type=self.pellet_a, date=same_day, isPerte=False)
            for _ in range(15)
        ]
        expected_ids = [c.id for c in reversed(created)]

        page1 = get_paginated_consommations(page=1, page_size=10)["page_obj"]
        page2 = get_paginated_consommations(page=2, page_size=10)["page_obj"]

        page1_ids = [c.id for c in page1]
        page2_ids = [c.id for c in page2]

        self.assertEqual(len(page1_ids), 10)
        self.assertEqual(len(page2_ids), 5)
        self.assertEqual(set(page1_ids).intersection(page2_ids), set())
        self.assertEqual(page1_ids + page2_ids, expected_ids)

    def test_empty_history_returns_empty_page(self):
        """Vérifie le comportement sur un historique vide."""
        result = get_paginated_consommations(page=1, page_size=25)
        page_obj = result["page_obj"]

        self.assertEqual(page_obj.paginator.count, 0)
        self.assertEqual(page_obj.paginator.num_pages, 1)
        self.assertEqual(list(page_obj), [])
        self.assertEqual(result["page_size"], 25)

    def test_defensive_page_size_and_elided_range_on_large_history(self):
        """Vérifie le repli défensif de page_size et l'ellipse sur un grand nombre de pages."""
        Consomation.objects.bulk_create(
            [
                Consomation(type=self.pellet_a, date=date(2025, 1, 1) + timedelta(days=i))
                for i in range(150)
            ]
        )

        fallback_result = get_paginated_consommations(page=1, page_size=9999)
        self.assertEqual(fallback_result["page_size"], 25)
        self.assertEqual(len(fallback_result["page_obj"]), 25)

        elided_result = get_paginated_consommations(page=8, page_size=10)
        self.assertEqual(elided_result["page_obj"].number, 8)
        self.assertIn(elided_result["ellipsis"], elided_result["page_range"])
        self.assertIn(1, elided_result["page_range"])
        self.assertIn(15, elided_result["page_range"])
        self.assertIn(8, elided_result["page_range"])


class HistoriquePaginationViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet Pagination",
            quantite_initiale=300,
        )

    def _create_consommations(self, count, start_date=date(2025, 1, 1)):
        return [
            Consomation.objects.create(
                type=self.pellet_type,
                date=start_date + timedelta(days=i),
                isPerte=False,
            )
            for i in range(count)
        ]

    def test_default_pagination_returns_first_25_entries_ordered_desc(self):
        """Vérifie la pagination par défaut (25 entrées max, ordre chronologique inversé)."""
        created = self._create_consommations(30)
        response = self.client.get(reverse("historique"))

        self.assertEqual(response.status_code, 200)
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 1)
        self.assertEqual(page_obj.paginator.num_pages, 2)
        self.assertEqual(page_obj.paginator.count, 30)
        self.assertEqual(response.context["page_size"], 25)
        self.assertEqual(
            [c.id for c in page_obj],
            [c.id for c in reversed(created)][0:25],
        )

    def test_multi_page_navigation_with_custom_page_size(self):
        """Vérifie la navigation vers une page précise avec taille personnalisée."""
        created = self._create_consommations(35)
        response = self.client.get(reverse("historique"), {"page": 2, "page_size": 10})

        self.assertEqual(response.status_code, 200)
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 2)
        self.assertEqual(page_obj.paginator.num_pages, 4)
        self.assertEqual(response.context["page_size"], 10)
        self.assertEqual(
            [c.id for c in page_obj],
            [c.id for c in reversed(created)][10:20],
        )

    def test_invalid_or_non_positive_page_falls_back_to_first_page(self):
        """Vérifie le repli en page 1 pour ?page=abc, ?page=0 et ?page=-3."""
        self._create_consommations(30)
        for invalid_page in ("abc", "0", "-3"):
            response = self.client.get(reverse("historique"), {"page": invalid_page})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["page_obj"].number, 1)

    def test_out_of_bounds_page_falls_back_to_last_page(self):
        """Vérifie le repli sur la dernière page existante pour ?page=99."""
        self._create_consommations(30)
        response = self.client.get(reverse("historique"), {"page": 99})

        self.assertEqual(response.status_code, 200)
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 2)
        self.assertEqual(len(page_obj), 5)

    def test_invalid_or_disallowed_page_size_falls_back_to_25(self):
        """Vérifie le repli à 25 pour ?page_size=abc, -10 ou 9999."""
        self._create_consommations(40)
        for invalid_size in ("abc", "-10", "9999"):
            response = self.client.get(reverse("historique"), {"page_size": invalid_size})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["page_size"], 25)
            self.assertEqual(len(response.context["page_obj"]), 25)

    def test_post_returns_to_page_one_and_preserves_page_size(self):
        """Vérifie qu'un POST revient en page 1 en HTTP 200 tout en conservant page_size=50."""
        self._create_consommations(60)
        response = self.client.post(
            f"{reverse('historique')}?page=2&page_size=50",
            {
                "type": self.pellet_type.id,
                "date": "2026-01-15",
                "isPerte": "",
                "page_size": "50",
            },
        )

        self.assertEqual(response.status_code, 200)
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 1)
        self.assertEqual(response.context["page_size"], 50)
        self.assertEqual(page_obj.paginator.count, 61)
        self.assertEqual(len(page_obj), 50)
        self.assertEqual(page_obj[0].date, date(2026, 1, 15))

    def test_template_hides_navigation_on_empty_and_single_page(self):
        """Vérifie le masquage de la barre de navigation sur historique vide ou page unique."""
        empty_response = self.client.get(reverse("historique"))
        self.assertEqual(empty_response.status_code, 200)
        self.assertContains(empty_response, "0 entr&eacute;e")
        self.assertNotContains(empty_response, 'aria-label="Pagination de l\'historique"')

        self._create_consommations(12)
        single_page_response = self.client.get(reverse("historique"))
        self.assertEqual(single_page_response.status_code, 200)
        self.assertContains(single_page_response, "Page 1 sur 1")
        self.assertContains(single_page_response, "12 entr&eacute;es")
        self.assertContains(single_page_response, '<option value="25" selected>25</option>', html=True)
        self.assertNotContains(single_page_response, 'aria-label="Pagination de l\'historique"')

    def test_template_renders_selector_summary_and_navigation_preserving_page_size(self):
        """Vérifie le sélecteur (10/25/50/100), le champ caché POST et la propagation de page_size."""
        self._create_consommations(35)
        response = self.client.get(reverse("historique"), {"page": 2, "page_size": 10})
        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "Page 2 sur 4")
        self.assertContains(response, "35 entr&eacute;es")
        self.assertContains(response, '<input type="hidden" name="page_size" value="10">', html=True)
        for size in (10, 25, 50, 100):
            self.assertContains(response, f'value="{size}"')
        self.assertContains(response, '<option value="10" selected>10</option>', html=True)
        self.assertContains(response, 'aria-label="Pagination de l\'historique"')
        self.assertContains(response, 'href="?page=1&amp;page_size=10"')
        self.assertContains(response, 'href="?page=3&amp;page_size=10"')
        self.assertContains(response, "Pr&eacute;c&eacute;dent")
        self.assertContains(response, "Suivant")

    def test_template_renders_ellipsis_for_large_page_count(self):
        """Vérifie le rendu condensé avec ellipse sur un grand nombre de pages."""
        self._create_consommations(150)
        response = self.client.get(reverse("historique"), {"page": 8, "page_size": 10})
        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "Page 8 sur 15")
        self.assertContains(response, response.context["paginator_ellipsis"])
        self.assertContains(response, 'href="?page=1&amp;page_size=10"')
        self.assertContains(response, 'href="?page=15&amp;page_size=10"')
        self.assertNotContains(response, 'href="?page=4&amp;page_size=10"')






