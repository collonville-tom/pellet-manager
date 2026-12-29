from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from pellet_mgmt_app.forms import (
    PELLET_STOCK_MAX,
    PelletTypeCreateForm,
    flatten_form_errors,
)
from pellet_mgmt_app.models import Consomation, PelletType
from pellet_mgmt_app.services.stock import StockView, get_stock_summaries


class StockLogicTest(TestCase):
    def setUp(self):
        self.pellet_type = PelletType.objects.create(
            name="Test Stock",
            quantite_initiale=10,
        )
        Consomation.objects.create(type=self.pellet_type, isPerte=False)
        Consomation.objects.create(type=self.pellet_type, isPerte=False)
        Consomation.objects.create(type=self.pellet_type, isPerte=True)

    def test_stock_calculation(self):
        """Vérifie que la logique de calcul du stock dans StockView est correcte."""
        stock_view = StockView(self.pellet_type)
        stock_view.update_stat()

        self.assertEqual(stock_view.quantite_consomme, 2)
        self.assertEqual(stock_view.perte, 1)
        self.assertEqual(stock_view.quantite_restante, 7)

    def test_get_stock_summaries_returns_updated_stats_for_all_types(self):
        """Vérifie que get_stock_summaries retourne les statistiques calculées pour chaque type."""
        second = PelletType.objects.create(name="Test Stock 2", quantite_initiale=20)
        Consomation.objects.create(type=second, isPerte=False)

        summaries = {item.name: item for item in get_stock_summaries()}
        self.assertEqual(set(summaries.keys()), {"Test Stock", "Test Stock 2"})
        self.assertEqual(summaries["Test Stock"].quantite_restante, 7)
        self.assertEqual(summaries["Test Stock 2"].quantite_consomme, 1)
        self.assertEqual(summaries["Test Stock 2"].quantite_restante, 19)


class StockViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.pellet_type = PelletType.objects.create(
            name="Pellet View Test",
            quantite_initiale=50,
        )

    def test_stock_page_status_code(self):
        """Vérifie que la page de stock est accessible."""
        response = self.client.get(reverse("stock"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pellet View Test")

    def test_add_pellet_type_post(self):
        """Vérifie le pattern PRG (302), le bandeau de confirmation unique et l'absence de doublon sur /stock/."""
        data = {
            "nom": "Nouveau Pellet",
            "prix": "6.00",
            "stock": "20",
            "poid": "15",
            "date": "2023-10-27",
        }
        response = self.client.post(reverse("stock"), data, follow=True)
        self.assertRedirects(response, reverse("stock"))
        self.assertEqual(PelletType.objects.filter(name="Nouveau Pellet").count(), 1)
        self.assertContains(response, "alert-success alert-dismissible")
        self.assertContains(response, 'aria-label="Fermer"')
        self.assertContains(response, "Type de sac ajouté.")

        reload_response = self.client.get(reverse("stock"))
        self.assertEqual(reload_response.status_code, 200)
        self.assertNotContains(reload_response, "Type de sac ajouté.")
        self.assertEqual(PelletType.objects.filter(name="Nouveau Pellet").count(), 1)

    def test_add_pellet_type_post_persists_all_fields(self):
        """Vérifie la persistance complète des champs et la redirection PRG lors d'un POST sur /stock/."""
        data = {
            "nom": "Pellet Complet",
            "prix": "6.25",
            "stock": "35",
            "poid": "15.50",
            "date": "2025-10-12",
        }
        response = self.client.post(reverse("stock"), data, follow=True)
        self.assertRedirects(response, reverse("stock"))

        created = PelletType.objects.get(name="Pellet Complet")
        self.assertEqual(float(created.prix_unite), 6.25)
        self.assertEqual(float(created.poid_sac), 15.50)
        self.assertEqual(created.quantite_initiale, 35)
        self.assertEqual(created.date_achat, date(2025, 10, 12))
        self.assertContains(response, "Pellet Complet")
        self.assertContains(response, "Type de sac ajouté.")

    def test_stock_and_historique_render_calculate_stock_counters(self):
        """Vérifie les compteurs de stock (consommé, perte, restant) sur /stock/ et /historique/."""
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 2), isPerte=False)
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 3), isPerte=True)

        for route_name in ("stock", "historique"):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            stats = [item for item in response.context["pelletType"] if item.id == self.pellet_type.id]
            self.assertEqual(len(stats), 1)
            self.assertEqual(stats[0].quantite_consomme, 2)
            self.assertEqual(stats[0].perte, 1)
            self.assertEqual(stats[0].quantite_restante, 47)
            self.assertContains(response, "Stock de granulés")
            self.assertContains(response, "table-responsive")
            self.assertContains(
                response,
                '<span class="badge rounded-pill bg-success-subtle text-success-emphasis border border-success-subtle pellet-stock-badge">47</span>',
                html=True,
            )

    def test_stock_summary_renders_french_headers_and_danger_badge_when_depleted(self):
        """Vérifie les en-têtes corrigés et le badge d'alerte sur stock épuisé ou négatif."""
        zero_lot = PelletType.objects.create(name="Lot Epuisé", quantite_initiale=1)
        negative_lot = PelletType.objects.create(name="Lot Négatif", quantite_initiale=1)
        Consomation.objects.create(type=zero_lot, date=date(2025, 11, 1), isPerte=False)
        Consomation.objects.create(type=negative_lot, date=date(2025, 11, 1), isPerte=False)
        Consomation.objects.create(type=negative_lot, date=date(2025, 11, 2), isPerte=True)

        for route_name in ("stock", "historique"):
            response = self.client.get(reverse(route_name))
            for header in ("Type de sac", "Quantité initiale", "Quantité consommée", "Quantité restante", "Sacs perdus"):
                self.assertContains(response, header)
            for expected in ("0", "-1"):
                self.assertContains(
                    response,
                    f'<span class="badge rounded-pill bg-danger-subtle text-danger-emphasis border border-danger-subtle pellet-stock-badge">{expected}</span>',
                    html=True,
                )

    def test_empty_catalog_renders_stock_and_historique(self):
        """Vérifie les messages d'état vide sur /stock/ et /historique/ sans données."""
        PelletType.objects.all().delete()
        for route_name in ("stock", "historique"):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["pelletType"], [])
            self.assertContains(response, "Aucun stock de granulés n'est disponible pour le moment.")

        stock_response = self.client.get(reverse("stock"))
        self.assertContains(stock_response, "Aucun type de sac enregistré pour le moment.")
        self.assertNotContains(stock_response, "<table")

    def test_catalog_table_renders_french_headers_units_and_structure(self):
        """Vérifie la structure, les en-têtes corrigés et les unités du catalogue sur /stock/."""
        PelletType.objects.create(
            name="Granulés Chêne",
            prix_unite="6.25",
            poid_sac="15.50",
            date_achat=date(2025, 10, 12),
            quantite_initiale=30,
        )
        response = self.client.get(reverse("stock"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Types de granulés")
        self.assertContains(response, "<thead")
        self.assertContains(response, "<tbody")
        for header in ("Type de sac", "Prix unitaire", "Date d'achat", "Poids"):
            self.assertContains(response, header)
        self.assertContains(response, "6,25 €")
        self.assertContains(response, "12/10/2025")
        self.assertContains(response, "15 kg")
        self.assertContains(response, "15,50 kg")

    def test_stock_form_renders_required_inputs_and_csrf_token(self):
        """Caractérise la présence des champs requis et du jeton CSRF sur le formulaire d'ajout."""
        response = self.client.get(reverse("stock"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        for field_name in ("nom", "prix", "date", "poid", "stock"):
            self.assertContains(response, f'name="{field_name}"')

    def test_add_pellet_type_post_without_csrf_is_rejected(self):
        """Caractérise le rejet HTTP 403 lorsqu'une soumission POST omet le jeton CSRF."""
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse("stock"),
            {"nom": "Sans CSRF", "prix": "5.00", "stock": "10", "poid": "15", "date": "2025-10-01"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(PelletType.objects.filter(name="Sans CSRF").exists())

    @patch("pellet_mgmt_app.views.stock.timezone.localdate", return_value=date(2025, 12, 20))
    def test_stock_get_prefills_today_date_default_weight_and_html_bounds(self, _mock_date):
        """Vérifie le pré-remplissage GET (date du jour, poids 15 kg) et les bornes HTML."""
        response = self.client.get(reverse("stock"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "alert-danger")
        self.assertContains(response, 'name="date" value="2025-12-20"')
        self.assertContains(response, 'name="poid" step="0.01" min="0.01" max="999.99" value="15"')
        self.assertContains(response, 'name="prix" step="0.01" min="0.01" max="999.99"')
        self.assertContains(response, 'name="stock" step="1" min="1"')

    def test_stock_post_rejects_zero_or_negative_values_without_500_and_preserves_inputs(self):
        """Vérifie le rejet HTTP 200 avec bandeau d'erreurs et conservation des saisies sur valeurs <= 0."""
        payload = {
            "nom": "Lot Invalide",
            "prix": "0",
            "date": "2025-12-01",
            "poid": "-15",
            "stock": "0",
        }
        response = self.client.post(reverse("stock"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PelletType.objects.count(), 1)
        self.assertContains(response, "alert alert-danger")
        self.assertContains(response, "strictement positive")
        self.assertContains(response, "supérieur ou égal à 1")
        self.assertContains(response, 'value="Lot Invalide"')
        self.assertContains(response, 'value="0"')
        self.assertContains(response, 'value="-15"')
        self.assertContains(response, 'value="2025-12-01"')

    def test_stock_post_rejects_malformed_or_out_of_bounds_payloads_without_500(self):
        """Vérifie qu'aucun POST vide, mal typé ou hors bornes ne provoque d'erreur 500."""
        invalid_payloads = [
            {},
            {"nom": "   ", "prix": "5.50", "date": "2025-12-01", "poid": "15", "stock": "10"},
            {"nom": "Test", "prix": "abc", "date": "date-invalide", "poid": "15.123", "stock": "2.5"},
            {"nom": "Test", "prix": "1000.00", "date": "2025-12-01", "poid": "15", "stock": str(PELLET_STOCK_MAX + 1)},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(reverse("stock"), payload)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(PelletType.objects.count(), 1)
                self.assertContains(response, "alert alert-danger")


class PelletTypeCreateFormTest(TestCase):
    def _valid_payload(self, **overrides):
        payload = {
            "nom": "Granulés Résineux",
            "prix": "5.90",
            "date": "2025-11-15",
            "poid": "15",
            "stock": "40",
        }
        payload.update(overrides)
        return payload

    def test_valid_form_trims_name_allows_duplicates_and_future_date(self):
        """Vérifie le trim du nom, les doublons autorisés et les dates futures."""
        PelletType.objects.create(name="Granulés Résineux", quantite_initiale=10)
        future_date = (date.today() + timedelta(days=30)).isoformat()
        form = PelletTypeCreateForm(
            self._valid_payload(nom="  Granulés Résineux  ", date=future_date)
        )
        self.assertTrue(form.is_valid(), form.errors)
        created = form.save()
        self.assertEqual(created.name, "Granulés Résineux")
        self.assertEqual(created.prix_unite, Decimal("5.90"))
        self.assertEqual(created.poid_sac, Decimal("15"))
        self.assertEqual(created.quantite_initiale, 40)
        self.assertEqual(created.date_achat.isoformat(), future_date)
        self.assertEqual(PelletType.objects.filter(name="Granulés Résineux").count(), 2)

    def test_valid_boundary_values_are_accepted(self):
        """Vérifie l'acceptation des bornes min et max autorisées."""
        min_form = PelletTypeCreateForm(
            self._valid_payload(prix="0.01", poid="0.01", stock="1")
        )
        max_form = PelletTypeCreateForm(
            self._valid_payload(prix="999.99", poid="999.99", stock=str(PELLET_STOCK_MAX))
        )
        self.assertTrue(min_form.is_valid(), min_form.errors)
        self.assertTrue(max_form.is_valid(), max_form.errors)

    def test_missing_fields_return_french_errors(self):
        """Vérifie que l'absence des champs requis produit des erreurs en français."""
        form = PelletTypeCreateForm({})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors.keys()), {"nom", "prix", "date", "poid", "stock"})
        self.assertEqual(len(flatten_form_errors(form)), 5)

    def test_invalid_nom_cases_are_rejected(self):
        """Rejette les noms vides, espaces seuls ou supérieurs à 100 caractères."""
        for invalid_nom in ("", "   ", "A" * 101):
            with self.subTest(nom=invalid_nom):
                form = PelletTypeCreateForm(self._valid_payload(nom=invalid_nom))
                self.assertFalse(form.is_valid())
                self.assertIn("nom", form.errors)

    def test_invalid_prix_and_poid_cases_are_rejected(self):
        """Rejette les prix et poids nuls, négatifs, trop grands, >2 décimales ou non numériques."""
        invalid_values = ("0", "0.00", "-1", "-0.01", "1000.00", "5.123", "abc", "NaN")
        for field_name in ("prix", "poid"):
            for raw_value in invalid_values:
                with self.subTest(field=field_name, value=raw_value):
                    form = PelletTypeCreateForm(self._valid_payload(**{field_name: raw_value}))
                    self.assertFalse(form.is_valid())
                    self.assertIn(field_name, form.errors)

    def test_invalid_date_cases_are_rejected(self):
        """Rejette les dates absentes ou mal formatées."""
        for invalid_date in ("", "2025-13-45", "15/11/2025", "invalide"):
            with self.subTest(date=invalid_date):
                form = PelletTypeCreateForm(self._valid_payload(date=invalid_date))
                self.assertFalse(form.is_valid())
                self.assertIn("date", form.errors)

    def test_invalid_stock_cases_are_rejected(self):
        """Rejette les stocks nuls, négatifs, décimaux, non numériques ou hors int32."""
        invalid_stocks = ("0", "-5", "12.5", "abc", str(PELLET_STOCK_MAX + 1))
        for raw_stock in invalid_stocks:
            with self.subTest(stock=raw_stock):
                form = PelletTypeCreateForm(self._valid_payload(stock=raw_stock))
                self.assertFalse(form.is_valid())
                self.assertIn("stock", form.errors)
