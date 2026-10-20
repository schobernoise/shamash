from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.areas.service"

_EXPORTS = {
    "AREA_LAYER": _SERVICE,
    "GLOBAL": _SERVICE,
    "area_features": _SERVICE,
    "area_polygons": _SERVICE,
    "areas_path": _SERVICE,
    "chosen_area": _SERVICE,
    "described": _SERVICE,
    "without_area": _SERVICE,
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
    from shamash.services.areas.service import (
        AREA_LAYER,
        GLOBAL,
        area_features,
        area_polygons,
        areas_path,
        chosen_area,
        described,
        without_area,
    )

__all__ = sorted(_EXPORTS)
