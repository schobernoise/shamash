from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.snapshots.service"

_EXPORTS = {
    "STEPS": _SERVICE,
    "built": _SERVICE,
    "chosen_number": _SERVICE,
    "chosen": _SERVICE,
    "current": _SERVICE,
    "folder": _SERVICE,
    "href": _SERVICE,
    "latest": _SERVICE,
    "move_into_snapshots": _SERVICE,
    "number_of": _SERVICE,
    "numbers": _SERVICE,
    "relink": _SERVICE,
    "remove_latest": _SERVICE,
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
    from shamash.services.snapshots.service import (
        STEPS,
        built,
        chosen_number,
        chosen,
        current,
        folder,
        href,
        latest,
        move_into_snapshots,
        number_of,
        numbers,
        relink,
        remove_latest,
    )

__all__ = sorted(_EXPORTS)
