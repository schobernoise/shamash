"""Re-exports for the services.

    import shamash as sh

    sh.services.BaseService, sh.services.Worldloader

Each service is a subpackage of the form services/<name>/service.py;
`formats` is the one module exported alongside them, holding the three
notations a serialized world is written in.

Resolution is lazy (PEP 562 `__getattr__`) — see `shamash/__init__.py`
for why. It is also what lets a model reach `sh.services.CelestialService`
from inside a function without closing the models -> services -> models cycle;
keep such access inside the function, never at model module level. Add new
exports to both `_EXPORTS` and the TYPE_CHECKING block.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_EXPORTS = {
    "BaseService": ("shamash.services.base.service", "BaseService"),
    "CelestialService": ("shamash.services.celestial.service", "CelestialService"),
    "CreateService": ("shamash.services.create.service", "CreateService"),
    "InteractionService": (
        "shamash.services.interaction.service",
        "InteractionService",
    ),
    "check_parent": ("shamash.services.create.service", "check_parent"),
    "refuse_to_ask": ("shamash.services.interaction.service", "refuse_to_ask"),
    "TerrestrialService": (
        "shamash.services.terrestrial.service",
        "TerrestrialService",
    ),
    "Worldloader": ("shamash.services.world.service", "Worldloader"),
    # A module rather than a symbol: `sh.services.formats.render(data, fmt)`.
    "formats": ("shamash.services.world.formats", None),
    # Likewise: `sh.services.terrestrial.PROJECTIONS` drives the crs verb.
    "terrestrial": ("shamash.services.terrestrial.service", None),
}


def __getattr__(name: str):
    """Import a service class, or a service module, on first access."""
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_path, attribute = _EXPORTS[name]
    module = importlib.import_module(module_path)
    value = module if attribute is None else getattr(module, attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from shamash.services.base.service import BaseService
    from shamash.services.celestial.service import CelestialService
    from shamash.services.create.service import CreateService, check_parent
    from shamash.services.interaction.service import InteractionService, refuse_to_ask
    from shamash.services.terrestrial.service import TerrestrialService
    from shamash.services.terrestrial import service as terrestrial
    from shamash.services.world.service import Worldloader
    from shamash.services.world import formats

__all__ = [
    "BaseService",
    "CelestialService",
    "CreateService",
    "InteractionService",
    "TerrestrialService",
    "Worldloader",
    "check_parent",
    "formats",
    "refuse_to_ask",
    "terrestrial",
]
