from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.deserts.service"

_EXPORTS = {
    "DesertService": _SERVICE,
    "deserts_directory": _SERVICE,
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
    from shamash.services.deserts.service import (
        DesertService,
        deserts_directory,
        output,
    )

__all__ = sorted(_EXPORTS)
