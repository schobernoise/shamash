from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.neighbourhood.service"

_EXPORTS = {
    "HOME": _SERVICE,
    "LOCAL_GROUP": _SERVICE,
    "add_local_group": _SERVICE,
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
    from shamash.services.neighbourhood.service import (
        HOME,
        LOCAL_GROUP,
        add_local_group,
    )

__all__ = sorted(_EXPORTS)
