from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.build.service"

_EXPORTS = {
    "BuildService": _SERVICE,
    "LAYERS": _SERVICE,
    "PROGRAMS": _SERVICE,
    "export_commands": _SERVICE,
    "host_environment": _SERVICE,
    "needs_export": _SERVICE,
    "run_logged": _SERVICE,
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
    from shamash.services.build.service import (
        LAYERS,
        PROGRAMS,
        BuildService,
        export_commands,
        host_environment,
        needs_export,
        run_logged,
    )

__all__ = sorted(_EXPORTS)
