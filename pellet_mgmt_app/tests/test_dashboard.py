import json
import re
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import Client, TestCase
from django.urls import reverse

from pellet_mgmt_app.forms import (
    DASHBOARD_ROLLING_WINDOW_DEFAULT,
    DASHBOARD_ROLLING_WINDOW_MAX,
    DASHBOARD_ROLLING_WINDOW_MIN,
    DashboardFilterForm,
)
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


class DashboardFilterFormTest(TestCase):
    def test_defaults_when_unbound_or_empty(self):
        """Vérifie les bornes [1..30] et la valeur par défaut 7 sans paramètre."""
        self.assertEqual(DASHBOARD_ROLLING_WINDOW_MIN, 1)
        self.assertEqual(DASHBOARD_ROLLING_WINDOW_MAX, 30)
        self.assertEqual(DASHBOARD_ROLLING_WINDOW_DEFAULT, 7)
        self.assertEqual(DashboardFilterForm().get_window_days(), 7)
        self.assertEqual(DashboardFilterForm({}).get_window_days(), 7)
        self.assertEqual(DashboardFilterForm({"window": ""}).get_window_days(), 7)

    def test_accepts_every_window_within_bounds(self):
        """Vérifie l'acceptation des bornes et valeurs valides de 1 à 30 jours."""
        for value in (1, 3, 7, 12, 30):
            form = DashboardFilterForm({"window": str(value)})
            self.assertTrue(form.is_valid())
            self.assertEqual(form.get_window_days(), value)
        self.assertEqual(DashboardFilterForm({"window": " 10 "}).get_window_days(), 10)

    def test_falls_back_to_default_for_invalid_or_out_of_bounds_values(self):
        """Vérifie le repli sur 7 jours pour toute valeur invalide ou hors [1..30]."""
        for raw_value in ("abc", "0", "-3", "31", "999", "3.5"):
            form = DashboardFilterForm({"window": raw_value})
            self.assertEqual(form.get_window_days(), 7)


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

    def test_configurable_window_bounds_and_august_continuity(self):
        """Vérifie le calcul exact pour window_days=1, 7 et 30 (dont continuité 3 août -> 1er sept.)."""
        daily_counts = {date(2024, 8, 3) + timedelta(days=offset): 1 for offset in range(30)}
        daily_counts[date(2024, 9, 1)] = 3
        sept_1_idx = CALENDAR_SLOTS.index((9, 1))

        res_1 = build_seasonal_consumption_data(daily_counts, today=date(2024, 9, 5), window_days=1)
        res_30 = build_seasonal_consumption_data(daily_counts, today=date(2024, 9, 5), window_days=30)
        res_bad = build_seasonal_consumption_data(daily_counts, today=date(2024, 9, 5), window_days=99)

        by_1 = {d["label"]: d for d in res_1["datasets"]}["2024-2025"]
        by_30 = {d["label"]: d for d in res_30["datasets"]}["2024-2025"]
        self.assertEqual(res_1["window_days"], 1)
        self.assertEqual(res_30["window_days"], 30)
        self.assertEqual(res_bad["window_days"], 7)
        self.assertEqual(by_1["data"][sept_1_idx], 3.0)
        self.assertEqual(by_30["data"][sept_1_idx], round(32 / 30, 2))
        self.assertEqual(len(by_30["preamble_counts"]), 29)

    def test_client_reconstruction_parity_with_leap_and_truncation(self):
        """Vérifie que preamble_counts + daily_counts reconstruit exactement dataset['data'] pour 1, 7 et 30 j."""
        daily_counts = {
            date(2023, 8, 5): 2,
            date(2024, 2, 28): 1,
            date(2024, 2, 29): 2,
            date(2025, 2, 28): 2,
            date(2025, 3, 1): 1,
        }
        for window in (1, 7, 30):
            result = build_seasonal_consumption_data(daily_counts, today=date(2025, 3, 1), window_days=window)
            for dataset in result["datasets"]:
                real_days = list(dataset["preamble_counts"])
                reconstructed = []
                for value in dataset["daily_counts"]:
                    if value is None:
                        reconstructed.append(None)
                        continue
                    real_days.append(value)
                    reconstructed.append(round(sum(real_days[-window:]) / window, 2))
                self.assertEqual(reconstructed, dataset["data"])

    def test_weather_remains_fixed_at_7_days_when_consumption_window_changes(self):
        """Vérifie que la fenêtre météo reste figée à 7 jours quelle que soit la fenêtre consommation."""
        daily_counts = {date(2024, 2, 29): 2}
        sample_temps = {date(2024, 2, 23) + timedelta(days=i): float(i + 2) for i in range(7)}
        feb_29_idx = CALENDAR_SLOTS.index((2, 29))

        for window in (1, 30):
            result = build_seasonal_consumption_data(
                daily_counts,
                today=date(2024, 3, 1),
                weather_fetcher=lambda start, end: sample_temps,
                window_days=window,
            )
            self.assertEqual(result["weather_datasets"][0]["data"][feb_29_idx], 5.0)

    def test_marks_only_current_heating_season_across_datasets_weather_and_summary(self):
        """Marque uniquement la saison de chauffe en cours avec is_current=True sur les 3 structures."""
        daily_counts = {date(2024, 11, 10): 1, date(2025, 11, 10): 2}
        result = build_seasonal_consumption_data(
            daily_counts,
            today=date(2026, 1, 15),
            weather_fetcher=lambda start, end: {date(2024, 11, 10): 9.0, date(2025, 11, 10): 7.5},
        )
        expected = [("2024-2025", False), ("2025-2026", True)]
        self.assertEqual([(d["label"], d["is_current"]) for d in result["datasets"]], expected)
        self.assertEqual([(w["label"], w["is_current"]) for w in result["weather_datasets"]], expected)
        self.assertEqual([(s["label"], s["is_current"]) for s in result["seasons_summary"]], expected)

    def test_marks_no_season_as_current_when_current_calendar_season_has_no_data(self):
        """Laisse is_current=False partout lorsque la saison calendaire en cours n'a pas encore de données."""
        daily_counts = {date(2024, 11, 10): 1, date(2025, 11, 10): 2}
        result = build_seasonal_consumption_data(
            daily_counts,
            today=date(2026, 9, 5),
            weather_fetcher=lambda start, end: {date(2024, 11, 10): 9.0, date(2025, 11, 10): 7.5},
        )
        expected = [("2024-2025", False), ("2025-2026", False)]
        self.assertEqual([(d["label"], d["is_current"]) for d in result["datasets"]], expected)
        self.assertEqual([(w["label"], w["is_current"]) for w in result["weather_datasets"]], expected)
        self.assertEqual([(s["label"], s["is_current"]) for s in result["seasons_summary"]], expected)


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
            {
                "labels",
                "datasets",
                "weather_datasets",
                "seasons_summary",
                "has_data",
                "weather_available",
                "window_days",
            },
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

    def _extract_chart_payload(self, response):
        html = response.content.decode("utf-8")
        match = re.search(
            r'<script id="seasonal-consumption-data" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_dashboard_renders_default_window_slider_and_js_symbols(self):
        """Vérifie le curseur 1..30 jours (défaut 7), le payload client et les fonctions JS dédiées."""
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="rollingWindowSlider"')
        self.assertContains(response, 'min="1"')
        self.assertContains(response, 'max="30"')
        self.assertContains(response, 'value="7"')
        self.assertContains(response, "7 jours")
        self.assertContains(response, "<noscript>")

        payload = self._extract_chart_payload(response)
        self.assertEqual(payload["window_days"], 7)
        self.assertEqual(payload["window_min"], 1)
        self.assertEqual(payload["window_max"], 30)
        self.assertEqual(len(payload["datasets"][0]["daily_counts"]), 366)
        self.assertEqual(len(payload["datasets"][0]["preamble_counts"]), 29)

        js_path = finders.find("pellet_mgmt_app/js/dashboard.js")
        with open(js_path, encoding="utf-8") as js_file:
            js_source = js_file.read()
        for symbol in ("computeRollingSeries", "resolveSmoothingHalfWindow", "updateConsumptionChartWindow", "bindWindowSlider"):
            self.assertIn(symbol, js_source)

    def test_dashboard_initializes_from_valid_window_query_param(self):
        """Vérifie l'initialisation via ?window=12 et ?window=30 sur le contexte, le curseur et le JSON."""
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)
        nov_1_idx = CALENDAR_SLOTS.index((11, 1))
        for window_val in (12, 30):
            response = self.client.get(reverse("dashboard"), {"window": str(window_val)})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["window_days"], window_val)
            self.assertContains(response, f'value="{window_val}"')
            self.assertContains(response, f"{window_val} jours")
            payload = self._extract_chart_payload(response)
            self.assertEqual(payload["window_days"], window_val)
            self.assertEqual(payload["datasets"][0]["data"][nov_1_idx], round(1 / window_val, 2))

    def test_dashboard_invalid_window_query_params_fall_back_to_default(self):
        """Vérifie le repli gracieux sur 7 jours en HTTP 200 pour ?window= invalide ou hors bornes."""
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)
        for invalid in ("abc", "0", "-2", "31", "60"):
            response = self.client.get(reverse("dashboard"), {"window": invalid})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["window_days"], 7)
            self.assertEqual(self._extract_chart_payload(response)["window_days"], 7)

    def test_dashboard_empty_state_hides_window_slider(self):
        """Vérifie que le curseur n'est pas affiché sur un tableau de bord vide."""
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="rollingWindowSlider"')

    @patch("pellet_mgmt_app.services.dashboard.timezone.localdate", return_value=date(2026, 1, 15))
    def test_dashboard_highlights_current_season_badge_payload_and_solid_line_js(self, _mock_today):
        """Vérifie is_current dans le JSON, le badge En cours unique et le style traits pleins JS."""
        Consomation.objects.create(type=self.pellet_type, date=date(2024, 11, 1), isPerte=False)
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        payload = self._extract_chart_payload(response)
        expected = [("2024-2025", False), ("2025-2026", True)]
        self.assertEqual([(d["label"], d["is_current"]) for d in payload["datasets"]], expected)
        self.assertEqual([(w["label"], w["is_current"]) for w in payload["weather_datasets"]], expected)
        self.assertContains(response, "<strong>2025-2026</strong>", html=True)
        self.assertNotContains(response, "<strong>2024-2025</strong>", html=True)
        self.assertContains(response, '<span class="badge text-bg-dark ms-2">En cours</span>', count=1, html=True)

        js_path = finders.find("pellet_mgmt_app/js/dashboard.js")
        with open(js_path, encoding="utf-8") as js_file:
            js_source = js_file.read()
        for symbol in ("hexToRgba", "resolveSeriesStyle", "PAST_SEASON_ALPHA", "CURRENT_SEASON_WIDTH", "PAST_SEASON_WIDTH", "order: style.order"):
            self.assertIn(symbol, js_source)
        self.assertNotIn("borderDash", js_source)

    @patch("pellet_mgmt_app.services.dashboard.timezone.localdate", return_value=date(2026, 9, 5))
    def test_dashboard_hides_current_badge_when_current_season_is_empty(self, _mock_today):
        """Vérifie l'absence du badge En cours et is_current=False si la saison courante est vide."""
        Consomation.objects.create(type=self.pellet_type, date=date(2024, 11, 1), isPerte=False)
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        payload = self._extract_chart_payload(response)
        self.assertTrue(all(not d["is_current"] for d in payload["datasets"]))
        self.assertTrue(all(not w["is_current"] for w in payload["weather_datasets"]))
        self.assertNotContains(response, "En cours")
