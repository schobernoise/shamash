"""Re-exports for the services.

    import mushkhushshu as mk

    mk.services.BaseService, mk.services.Worldloader

Each service is a subpackage of the form services/<name>/service.py.

Resolution is lazy (PEP 562 `__getattr__`) — see `mushkhushshu/__init__.py`
for why. It is also what lets a model reach `mk.services.CelestialService`
from inside a function without closing the models -> services -> models cycle;
keep such access inside the function, never at model module level. Add new
exports to both `_EXPORTS` and the TYPE_CHECKING block.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_EXPORTS = {
    "BaseService": ("mushkhushshu.services.base.service", "BaseService"),
    "CelestialService": ("mushkhushshu.services.celestial.service", "CelestialService"),
    "Worldloader": ("mushkhushshu.services.world.service", "Worldloader"),
}


def __getattr__(name: str):
    """Import a service class on first access."""
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_path, attribute = _EXPORTS[name]
    value = getattr(importlib.import_module(module_path), attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from mushkhushshu.services.base.service import BaseService
    from mushkhushshu.services.celestial.service import CelestialService
    from mushkhushshu.services.world.service import Worldloader

__all__ = ["BaseService", "CelestialService", "Worldloader"]
