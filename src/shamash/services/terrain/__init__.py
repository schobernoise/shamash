"""Re-exports for the terrain service, resolved lazily (PEP 562), shaped
like the tectonics package's for the same reason (see its __init__).
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.terrain.service"

_EXPORTS = {
    "IMAGE_ID": _SERVICE,
    "TerrainService": _SERVICE,
    "terrain_directory": _SERVICE,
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
    from shamash.services.terrain.service import (
        IMAGE_ID,
        TerrainService,
        terrain_directory,
    )

__all__ = sorted(_EXPORTS)
