from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from pellet_mgmt_app.context_processors import app_version
from pellet_mgmt_app.services.version import (
    UNKNOWN_VERSION,
    get_app_version,
    read_app_version,
)


class AppVersionServiceTest(TestCase):
    def setUp(self):
        get_app_version.cache_clear()

    def tearDown(self):
        get_app_version.cache_clear()

    def test_reads_and_strips_version_file(self):
        """Lit le fichier VERSION et supprime espaces et retours à la ligne."""
        with TemporaryDirectory() as tmp_dir:
            version_path = Path(tmp_dir) / "VERSION"
            version_path.write_text("  1.5.0\r\n", encoding="utf-8")
            self.assertEqual(read_app_version(version_path), "1.5.0")

    def test_falls_back_when_version_file_is_missing_or_empty(self):
        """Retourne le libellé de repli si VERSION est absent ou vide."""
        with TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "VERSION"
            self.assertEqual(read_app_version(missing_path), UNKNOWN_VERSION)

            missing_path.write_text("   \r\n\t ", encoding="utf-8")
            self.assertEqual(read_app_version(missing_path), UNKNOWN_VERSION)

    def test_falls_back_when_version_file_raises_os_error(self):
        """Retourne le libellé de repli sans erreur serveur en cas d'OSError."""
        with patch.object(Path, "read_text", side_effect=OSError("permission denied")):
            self.assertEqual(read_app_version(Path("/inaccessible/VERSION")), UNKNOWN_VERSION)

    def test_context_processor_exposes_cached_app_version(self):
        """Expose la version lue depuis la racine du projet via le context processor."""
        expected = (settings.BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
        request = RequestFactory().get("/")
        self.assertEqual(app_version(request), {"app_version": expected})


class AppVersionFooterViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        get_app_version.cache_clear()

    def tearDown(self):
        get_app_version.cache_clear()

    def test_displays_current_version_in_footer_across_all_main_pages(self):
        """Affiche Version <numéro> dans un <footer> sur stock, historique et dashboard."""
        expected = (settings.BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
        for route_name in ("stock", "historique", "dashboard"):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "<footer")
            self.assertContains(response, f"Version {expected}")

    def test_displays_fallback_version_in_footer_when_version_unavailable(self):
        """Affiche Version inconnue en HTTP 200 lorsque la version est indisponible."""
        with patch("pellet_mgmt_app.context_processors.get_app_version", return_value=UNKNOWN_VERSION):
            response = self.client.get(reverse("historique"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<footer")
        self.assertContains(response, "Version inconnue")

    def test_dockerfile_copies_version_file_into_container_image(self):
        """Vérifie que le Dockerfile embarque le fichier VERSION dans l'image."""
        dockerfile_text = (settings.BASE_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("COPY ./VERSION /usr/src/pellet_mgmt_proj/VERSION", dockerfile_text)
