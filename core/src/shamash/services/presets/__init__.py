from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.presets.service"

_EXPORTS = {
    "PRESETS": _SERVICE,
    "map_settings": _SERVICE,
    "read": _SERVICE,
    "write_world": _SERVICE,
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
    from shamash.services.presets.service import (
        PRESETS,
        map_settings,
        read,
        write_world,
    )
