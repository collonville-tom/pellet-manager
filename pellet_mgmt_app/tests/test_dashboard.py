import json
import re
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import Client, TestCase
from django.urls import reverse

from pellet_mgmt_app.models import Consomation, PelletType
from pellet_mgmt_app.services.calendar import (
    CALENDAR_SLOTS,
    get_heating_season,
    resolve_season_slot_date,
)
from pellet_mgmt_app.services.dashboard import (
    build_seasonal_consumption_data,
    get_seasonal_consumption_dashboard_data,
)
from pellet_mgmt_app.services.weather import WeatherFetchError


class SeasonalConsumptionServiceTest(TestCase):
    def setUp(self):
        self.pellet_type = PelletType.objects.create(
            name="Pellet Saisons",
            quantite_initiale=500,
        )
        weather_patcher = patch(
            "pellet_mgmt_app.services.dashboard.fetch_douai_daily_mean_temperatures",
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

    def test_resolve_season_slot_date_handles_leap_and_non_leap_years(self):
        """Vérifie la résolution des dates de saison y compris le 29 février."""
        self.assertEqual(resolve_season_slot_date(2023, 2024, 11, 15), date(2023, 11, 15))
        self.assertEqual(resolve_season_slot_date(2023, 2024, 2, 29), date(2024, 2, 29))
        self.assertIsNone(resolve_season_slot_date(2024, 2025, 2, 29))
        self.assertEqual(resolve_season_slot_date(2024, 2025, 3, 1), date(2025, 3, 1))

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
        for offset in range(7):
            Consomation.objects.create(
                type=self.pellet_type,
                date=date(2024, 8, 26) + timedelta(days=offset),
                isPerte=False,
            )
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

        sept_1_idx = CALENDAR_SLOTS.index((9, 1))
        self.assertEqual(datasets_by_label["2024-2025"]["data"][sept_1_idx], 1.0)
        self.assertEqual(datasets_by_label["2023-2024"]["total_bags"], 6)
        self.assertEqual(datasets_by_label["2024-2025"]["total_bags"], 5)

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

        result = get_seasonal_consumption_dashboard_data(today=date(2025, 3, 1))
        datasets_by_label = {d["label"]: d for d in result["datasets"]}

        feb_29_idx = CALENDAR_SLOTS.index((2, 29))
        mar_1_idx = CALENDAR_SLOTS.index((3, 1))
        mar_2_idx = CALENDAR_SLOTS.index((3, 2))

        self.assertEqual(len(result["labels"]), 366)
        self.assertEqual(datasets_by_label["2023-2024"]["data"][feb_29_idx], 0.14)
        self.assertEqual(datasets_by_label["2023-2024"]["data"][mar_1_idx], 0.14)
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
            date(2024, 2, 23): 2.0,
            date(2024, 2, 24): 3.0,
            date(2024, 2, 25): 4.0,
            date(2024, 2, 26): 5.0,
            date(2024, 2, 27): 6.0,
            date(2024, 2, 28): 7.0,
            date(2024, 2, 29): 8.0,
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

        self.assertEqual(weather_by_label["2023-2024"]["data"][feb_29_idx], 5.0)
        self.assertIsNone(weather_by_label["2023-2024"]["data"][oct_1_idx])
        self.assertIsNone(weather_by_label["2024-2025"]["data"][feb_29_idx])
        self.assertEqual(weather_by_label["2024-2025"]["data"][mar_1_idx], 10.5)
        self.assertIsNone(weather_by_label["2024-2025"]["data"][mar_2_idx])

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


class DashboardViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet Dashboard",
            quantite_initiale=300,
        )
        weather_patcher = patch(
            "pellet_mgmt_app.services.dashboard.fetch_douai_daily_mean_temperatures",
            return_value={
                date(2024, 11, 1): 10.4,
                date(2025, 11, 1): 8.2,
            },
        )
        self.mock_weather = weather_patcher.start()
        self.addCleanup(weather_patcher.stop)

    def test_dashboard_url_resolution(self):
        """Vérifie que l'URL nommée dashboard pointe vers /pellet_mgmt_app/dashboard/."""
        self.assertEqual(reverse("dashboard"), "/pellet_mgmt_app/dashboard/")

    def test_dashboard_empty_state_without_normal_consumption(self):
        """Vérifie l'affichage de l'état vide (base vide ou uniquement pertes)."""
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aucune donn")
        self.assertNotContains(response, 'id="seasonal-consumption-data"')

        Consomation.objects.create(
            type=self.pellet_type,
            date=date(2025, 11, 1),
            isPerte=True,
        )
        response_losses = self.client.get(reverse("dashboard"))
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

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="seasonalConsumptionChart"')
        self.assertContains(response, "2024-2025")
        self.assertContains(response, "2025-2026")

        html = response.content.decode("utf-8")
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
        for route_name in ("stock", "historique", "dashboard"):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'href="/pellet_mgmt_app/dashboard/"')
            self.assertContains(response, "Tableau de bord")

    def test_dashboard_rejects_post_with_405(self):
        """Vérifie que la vue dashboard rejette les requêtes POST avec un statut 405."""
        initial_count = Consomation.objects.count()
        response = self.client.post(reverse("dashboard"), {})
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

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")

        self.assertContains(response, 'class="form-check-input season-toggle"')
        self.assertContains(response, 'data-season-index="0"')
        self.assertContains(response, 'data-season-index="1"')
        self.assertContains(response, 'aria-label="Afficher la saison 2024-2025"')
        self.assertContains(response, 'aria-label="Afficher la saison 2025-2026"')
        toggles = re.findall(r'<input[^>]*class="form-check-input season-toggle"[^>]*>', html, re.DOTALL)
        self.assertEqual(len(toggles), 2)
        for toggle_tag in toggles:
            self.assertIn("checked", toggle_tag)

        self.assertContains(response, "pellet_mgmt_app/js/dashboard.js")
        js_path = finders.find("pellet_mgmt_app/js/dashboard.js")
        self.assertIsNotNone(js_path)
        with open(js_path, encoding="utf-8") as js_file:
            js_source = js_file.read()
        self.assertIn("smoothCenteredSeries", js_source)
        self.assertIn("cubicInterpolationMode: 'monotone'", js_source)
        self.assertIn("tension: 0.4", js_source)
        self.assertIn("setSeasonVisibility", js_source)
        self.assertIn("setDatasetVisibility", js_source)
        self.assertIn("createSeasonalChart", js_source)

    def test_dashboard_renders_weather_chart_and_season_avg_temperature(self):
        """Vérifie l'affichage du second graphique météo, des weather_datasets JSON et de la moyenne °C."""
        Consomation.objects.create(
            type=self.pellet_type, date=date(2024, 11, 1), isPerte=False
        )
        Consomation.objects.create(
            type=self.pellet_type, date=date(2025, 11, 1), isPerte=False
        )

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="seasonalWeatherChart"')
        self.assertContains(response, "Temp&eacute;rature moyenne (&deg;C)")
        self.assertContains(response, "10,4 &deg;C")
        self.assertContains(response, "8,2 &deg;C")

        html = response.content.decode("utf-8")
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

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="seasonalConsumptionChart"')
        self.assertNotContains(response, 'id="seasonalWeatherChart"')
        self.assertContains(response, "temporairement indisponibles")
        self.assertContains(response, "&mdash;")

    def test_dashboard_empty_state_does_not_call_weather_service(self):
        """Vérifie qu'aucun appel météo n'est effectué sur le tableau de bord vide."""
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.mock_weather.assert_not_called()

    def test_dashboard_payload_contract_colors_and_summary_table_structure(self):
        """Vérifie le contrat complet du payload, la synchronisation des couleurs et le tableau de synthèse."""
        Consomation.objects.create(type=self.pellet_type, date=date(2024, 11, 1), isPerte=False)
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)

        result = get_seasonal_consumption_dashboard_data(
            today=date(2025, 12, 1),
            weather_fetcher=lambda start, end: {
                date(2024, 11, 1): 10.4,
                date(2025, 11, 1): 8.2,
            },
        )
        self.assertEqual(
            set(result.keys()),
            {"labels", "datasets", "weather_datasets", "seasons_summary", "has_data", "weather_available"},
        )
        self.assertEqual(
            [(d["label"], d["color"]) for d in result["datasets"]],
            [(w["label"], w["color"]) for w in result["weather_datasets"]],
        )
        self.assertEqual(
            [(d["label"], d["color"]) for d in result["datasets"]],
            [(s["label"], s["color"]) for s in result["seasons_summary"]],
        )

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Synth&egrave;se par saison de chauffe")
        self.assertContains(response, "<th>Afficher</th>", html=True)
        self.assertContains(response, "<th>Saison de chauffe</th>", html=True)
        self.assertContains(response, "Total consomm&eacute; (sacs)")
        for season in result["seasons_summary"]:
            self.assertContains(response, f'background-color: {season["color"]};')
