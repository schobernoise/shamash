from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.lenses.service"

_EXPORTS = {
    "LENSES": _SERVICE,
    "calendar": "shamash.services.lenses.year_calendar",
    "climate": _SERVICE,
    "life": "shamash.services.lenses.life_table",
    "plant_colour": _SERVICE,
    "seasons": _SERVICE,
    "sunlight": _SERVICE,
    "tides": "shamash.services.lenses.tide_chart",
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
    from shamash.services.lenses.service import (
        LENSES,
        climate,
        plant_colour,
        seasons,
        sunlight,
    )
    from shamash.services.lenses.life_table import life
    from shamash.services.lenses.tide_chart import tides
    from shamash.services.lenses.year_calendar import calendar

__all__ = sorted(_EXPORTS)
