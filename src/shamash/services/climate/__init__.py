"""Re-exports for the climate service, resolved lazily (PEP 562), shaped
like the tectonics package's for the same reason (see its __init__).
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.climate.service"

_EXPORTS = {
    "ClimateService": _SERVICE,
    "LATITUDES": _SERVICE,
    "STEPS": _SERVICE,
    "climate_directory": _SERVICE,
    "planet_parameters": _SERVICE,
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from shamash.services.climate.service import (
        ClimateService,
        LATITUDES,
        STEPS,
        climate_directory,
        planet_parameters,
    )

__all__ = sorted(_EXPORTS)
