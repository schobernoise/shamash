from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_EXPORTS = {
    "BaseService": ("shamash.services.base.service", "BaseService"),
    "BuildService": ("shamash.services.build.service", "BuildService"),
    "CartographyService": (
        "shamash.services.cartography.service",
        "CartographyService",
    ),
    "CelestialService": ("shamash.services.celestial.service", "CelestialService"),
    "ClimateService": ("shamash.services.climate.service", "ClimateService"),
    "CreateService": ("shamash.services.create.service", "CreateService"),
    "DesertService": ("shamash.services.deserts.service", "DesertService"),
    "TextureService": ("shamash.services.texture.service", "TextureService"),
    "EditService": ("shamash.services.edit.service", "EditService"),
    "ErosionService": ("shamash.services.erosion.service", "ErosionService"),
    "HydrologyService": ("shamash.services.hydrology.service", "HydrologyService"),
    "NetworkService": ("shamash.services.networks.service", "NetworkService"),
    "InteractionService": (
        "shamash.services.interaction.service",
        "InteractionService",
    ),
    "SceneService": ("shamash.services.scene.service", "SceneService"),
    "SolveService": ("shamash.services.solve.service", "SolveService"),
    "TectonicsService": ("shamash.services.tectonics.service", "TectonicsService"),
    "TerrainService": ("shamash.services.terrain.service", "TerrainService"),
    "check_parent": ("shamash.services.create.service", "check_parent"),
    "check_placement": ("shamash.services.create.service", "check_placement"),
    "coerce": ("shamash.services.create.service", "coerce"),
    "legal_parent_types": ("shamash.services.create.service", "legal_parent_types"),
    "refuse_to_ask": ("shamash.services.interaction.service", "refuse_to_ask"),
    "Worldloader": ("shamash.services.world.service", "Worldloader"),
    "WorldFile": ("shamash.services.world.file", "WorldFile"),
    "build": ("shamash.services.build", None),
    "cartography": ("shamash.services.cartography", None),
    "formats": ("shamash.services.world.formats", None),
    "svg": ("shamash.services.cartography.svg", None),
    "templates": ("shamash.services.cartography.templates", None),
    "psd": ("shamash.services.cartography.psd", None),
    "photoshop": ("shamash.services.cartography.photoshop", None),
    "tectonics": ("shamash.services.tectonics", None),
    "climate": ("shamash.services.climate", None),
    "terrain": ("shamash.services.terrain", None),
    "hydrology": ("shamash.services.hydrology", None),
    "erosion": ("shamash.services.erosion", None),
    "areas": ("shamash.services.areas", None),
    "deserts": ("shamash.services.deserts", None),
    "texture": ("shamash.services.texture", None),
    "networks": ("shamash.services.networks", None),
    "snapshots": ("shamash.services.snapshots", None),
    "export": ("shamash.services.export", None),
    "imports": ("shamash.services.imports", None),
    "presets": ("shamash.services.presets", None),
    "lenses": ("shamash.services.lenses", None),
    "neighbourhood": ("shamash.services.neighbourhood", None),
    "pipeline": ("shamash.services.pipeline", None),
    "previews": ("shamash.services.previews", None),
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
    from shamash.services.build.service import BuildService
    from shamash.services import build
    from shamash.services.cartography.service import CartographyService
    from shamash.services import cartography
    from shamash.services import imports
    from shamash.services import presets
    from shamash.services.celestial.service import CelestialService
    from shamash.services.climate.service import ClimateService
    from shamash.services.create.service import (
        CreateService,
        check_parent,
        check_placement,
        coerce,
        legal_parent_types,
    )
    from shamash.services.edit.service import EditService
    from shamash.services.world.file import WorldFile
    from shamash.services.interaction.service import InteractionService, refuse_to_ask
    from shamash.services.scene.service import SceneService
    from shamash.services.solve.service import SolveService
    from shamash.services.tectonics.service import TectonicsService
    from shamash.services.terrain.service import TerrainService
    from shamash.services import tectonics
    from shamash.services import (
        areas,
        climate,
        deserts,
        erosion,
        hydrology,
        texture,
        networks,
        terrain,
        snapshots,
        export,
    )
    from shamash.services.networks.service import NetworkService
    from shamash.services.deserts.service import DesertService
    from shamash.services.texture.service import TextureService
    from shamash.services.erosion.service import ErosionService
    from shamash.services.hydrology.service import HydrologyService
    from shamash.services.world.service import Worldloader
    from shamash.services.world import formats
    from shamash.services.cartography import svg, templates
    from shamash.services.cartography import photoshop, psd

__all__ = [
    "BaseService",
    "BuildService",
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
    "check_placement",
    "formats",
    "refuse_to_ask",
    "photoshop",
    "psd",
    "svg",
    "templates",
    "tectonics",
]
