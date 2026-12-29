from __future__ import annotations

from django.http import HttpRequest

from pellet_mgmt_app.services.version import get_app_version


def app_version(request: HttpRequest) -> dict[str, str]:
    """Expose la version applicative à l'ensemble des templates Django."""
    return {"app_version": get_app_version()}
