from __future__ import annotations

from functools import lru_cache
from importlib import metadata
from pathlib import Path
import tomllib
from typing import Any, Dict

DISTRIBUTION = "shamash-core"

_FALLBACK = {"name": DISTRIBUTION, "description": "", "version": "0.0.0"}


@lru_cache(maxsize=1)
def _pyproject_project() -> Dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "pyproject.toml"
    try:
        with path.open("rb") as handle:
            project = tomllib.load(handle).get("project", {})
    except OSError:
        return {}
    return project if project.get("name") == DISTRIBUTION else {}


@lru_cache(maxsize=1)
def _installed_project() -> Dict[str, str]:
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
    checkout, installed = _pyproject_project(), _installed_project()
    return {
        key: checkout.get(key) or installed.get(key) or default
        for key, default in _FALLBACK.items()
    }


__version__ = project_metadata()["version"]
