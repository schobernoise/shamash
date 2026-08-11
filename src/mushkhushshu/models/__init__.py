"""Re-exports for the domain model, so consumers reach one place.

    import mushkhushshu as mk

    mk.models.Star, mk.models.ENTITY_TYPES, mk.god

rather than reaching into each module. `ENTITY_TYPES` maps the `type` tag
used in world YAML files to the class that loads it — extend `_EXPORTS` and
`_ENTITY_TYPE_NAMES` below when a new entity type becomes loadable.

Resolution is lazy (PEP 562 `__getattr__`): the leaf modules ask this package
for their own base classes at class-body time (`class Star(mk.models.Object)`),
so this file must finish executing before it hands anything out. Eager
`from .stellar.star import Star` lines here would re-enter a half-initialised
package instead. Add new exports to both `_EXPORTS` and the TYPE_CHECKING
block, or type checkers won't see them.

`god` is the one name bound *eagerly*, at the bottom of this file, and it has
to stay that way. Importing `mushkhushshu.models.god` by module path makes the
import machinery bind that module as this package's `god` attribute — and a
present attribute means `__getattr__` never fires, so a lazy entry would hand
back the module and `god.creates()` would fail with AttributeError rather than
ImportError, far from the cause. Binding it here wins the name back once and
for all (the machinery sets a parent attribute only on a submodule's first
load). `models/god.py` imports no model leaf, so this costs no cycle.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_EXPORTS = {
    "Concept": ("mushkhushshu.models.existence", "Concept"),
    "Metaphysical": ("mushkhushshu.models.existence", "Metaphysical"),
    "Object": ("mushkhushshu.models.existence", "Object"),
    "Physical": ("mushkhushshu.models.existence", "Physical"),
    "Moon": ("mushkhushshu.models.stellar.moon", "Moon"),
    "Orbit": ("mushkhushshu.models.stellar.orbit", "Orbit"),
    "Planet": ("mushkhushshu.models.stellar.planet", "Planet"),
    "Star": ("mushkhushshu.models.stellar.star", "Star"),
}

# The `type` tag in a world YAML -> the class that loads it.
_ENTITY_TYPE_NAMES = ("Star", "Planet", "Orbit", "Moon")


def __getattr__(name: str):
    """Import an entity class, or build ENTITY_TYPES, on first access."""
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


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from mushkhushshu.models.existence import Concept, Metaphysical, Object, Physical
    from mushkhushshu.models.stellar.moon import Moon
    from mushkhushshu.models.stellar.orbit import Orbit
    from mushkhushshu.models.stellar.planet import Planet
    from mushkhushshu.models.stellar.star import Star

    ENTITY_TYPES: dict[str, type]

# Eager, and last — see the `god` note in the module docstring.
from mushkhushshu.models.god import god  # noqa: E402

__all__ = [
    "god",
    "ENTITY_TYPES",
    "Star",
    "Planet",
    "Moon",
    "Orbit",
    "Metaphysical",
    "Physical",
    "Object",
    "Concept",
]
