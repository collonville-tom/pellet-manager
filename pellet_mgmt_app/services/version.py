from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from django.conf import settings

UNKNOWN_VERSION: str = "inconnue"


def read_app_version(version_file: Path | None = None) -> str:
    """Lit la version applicative depuis un fichier VERSION avec repli gracieux."""
    target = version_file if version_file is not None else settings.BASE_DIR / "VERSION"
    try:
        value = target.read_text(encoding="utf-8").strip()
    except OSError:
        return UNKNOWN_VERSION
    return value or UNKNOWN_VERSION


@lru_cache(maxsize=1)
def get_app_version() -> str:
    """Retourne la version courante de l'application mise en cache en mémoire."""
    return read_app_version()
