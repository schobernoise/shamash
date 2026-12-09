from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_EXPORTS = {
    "Concept": ("shamash.models.existence", "Concept"),
    "Habitable": ("shamash.models.habitability", "Habitable"),
    "Metaphysical": ("shamash.models.existence", "Metaphysical"),
    "Object": ("shamash.models.existence", "Object"),
    "Physical": ("shamash.models.existence", "Physical"),
    "Moon": ("shamash.models.stellar.moon", "Moon"),
    "Orbit": ("shamash.models.stellar.orbit", "Orbit"),
    "Planet": ("shamash.models.stellar.planet", "Planet"),
    "Galaxy": ("shamash.models.stellar.galaxy", "Galaxy"),
    "AsteroidBelt": ("shamash.models.stellar.asteroid_belt", "AsteroidBelt"),
    "Asteroid": ("shamash.models.stellar.asteroid_belt", "Asteroid"),
    "Comet": ("shamash.models.stellar.comet", "Comet"),
    "Star": ("shamash.models.stellar.star", "Star"),
    "GAS_GIANT_MASS": ("shamash.models.stellar.star", "GAS_GIANT_MASS"),
    "Atmosphere": ("shamash.models.planetary.athmosphere", "Atmosphere"),
    "Biosphere": ("shamash.models.planetary.biosphere", "Biosphere"),
    "Magnetosphere": ("shamash.models.planetary.magnetosphere", "Magnetosphere"),
    "Tectonics": ("shamash.models.planetary.tectonics", "Tectonics"),
}

_ENTITY_TYPE_NAMES = (
    "Star",
    "Planet",
    "Orbit",
    "Moon",
    "Atmosphere",
    "Biosphere",
    "Magnetosphere",
    "Tectonics",
    "Galaxy",
    "AsteroidBelt",
    "Asteroid",
    "Comet",
)


def __getattr__(name: str):
    if name == "ENTITY_TYPES":
        value = {n: __getattr__(n) for n in _ENTITY_TYPE_NAMES}
    elif name in _EXPORTS:
        module_path, attribute = _EXPORTS[name]
        value = getattr(importlib.import_module(module_path), attribute)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS) | {"ENTITY_TYPES"})


if TYPE_CHECKING:
    from shamash.models.existence import Concept, Metaphysical, Object, Physical
    from shamash.models.habitability import Habitable
    from shamash.models.stellar.galaxy import Galaxy
    from shamash.models.stellar.moon import Moon
    from shamash.models.stellar.orbit import Orbit
    from shamash.models.stellar.planet import Planet
    from shamash.models.stellar.star import Star
    from shamash.models.planetary.athmosphere import Atmosphere
    from shamash.models.planetary.biosphere import Biosphere
    from shamash.models.planetary.magnetosphere import Magnetosphere
    from shamash.models.planetary.tectonics import Tectonics
    from shamash.models.stellar.asteroid_belt import Asteroid, AsteroidBelt
    from shamash.models.stellar.comet import Comet

    ENTITY_TYPES: dict[str, type]

from shamash.models.god import god  # noqa: E402

__all__ = [
    "god",
    "ENTITY_TYPES",
    "Galaxy",
    "Star",
    "Planet",
    "Moon",
    "Orbit",
    "Metaphysical",
    "Physical",
    "Object",
    "Concept",
    "Habitable",
    "Atmosphere",
    "Biosphere",
    "Magnetosphere",
    "Tectonics",
    "AsteroidBelt",
    "Asteroid",
    "Comet",
]
