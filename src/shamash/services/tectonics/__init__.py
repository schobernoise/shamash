"""Re-exports for the tectonics service, resolved lazily (PEP 562).

`sh.services.tectonics` names this package, for the same reason
`sh.services.cartography` does (see its __init__): importing the service
module binds this package under that name, after which a lazy export
pointing at service.py would never fire again.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.tectonics.service"

_EXPORTS = {
    "DENSIFY_DEGREES": _SERVICE,
    "FIRST_PLATE_ID": _SERVICE,
    "PHASE": _SERVICE,
    "POLAR_LIMIT": _SERVICE,
    "TectonicsService": _SERVICE,
    "densify": _SERVICE,
    "phases": _SERVICE,
    "plate_ids": _SERVICE,
    "plate_motions": _SERVICE,
    "reconstruction": _SERVICE,
    "tectonics_directory": _SERVICE,
    "unwrapped": _SERVICE,
    "gpkg": None,  # the module: stdlib GeoPackage reading
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _EXPORTS[name] is None:
        value = importlib.import_module(f"{__name__}.{name}")
    else:
        value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from shamash.services.tectonics import gpkg
    from shamash.services.tectonics.service import (
        DENSIFY_DEGREES,
        FIRST_PLATE_ID,
        PHASE,
        POLAR_LIMIT,
        TectonicsService,
        densify,
        phases,
        plate_ids,
        plate_motions,
        reconstruction,
        tectonics_directory,
        unwrapped,
    )

__all__ = sorted(_EXPORTS)
