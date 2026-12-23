from django.test import Client, TestCase
from django.urls import reverse


class RootNavigationTest(TestCase):
    def setUp(self):
        self.client = Client()

    def test_root_url_redirects_temporarily_to_historique(self):
        """Redirige / en HTTP 302 vers /pellet_mgmt_app/historique/ puis résout en HTTP 200."""
        response = self.client.get("/")
        self.assertRedirects(
            response,
            reverse("historique"),
            status_code=302,
            target_status_code=200,
        )

    def test_app_root_url_redirects_temporarily_to_historique(self):
        """Redirige /pellet_mgmt_app/ en HTTP 302 vers /pellet_mgmt_app/historique/."""
        response = self.client.get("/pellet_mgmt_app/")
        self.assertRedirects(
            response,
            reverse("historique"),
            status_code=302,
            target_status_code=200,
        )

    def test_unknown_routes_return_404_without_redirect(self):
        """Préserve le statut HTTP 404 sur les chemins inexistants."""
        for unknown_path in ("/chemin-inexistant/", "/pellet_mgmt_app/inconnu/"):
            response = self.client.get(unknown_path)
            self.assertEqual(response.status_code, 404)

    def test_existing_app_routes_return_200_directly(self):
        """Conserve l'accès direct HTTP 200 aux écrans existants sans redirection."""
        for route_name in ("stock", "historique", "dashboard"):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)

    def test_navbar_brand_links_to_root_across_all_screens(self):
        """Relie le titre de la barre de navigation vers / (et non #) sur chaque écran."""
        for route_name in ("stock", "historique", "dashboard"):
            response = self.client.get(reverse(route_name))
            self.assertContains(
                response,
                '<a class="navbar-brand" href="/">Gestionnaire de Pellets</a>',
                html=True,
            )
            self.assertNotContains(response, 'class="navbar-brand" href="#"')
