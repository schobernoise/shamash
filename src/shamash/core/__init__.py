from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SUBMODULES = frozenset({"config", "exceptions"})


def __getattr__(name: str):
    if name not in _SUBMODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = importlib.import_module(f"{__name__}.{name}")
    globals()[name] = module
    return module


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SUBMODULES)


if TYPE_CHECKING:
    from shamash.core import config, exceptions

__all__ = ["config", "exceptions"]
