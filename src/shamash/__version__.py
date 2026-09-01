"""Distribution metadata, resolved without needing the source checkout.

This module is imported by `shamash/__init__.py` itself, so whatever it does
runs before any application code. It used to open
`Path(__file__).parents[2] / "pyproject.toml"` at import — the *source tree*
root, which a wheel or a container does not carry. `import shamash` therefore
raised `FileNotFoundError` anywhere the checkout was absent, which blocks
packaging the app entirely.

Two sources now answer, in this order. The source checkout's pyproject.toml
wins when it is present *and* names this distribution, because a development
install's `.dist-info` is a snapshot taken at install time and goes stale the
moment the version is bumped. `importlib.metadata` answers otherwise, which is
the wheel/container case where no checkout exists. Neither raises if it cannot
answer; the last resort is a placeholder.

`core/config.py` reads its `app_name`/`app_description`/version from here, so
there is one resolution rather than the two that used to disagree on how far
up to walk (`parents[2]` here, `parents[3]` there).
"""

from __future__ import annotations

from functools import lru_cache
from importlib import metadata
from pathlib import Path
from typing import Any, Dict

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib

#: The installed distribution name, which is also the package name.
DISTRIBUTION = "shamash"

_FALLBACK = {"name": DISTRIBUTION, "description": "", "version": "0.0.0"}


@lru_cache(maxsize=1)
def _pyproject_project() -> Dict[str, Any]:
    """The `[project]` table of the surrounding source checkout, or `{}`.

    Swallowing OSError is the point: a missing pyproject.toml is the normal
    case for an installed app, not an error worth raising at import of the
    package. The name check guards against `parents[2]` happening to land on
    some unrelated project's file — from site-packages it walks up to the
    interpreter's `lib/`, which is nobody's checkout.
    """
    path = Path(__file__).resolve().parents[2] / "pyproject.toml"
    try:
        with path.open("rb") as handle:
            project = tomllib.load(handle).get("project", {})
    except OSError:
        return {}
    return project if project.get("name") == DISTRIBUTION else {}


@lru_cache(maxsize=1)
def _installed_project() -> Dict[str, str]:
    """The installed distribution's metadata, or `{}` if it isn't installed."""
    try:
        dist = metadata.metadata(DISTRIBUTION)
    except metadata.PackageNotFoundError:
        return {}
    return {
        "name": dist["Name"],
        "description": dist["Summary"],
        "version": dist["Version"],
    }


@lru_cache(maxsize=1)
def project_metadata() -> Dict[str, str]:
    """Name, description and version of this distribution.

    Always returns a complete mapping and never raises — see the module
    docstring for why the checkout is consulted before the install.
    """
    checkout, installed = _pyproject_project(), _installed_project()
    return {
        key: checkout.get(key) or installed.get(key) or default
        for key, default in _FALLBACK.items()
    }


__version__ = project_metadata()["version"]
