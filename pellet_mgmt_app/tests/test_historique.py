from datetime import date, timedelta
from unittest.mock import patch

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from pellet_mgmt_app.forms import (
    HISTORIQUE_DEFAULT_PAGE_SIZE,
    HISTORIQUE_PAGE_SIZE_CHOICES,
    ConsomationCreateForm,
    HistoriquePaginationForm,
)
from pellet_mgmt_app.models import Consomation, PelletType
from pellet_mgmt_app.services.historique import (
    build_pellet_type_selector_groups,
    get_consumption_selector_context,
    get_last_consumed_pellet_type_id,
    get_paginated_consommations,
    resolve_default_pellet_type_id,
)
from pellet_mgmt_app.services.stock import get_stock_summaries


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
        """Vérifie le pattern PRG (302), le bandeau de confirmation unique et l'absence de doublon."""
        data = {
            "type": self.pellet_type.id,
            "date": "2023-10-27",
            "isPerte": "",
        }
        response = self.client.post(reverse("historique"), data, follow=True)
        self.assertRedirects(response, reverse("historique"))
        self.assertEqual(Consomation.objects.filter(type=self.pellet_type).count(), 1)
        self.assertContains(response, "alert-success alert-dismissible")
        self.assertContains(response, 'aria-label="Fermer"')
        self.assertContains(response, "Consommation enregistrée.")

        reload_response = self.client.get(reverse("historique"))
        self.assertEqual(reload_response.status_code, 200)
        self.assertNotContains(reload_response, "Consommation enregistrée.")
        self.assertEqual(Consomation.objects.filter(type=self.pellet_type).count(), 1)

    def test_add_consommation_perte_post(self):
        """Vérifie l'enregistrement d'une perte (isPerte=True) en PRG sur /historique/."""
        response = self.client.post(
            reverse("historique"),
            {
                "type": self.pellet_type.id,
                "date": "2025-11-20",
                "isPerte": "True",
            },
            follow=True,
        )
        self.assertRedirects(response, reverse("historique"))
        entry = Consomation.objects.get(type=self.pellet_type)
        self.assertTrue(entry.isPerte)
        self.assertEqual(entry.date, date(2025, 11, 20))
        stats = [item for item in response.context["pelletType"] if item.id == self.pellet_type.id][0]
        self.assertEqual(stats.perte, 1)
        self.assertEqual(stats.quantite_restante, 49)
        self.assertContains(response, "Perte enregistrée.")

    def test_historique_form_renders_required_inputs_and_csrf_token(self):
        """Caractérise la présence du formulaire POST, des champs requis et du jeton CSRF."""
        response = self.client.get(reverse("historique"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        for field_name in ("type", "date", "isPerte", "page_size"):
            self.assertContains(response, f'name="{field_name}"')

    def test_add_consommation_post_without_csrf_is_rejected(self):
        """Caractérise le rejet HTTP 403 lorsqu'une soumission POST omet le jeton CSRF."""
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse("historique"),
            {"type": self.pellet_type.id, "date": "2025-11-20", "isPerte": ""},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Consomation.objects.count(), 0)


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
        """Vérifie qu'un POST redirige en 302 vers la page 1 en conservant page_size=50."""
        self._create_consommations(60)
        response = self.client.post(
            f"{reverse('historique')}?page=2&page_size=50",
            {
                "type": self.pellet_type.id,
                "date": "2026-01-15",
                "isPerte": "",
                "page_size": "50",
            },
            follow=True,
        )

        self.assertRedirects(response, f"{reverse('historique')}?page_size=50")
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 1)
        self.assertEqual(response.context["page_size"], 50)
        self.assertEqual(page_obj.paginator.count, 61)
        self.assertEqual(len(page_obj), 50)
        self.assertEqual(page_obj[0].date, date(2026, 1, 15))

    def test_post_redirects_to_clean_url_for_default_or_invalid_page_size(self):
        """Vérifie qu'un POST avec page_size=25 ou invalide redirige vers l'URL sans query string."""
        self._create_consommations(30)
        for raw_size in ("25", "999", "abc"):
            response = self.client.post(
                reverse("historique"),
                {
                    "type": self.pellet_type.id,
                    "date": "2026-01-15",
                    "isPerte": "",
                    "page_size": raw_size,
                },
            )
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response["Location"], reverse("historique"))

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


class ConsumptionDefaultsServiceTest(TestCase):
    def test_prefers_last_consumed_lot_when_still_in_stock(self):
        """Pré-sélectionne le dernier lot consommé (normal ou perte) s'il a du stock > 0."""
        lot_a = PelletType.objects.create(name="Lot A", date_achat=date(2025, 10, 1), quantite_initiale=10)
        lot_b = PelletType.objects.create(name="Lot B", date_achat=date(2025, 11, 1), quantite_initiale=5)
        Consomation.objects.create(type=lot_a, date=date(2025, 11, 2), isPerte=False)
        Consomation.objects.create(type=lot_b, date=date(2025, 11, 3), isPerte=True)

        self.assertEqual(get_last_consumed_pellet_type_id(), lot_b.id)
        context = get_consumption_selector_context(get_stock_summaries())
        self.assertEqual(context["default_pellet_type_id"], lot_b.id)

    def test_falls_back_to_oldest_in_stock_fifo_when_last_consumed_is_depleted(self):
        """Bascule sur le plus ancien achat encore en stock lorsque le dernier consommé tombe à 0."""
        lot_a = PelletType.objects.create(name="Lot A", date_achat=date(2025, 9, 1), quantite_initiale=1)
        lot_c = PelletType.objects.create(name="Lot C", date_achat=date(2025, 11, 1), quantite_initiale=20)
        lot_b = PelletType.objects.create(name="Lot B", date_achat=date(2025, 10, 1), quantite_initiale=8)
        Consomation.objects.create(type=lot_a, date=date(2025, 11, 10), isPerte=False)

        context = get_consumption_selector_context(get_stock_summaries())
        self.assertEqual(context["default_pellet_type_id"], lot_b.id)
        self.assertNotEqual(context["default_pellet_type_id"], lot_c.id)

    def test_selects_fifo_when_history_is_empty_and_breaks_tie_by_id(self):
        """Sans historique, choisit la date d'achat la plus ancienne puis l'id croissant."""
        lot_recent = PelletType.objects.create(name="Lot Récent", date_achat=date(2025, 11, 1), quantite_initiale=20)
        lot_old_first = PelletType.objects.create(name="Lot Ancien 1", date_achat=date(2025, 10, 1), quantite_initiale=15)
        PelletType.objects.create(name="Lot Ancien 2", date_achat=date(2025, 10, 1), quantite_initiale=12)

        self.assertIsNone(get_last_consumed_pellet_type_id())
        resolved = resolve_default_pellet_type_id(get_stock_summaries(), None)
        self.assertEqual(resolved, lot_old_first.id)
        self.assertNotEqual(resolved, lot_recent.id)

    def test_falls_back_when_all_lots_depleted_with_and_without_history(self):
        """Quand tous les lots sont épuisés, repli sur dernier consommé sinon dernier lot acheté."""
        lot_a = PelletType.objects.create(name="Lot A", date_achat=date(2025, 9, 1), quantite_initiale=0)
        lot_b = PelletType.objects.create(name="Lot B", date_achat=date(2025, 10, 1), quantite_initiale=0)

        self.assertEqual(resolve_default_pellet_type_id(get_stock_summaries(), None), lot_b.id)

        Consomation.objects.create(type=lot_a, date=date(2025, 11, 5), isPerte=False)
        self.assertEqual(
            get_consumption_selector_context(get_stock_summaries())["default_pellet_type_id"],
            lot_a.id,
        )

    def test_empty_catalog_returns_none_and_no_groups(self):
        """Catalogue vide : aucune option sélectionnée ni groupe généré."""
        context = get_consumption_selector_context([])
        self.assertIsNone(context["default_pellet_type_id"])
        self.assertEqual(context["pellet_type_groups"], [])

    def test_builds_sorted_groups_with_explicit_labels_and_omits_empty_groups(self):
        """Vérifie le tri FIFO, les libellés (singulier/pluriel/épuisé/négatif) et l'absence de groupe vide."""
        lot_depleted_zero = PelletType.objects.create(name="Lot Zéro", date_achat=date(2025, 9, 1), quantite_initiale=1)
        lot_depleted_neg = PelletType.objects.create(name="Lot Négatif", date_achat=date(2025, 9, 15), quantite_initiale=1)
        lot_stock_later = PelletType.objects.create(name="Lot B", date_achat=date(2025, 11, 1), quantite_initiale=12)
        lot_stock_earlier = PelletType.objects.create(name="Lot C", date_achat=date(2025, 10, 1), quantite_initiale=1)

        # Cas uniquement en stock avant toute consommation
        only_in_stock_groups = build_pellet_type_selector_groups(get_stock_summaries())
        self.assertEqual([g.label for g in only_in_stock_groups], ["En stock"])

        Consomation.objects.create(type=lot_depleted_zero, date=date(2025, 10, 2), isPerte=False)
        Consomation.objects.create(type=lot_depleted_neg, date=date(2025, 10, 3), isPerte=False)
        Consomation.objects.create(type=lot_depleted_neg, date=date(2025, 10, 4), isPerte=True)

        groups = build_pellet_type_selector_groups(get_stock_summaries())
        self.assertEqual([g.label for g in groups], ["En stock", "Épuisés"])
        self.assertEqual(
            [(opt.id, opt.label, opt.is_depleted) for opt in groups[0].options],
            [
                (lot_stock_earlier.id, "Lot C (1 restant)", False),
                (lot_stock_later.id, "Lot B (12 restants)", False),
            ],
        )
        self.assertEqual(
            [(opt.id, opt.label, opt.is_depleted) for opt in groups[1].options],
            [
                (lot_depleted_neg.id, "Lot Négatif (épuisé : -1)", True),
                (lot_depleted_zero.id, "Lot Zéro (épuisé)", True),
            ],
        )


class ConsomationCreateFormTest(TestCase):
    def setUp(self):
        self.in_stock_lot = PelletType.objects.create(name="Lot Dispo", quantite_initiale=10)
        self.depleted_lot = PelletType.objects.create(name="Lot Vide", quantite_initiale=0)

    def test_valid_normal_and_loss_submissions(self):
        """Valide une consommation normale et une perte."""
        normal_form = ConsomationCreateForm(
            {"type": str(self.in_stock_lot.id), "date": "2026-01-15", "isPerte": ""}
        )
        self.assertTrue(normal_form.is_valid())
        normal_entry = normal_form.save()
        self.assertFalse(normal_entry.isPerte)
        self.assertEqual(normal_entry.date, date(2026, 1, 15))

        loss_form = ConsomationCreateForm(
            {"type": str(self.in_stock_lot.id), "date": "2026-01-16", "isPerte": "True"}
        )
        self.assertTrue(loss_form.is_valid())
        loss_entry = loss_form.save()
        self.assertTrue(loss_entry.isPerte)

    def test_allows_depleted_lot_submission(self):
        """Autorise explicitement la sélection d'un lot épuisé sans blocage."""
        form = ConsomationCreateForm(
            {"type": str(self.depleted_lot.id), "date": "2026-01-15"}
        )
        self.assertTrue(form.is_valid())
        entry = form.save()
        self.assertEqual(entry.type_id, self.depleted_lot.id)

    def test_rejects_missing_or_invalid_date(self):
        """Rejette une date absente ou mal formée avec un message en français."""
        for raw_date in ("", "pas-une-date", "2026-99-99"):
            form = ConsomationCreateForm(
                {"type": str(self.in_stock_lot.id), "date": raw_date}
            )
            self.assertFalse(form.is_valid())
            self.assertIn("date", form.errors)

    def test_rejects_missing_or_unknown_pellet_type(self):
        """Rejette un type absent ou inexistant avec un message en français."""
        for raw_type in ("", "999999", "abc"):
            form = ConsomationCreateForm({"type": raw_type, "date": "2026-01-15"})
            self.assertFalse(form.is_valid())
            self.assertIn("type", form.errors)


class ConsumptionFormDefaultsViewTest(TestCase):
    def setUp(self):
        self.client = Client()

    @patch("pellet_mgmt_app.services.historique.timezone.localdate", return_value=date(2026, 1, 15))
    def test_get_and_post_prefill_local_today_with_french_label(self, _mock_today):
        """Pré-remplit la date locale du jour en GET et la réinitialise après POST d'une date passée."""
        lot = PelletType.objects.create(name="Lot Hiver", date_achat=date(2025, 11, 1), quantite_initiale=10)

        get_response = self.client.get(reverse("historique"))
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, "Date de consommation")
        self.assertNotContains(get_response, "Today:")
        self.assertContains(
            get_response,
            '<input id="date" type="date" name="date" value="2026-01-15" class="form-control" required>',
            html=True,
        )

        post_response = self.client.post(
            reverse("historique"),
            {"type": lot.id, "date": "2026-01-10", "isPerte": ""},
            follow=True,
        )
        self.assertRedirects(post_response, reverse("historique"))
        self.assertEqual(Consomation.objects.get().date, date(2026, 1, 10))
        self.assertEqual(post_response.context["selected_date"], "2026-01-15")
        self.assertContains(post_response, 'value="2026-01-15"')

    def test_renders_optgroups_depleted_class_without_disabled_and_hides_empty_groups(self):
        """Affiche En stock / Épuisés avec classe grisée sélectionnable et sans groupe vide."""
        lot_c = PelletType.objects.create(name="Lot C", date_achat=date(2025, 10, 1), quantite_initiale=4)
        lot_b = PelletType.objects.create(name="Lot B", date_achat=date(2025, 11, 1), quantite_initiale=12)

        only_stock_resp = self.client.get(reverse("historique"))
        self.assertContains(only_stock_resp, '<optgroup label="En stock">')
        self.assertNotContains(only_stock_resp, '<optgroup label="Épuisés">')

        lot_a = PelletType.objects.create(name="Lot A", date_achat=date(2025, 9, 1), quantite_initiale=1)
        Consomation.objects.create(type=lot_a, date=date(2025, 11, 2), isPerte=False)

        response = self.client.get(reverse("historique"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<optgroup label="En stock">')
        self.assertContains(response, '<optgroup label="Épuisés">')
        self.assertContains(
            response,
            f'<option value="{lot_c.id}" selected>Lot C (4 restants)</option>',
            html=True,
        )
        self.assertContains(
            response,
            f'<option value="{lot_b.id}">Lot B (12 restants)</option>',
            html=True,
        )
        self.assertContains(
            response,
            f'<option value="{lot_a.id}" class="pellet-option-depleted">Lot A (épuisé)</option>',
            html=True,
        )
        self.assertNotContains(response, "disabled")

    def test_switches_default_to_next_fifo_lot_immediately_when_last_bag_consumed(self):
        """Bascule immédiatement la pré-sélection vers le lot FIFO suivant dès que le lot tombe à 0."""
        lot_a = PelletType.objects.create(name="Lot A", date_achat=date(2025, 10, 1), quantite_initiale=1)
        lot_b = PelletType.objects.create(name="Lot B", date_achat=date(2025, 11, 1), quantite_initiale=15)

        response = self.client.post(
            reverse("historique"),
            {"type": lot_a.id, "date": "2026-01-15", "isPerte": ""},
            follow=True,
        )
        self.assertRedirects(response, reverse("historique"))
        self.assertEqual(response.context["selected_pellet_type_id"], lot_b.id)
        self.assertContains(
            response,
            f'<option value="{lot_b.id}" selected>Lot B (15 restants)</option>',
            html=True,
        )

    def test_allows_submitting_consumption_on_depleted_lot(self):
        """Permet d'enregistrer une consommation sur un lot déjà épuisé (stock passe à -1) en PRG."""
        lot = PelletType.objects.create(name="Lot Epuisé", date_achat=date(2025, 9, 1), quantite_initiale=0)

        response = self.client.post(
            reverse("historique"),
            {"type": lot.id, "date": "2026-01-15", "isPerte": ""},
            follow=True,
        )
        self.assertRedirects(response, reverse("historique"))
        self.assertEqual(Consomation.objects.filter(type=lot).count(), 1)
        stats = [item for item in response.context["pelletType"] if item.id == lot.id][0]
        self.assertEqual(stats.quantite_restante, -1)
        self.assertContains(response, "Consommation enregistrée.")

    def test_rejects_invalid_post_submissions_gracefully_with_french_errors(self):
        """Rejette les soumissions sans date/type valide en HTTP 200 sans redirection ni bandeau flash."""
        lot = PelletType.objects.create(name="Lot Test", date_achat=date(2025, 10, 1), quantite_initiale=5)

        missing_date = self.client.post(
            reverse("historique"),
            {"type": lot.id, "date": "", "isPerte": ""},
        )
        self.assertEqual(missing_date.status_code, 200)
        self.assertEqual(Consomation.objects.count(), 0)
        self.assertContains(missing_date, "Veuillez renseigner une date de consommation.")
        self.assertNotContains(missing_date, "alert-success")

        invalid_type = self.client.post(
            reverse("historique"),
            {"type": "999999", "date": "2026-01-15", "isPerte": ""},
        )
        self.assertEqual(invalid_type.status_code, 200)
        self.assertEqual(Consomation.objects.count(), 0)
        self.assertContains(invalid_type, "Le type de sac sélectionné est invalide ou inexistant.")
        self.assertNotContains(invalid_type, "alert-success")

    def test_empty_catalog_renders_without_error_and_without_selected_option(self):
        """Catalogue vide : répond HTTP 200 sans erreur ni option sélectionnée."""
        response = self.client.get(reverse("historique"))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["selected_pellet_type_id"])
        self.assertEqual(response.context["pellet_type_groups"], [])
        self.assertNotContains(response, "<optgroup")
