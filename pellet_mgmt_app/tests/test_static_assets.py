from datetime import date
import tempfile
from unittest.mock import patch

import environ
from django.conf import settings
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from pellet_mgmt_app.models import Consomation, PelletType


class StaticAssetsServingTest(TestCase):
    def setUp(self):
        self.client = Client()

    def test_all_pages_reference_prefixed_style_css_and_no_root_static(self):
        """Vérifie le préfixe /pellet_mgmt_app/static/ pour style.css sur tous les écrans."""
        for route_name in ("stock", "historique", "dashboard"):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'href="/pellet_mgmt_app/static/pellet_mgmt_app/css/style.css"')
            self.assertNotContains(response, '"/static/pellet_mgmt_app/')

    @patch(
        "pellet_mgmt_app.services.dashboard.fetch_douai_daily_mean_temperatures",
        return_value={},
    )
    def test_dashboard_references_prefixed_dashboard_js(self, _mock_weather):
        """Vérifie que dashboard.html référence dashboard.js sous /pellet_mgmt_app/static/."""
        pellet_type = PelletType.objects.create(name="Lot Static", quantite_initiale=10)
        Consomation.objects.create(type=pellet_type, date=date(2025, 11, 1), isPerte=False)

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'src="/pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js"')
        self.assertNotContains(response, '"/static/pellet_mgmt_app/')

    def test_whitenoise_serves_css_and_js_in_production_mode(self):
        """Vérifie le service HTTP 200 (CSS/JS) et 404 (inexistant) sous DEBUG=False."""
        with tempfile.TemporaryDirectory() as tmp_static_root:
            with override_settings(
                DEBUG=False,
                STATIC_ROOT=tmp_static_root,
                MIDDLEWARE=list(settings.MIDDLEWARE),
            ):
                call_command("collectstatic", interactive=False, verbosity=0)
                css_resp = self.client.get("/pellet_mgmt_app/static/pellet_mgmt_app/css/style.css")
                js_resp = self.client.get("/pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js")
                missing_resp = self.client.get("/pellet_mgmt_app/static/pellet_mgmt_app/js/inexistant.js")

                self.assertEqual(css_resp.status_code, 200)
                self.assertIn("text/css", css_resp["Content-Type"])
                self.assertIn(b"background-color", b"".join(css_resp.streaming_content))
                self.assertEqual(js_resp.status_code, 200)
                self.assertIn("javascript", js_resp["Content-Type"])
                self.assertIn(b"initSeasonalDashboard", b"".join(js_resp.streaming_content))
                self.assertEqual(missing_resp.status_code, 404)

    def test_debug_setting_is_strict_boolean_and_parses_false(self):
        """Vérifie que settings.DEBUG est un booléen et que DEBUG=False est interprété à False."""
        self.assertIsInstance(settings.DEBUG, bool)
        self.assertEqual(settings.STATIC_URL, "/pellet_mgmt_app/static/")
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", settings.MIDDLEWARE)
        with patch.dict("os.environ", {"DEBUG": "False"}):
            self.assertFalse(environ.Env().bool("DEBUG", default=False))
