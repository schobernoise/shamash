from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.lenses.service"

_EXPORTS = {
    "LENSES": _SERVICE,
    "climate": _SERVICE,
    "plant_colour": _SERVICE,
    "seasons": _SERVICE,
    "sunlight": _SERVICE,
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

__all__ = sorted(_EXPORTS)
