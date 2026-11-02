from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.erosion.service"

_EXPORTS = {
    "AOI_LAYER": _SERVICE,
    "ErosionService": _SERVICE,
    "aoi_path": _SERVICE,
    "aoi_polygons": _SERVICE,
    "erosion_directory": _SERVICE,
    "missing": _SERVICE,
    "output": _SERVICE,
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
    from shamash.services.erosion.service import (
        AOI_LAYER,
        ErosionService,
        aoi_path,
        aoi_polygons,
        erosion_directory,
        missing,
        output,
    )

__all__ = sorted(_EXPORTS)
