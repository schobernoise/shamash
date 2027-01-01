from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.networks.service"

_EXPORTS = {
    "FIXED_LAYER": _SERVICE,
    "NIGHT_IMAGE_ID": _SERVICE,
    "NetworkService": _SERVICE,
    "fixed_cities": _SERVICE,
    "fixed_cities_path": _SERVICE,
    "networks_directory": _SERVICE,
    "output": _SERVICE,
    "removed_cities": _SERVICE,
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:
    from shamash.services.networks.service import (
        FIXED_LAYER,
        NIGHT_IMAGE_ID,
        NetworkService,
        fixed_cities,
        fixed_cities_path,
        networks_directory,
        output,
        removed_cities,
    )

__all__ = sorted(_EXPORTS)
