from django.test import TestCase, Client
from django.urls import reverse
import json
import re
from .models import PelletType, Consomation
from .services import (
    CALENDAR_SLOTS,
    build_seasonal_consumption_data,
    get_heating_season,
    get_seasonal_consumption_dashboard_data,
)
from .views import StockView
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


class DashboardViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet Dashboard",
            quantite_initiale=300,
        )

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
        self.assertContains(response, 'setDatasetVisibility')


