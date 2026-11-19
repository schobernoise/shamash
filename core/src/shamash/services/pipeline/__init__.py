from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.pipeline.service"

_EXPORTS = {
    "BLOCKED": _SERVICE,
    "BUILT": _SERVICE,
    "OFF": _SERVICE,
    "READY": _SERVICE,
    "STALE": _SERVICE,
    "STEPS": _SERVICE,
    "State": _SERVICE,
    "drawing": _SERVICE,
    "Step": _SERVICE,
    "modified": _SERVICE,
    "states": _SERVICE,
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
    from shamash.services.pipeline.service import (
        BLOCKED,
        BUILT,
        OFF,
        READY,
        STALE,
        STEPS,
        State,
        Step,
        drawing,
        modified,
        states,
    )

__all__ = sorted(_EXPORTS)
