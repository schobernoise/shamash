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
    "CartographyService": (
        "shamash.services.cartography.service",
        "CartographyService",
    ),
    "CelestialService": ("shamash.services.celestial.service", "CelestialService"),
    "ClimateService": ("shamash.services.climate.service", "ClimateService"),
    "CreateService": ("shamash.services.create.service", "CreateService"),
    "InteractionService": (
        "shamash.services.interaction.service",
        "InteractionService",
    ),
    "SceneService": ("shamash.services.scene.service", "SceneService"),
    "TectonicsService": ("shamash.services.tectonics.service", "TectonicsService"),
    "TerrainService": ("shamash.services.terrain.service", "TerrainService"),
    "check_parent": ("shamash.services.create.service", "check_parent"),
    "refuse_to_ask": ("shamash.services.interaction.service", "refuse_to_ask"),
    "Worldloader": ("shamash.services.world.service", "Worldloader"),
    # Modules rather than symbols: `sh.services.formats.render(data, fmt)`,
    # `sh.services.cartography.PROJECTIONS` -- the package, see its __init__ for
    # why -- and
    # `sh.services.svg`, the layer mechanics of a map template.
    "cartography": ("shamash.services.cartography", None),
    "formats": ("shamash.services.world.formats", None),
    "svg": ("shamash.services.cartography.svg", None),
    "tectonics": ("shamash.services.tectonics", None),
    "climate": ("shamash.services.climate", None),
    "terrain": ("shamash.services.terrain", None),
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
    from shamash.services.cartography.service import CartographyService
    from shamash.services import cartography
    from shamash.services.celestial.service import CelestialService
    from shamash.services.climate.service import ClimateService
    from shamash.services.create.service import CreateService, check_parent
    from shamash.services.interaction.service import InteractionService, refuse_to_ask
    from shamash.services.scene.service import SceneService
    from shamash.services.tectonics.service import TectonicsService
    from shamash.services.terrain.service import TerrainService
    from shamash.services import tectonics
    from shamash.services import climate, terrain
    from shamash.services.world.service import Worldloader
    from shamash.services.world import formats
    from shamash.services.cartography import svg

__all__ = [
    "BaseService",
    "CartographyService",
    "CelestialService",
    "CreateService",
    "InteractionService",
    "SceneService",
    "TectonicsService",
    "TerrainService",
    "Worldloader",
    "cartography",
    "check_parent",
    "formats",
    "refuse_to_ask",
    "svg",
    "tectonics",
]
