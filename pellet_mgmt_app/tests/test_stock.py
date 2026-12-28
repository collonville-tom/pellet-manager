from datetime import date

from django.test import Client, TestCase
from django.urls import reverse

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
