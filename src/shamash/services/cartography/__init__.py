"""Re-exports for the cartography service, resolved lazily (PEP 562).

`sh.services.cartography` names this package, not `service.py`. It has to:
importing `shamash.services.cartography.service` makes the import machinery
bind this package as `shamash.services.cartography`, and a bound attribute
means `sh.services.__getattr__` never fires again -- so an export pointing at
`service.py` returned this package instead, without PROJECTIONS, as soon as
anything had touched `CartographyService` first. Exporting the package and
re-exporting from here makes both routes land on the same object.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.cartography.service"

_EXPORTS = {
    "APPS": _SERVICE,
    "CAMERA": _SERVICE,
    "CLIMATE": _SERVICE,
    "CartographyService": _SERVICE,
    "ELEVATION_RANGE": _SERVICE,
    "MANIFEST": _SERVICE,
    "OBSERVER": _SERVICE,
    "PROJECTIONS": _SERVICE,
    "SAMPLE": _SERVICE,
    "SETUP_SCRIPT": _SERVICE,
    "TECTONICS": _SERVICE,
    "TERRAIN": _SERVICE,
    "georeference": _SERVICE,
    "has_ocean": _SERVICE,
    "png_header": _SERVICE,
    "png_is_blank": _SERVICE,
    "placement": _SERVICE,
    "png_size": _SERVICE,
    "project_world": _SERVICE,
    "read_manifest": _SERVICE,
    "snapped_elevation": _SERVICE,
    "surface_types": _SERVICE,
    "world_file": _SERVICE,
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
    from shamash.services.cartography.service import (
        APPS,
        MANIFEST,
        OBSERVER,
        PROJECTIONS,
        SAMPLE,
        SETUP_SCRIPT,
        TECTONICS,
        TERRAIN,
        ELEVATION_RANGE,
        CAMERA,
        CLIMATE,
        CartographyService,
        georeference,
        has_ocean,
        png_header,
        png_is_blank,
        placement,
        png_size,
        project_world,
        read_manifest,
        snapped_elevation,
        surface_types,
        world_file,
    )

__all__ = sorted(_EXPORTS)
