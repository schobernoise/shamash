"""Re-exports for the core package.

    import mushkhushshu as mk

    mk.core.exceptions.EntityDoesNotExistError, mk.settings

`config` and `exceptions` are exposed as submodules so `mk.core.<name>`
resolves without anyone importing them by path first. The `settings`
singleton in `core/config.py` is hoisted to `mk.settings`.

Resolution is lazy (PEP 562 `__getattr__`) — see `mushkhushshu/__init__.py`
for why.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SUBMODULES = frozenset({"config", "exceptions"})


def __getattr__(name: str):
    """Import a core submodule on first access."""
    if name not in _SUBMODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = importlib.import_module(f"{__name__}.{name}")
    globals()[name] = module
    return module


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SUBMODULES)


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from mushkhushshu.core import config, exceptions

__all__ = ["config", "exceptions"]
