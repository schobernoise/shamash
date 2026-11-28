from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.climate.service"
_MAPS = "shamash.services.climate.maps"

_EXPORTS = {
    "ClimateService": _SERVICE,
    "PRECIPITATION_STOPS": _MAPS,
    "TEMPERATURE_STOPS": _MAPS,
    "koppen_legend": _MAPS,
    "write_maps": _MAPS,
    "LATITUDES": _SERVICE,
    "STEPS": _SERVICE,
    "climate_directory": _SERVICE,
    "climate_missing": _SERVICE,
    "missing": _SERVICE,
    "output": _SERVICE,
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


if TYPE_CHECKING:
    from shamash.services.climate.maps import (
        PRECIPITATION_STOPS,
        TEMPERATURE_STOPS,
        koppen_legend,
        write_maps,
    )
    from shamash.services.climate.service import (
        ClimateService,
        LATITUDES,
        STEPS,
        climate_directory,
        climate_missing,
        missing,
        output,
        planet_parameters,
    )

__all__ = sorted(_EXPORTS)
