from datetime import date, timedelta

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from pellet_mgmt_app.forms import (
    HISTORIQUE_DEFAULT_PAGE_SIZE,
    HISTORIQUE_PAGE_SIZE_CHOICES,
    HistoriquePaginationForm,
)
from pellet_mgmt_app.models import Consomation, PelletType
from pellet_mgmt_app.services.historique import get_paginated_consommations


class HistoriqueViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet View Test",
            quantite_initiale=50,
        )

    def test_historique_page_status_code(self):
        """Vérifie que la page d'historique est accessible."""
        response = self.client.get(reverse("historique"))
        self.assertEqual(response.status_code, 200)

    def test_add_consommation_post(self):
        """Vérifie l'ajout d'une consommation via POST."""
        data = {
            "type": self.pellet_type.id,
            "date": "2023-10-27",
            "isPerte": "",
        }
        response = self.client.post(reverse("historique"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Consomation.objects.filter(type=self.pellet_type).count(), 1)

    def test_add_consommation_perte_post(self):
        """Vérifie l'enregistrement d'une perte (isPerte=True) via POST sur /historique/."""
        response = self.client.post(
            reverse("historique"),
            {
                "type": self.pellet_type.id,
                "date": "2025-11-20",
                "isPerte": "True",
            },
        )
        self.assertEqual(response.status_code, 200)
        entry = Consomation.objects.get(type=self.pellet_type)
        self.assertTrue(entry.isPerte)
        self.assertEqual(entry.date, date(2025, 11, 20))
        stats = [item for item in response.context["pelletType"] if item.id == self.pellet_type.id][0]
        self.assertEqual(stats.perte, 1)
        self.assertEqual(stats.quantite_restante, 49)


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
