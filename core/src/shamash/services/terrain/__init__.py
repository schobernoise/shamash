from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.terrain.service"

_EXPORTS = {
    "CONTINENT_LAYER": _SERVICE,
    "IMAGE_ID": _SERVICE,
    "RECONSTRUCTED": _SERVICE,
    "TerrainService": _SERVICE,
    "changed_land": _SERVICE,
    "continents_path": _SERVICE,
    "current_dem": _SERVICE,
    "dem_grid": _SERVICE,
    "drawn_continents": _SERVICE,
    "holds_continents": _SERVICE,
    "imported_from": _SERVICE,
    "missing": _SERVICE,
    "newer_land": _SERVICE,
    "output": _SERVICE,
    "terrain_directory": _SERVICE,
    "uses_drawing": _SERVICE,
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
    from shamash.services.terrain.service import (
        CONTINENT_LAYER,
        IMAGE_ID,
        RECONSTRUCTED,
        TerrainService,
        changed_land,
        continents_path,
        current_dem,
        dem_grid,
        drawn_continents,
        holds_continents,
        imported_from,
        missing,
        newer_land,
        output,
        terrain_directory,
        uses_drawing,
    )

__all__ = sorted(_EXPORTS)
