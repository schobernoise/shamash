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
    "CreateService": ("shamash.services.create.service", "CreateService"),
    "InteractionService": (
        "shamash.services.interaction.service",
        "InteractionService",
    ),
    "SceneService": ("shamash.services.scene.service", "SceneService"),
    "check_parent": ("shamash.services.create.service", "check_parent"),
    "refuse_to_ask": ("shamash.services.interaction.service", "refuse_to_ask"),
    "Worldloader": ("shamash.services.world.service", "Worldloader"),
    "cartography": ("shamash.services.cartography", None),
    "formats": ("shamash.services.world.formats", None),
    "svg": ("shamash.services.cartography.svg", None),
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_path, attribute = _EXPORTS[name]
    module = importlib.import_module(module_path)
    value = module if attribute is None else getattr(module, attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:
    from shamash.services.base.service import BaseService
    from shamash.services.cartography.service import CartographyService
    from shamash.services import cartography
    from shamash.services.celestial.service import CelestialService
    from shamash.services.create.service import CreateService, check_parent
    from shamash.services.interaction.service import InteractionService, refuse_to_ask
    from shamash.services.scene.service import SceneService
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
    "Worldloader",
    "cartography",
    "check_parent",
    "formats",
    "refuse_to_ask",
    "svg",
]
