"""Mushkhushshu — a physically-modelled worldbuilding toolbox.

Modules inside this package reach each other through one aliased import::

    import mushkhushshu as mk

    class Star(mk.models.Object):
        mass: float = field(metadata={"si_unit": mk.utils.units.MassUnit.KG})

so nothing has to spell the package name more than once per file. The three
singletons everything wants — `god`, `logger`, `settings` — are hoisted to the
top level, since `mk.god` reads better than `mk.models.god` and sidesteps the
module/object shadowing trap described in `models/__init__.py`.

Resolution is deliberately lazy (PEP 562 `__getattr__`), not a set of eager
`from . import models` lines. A leaf module's *class body* asks for names
through `mk.` — base classes, field metadata, decorators — and that happens
while the package that owns the leaf is still importing. Eager re-exports here
would hand those class bodies a half-initialised package; resolving on first
attribute access instead lets every `__init__` finish before anything is asked
of it. The same laziness is why a model may now touch `mk.services...` inside a
function without closing the old models -> services -> models cycle.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from .__version__ import __version__

__author__ = "Fabian Schober"

_SUBPACKAGES = frozenset(
    {"cli", "core", "models", "naturedynamics", "services", "utils"}
)
# Read through the owning *package*, not the leaf module: `mushkhushshu.models`
# and `mushkhushshu.utils` bind `god` and `logger` to the singletons over the
# same-named modules, and importing a leaf by path here would re-open exactly
# the shadowing hole those two packages close.
_SINGLETONS = {
    "god": ("mushkhushshu.models", "god"),
    "logger": ("mushkhushshu.utils", "logger"),
    "settings": ("mushkhushshu.core.config", "settings"),
}


def __getattr__(name: str):
    """Import a subpackage or singleton on first access, then cache it."""
    if name in _SUBPACKAGES:
        value = importlib.import_module(f"{__name__}.{name}")
    elif name in _SINGLETONS:
        module_path, attribute = _SINGLETONS[name]
        value = getattr(importlib.import_module(module_path), attribute)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    # Caching into globals() also re-binds over whatever the import machinery
    # attached under the same name — see the shadowing note in utils/__init__.
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SUBPACKAGES | set(_SINGLETONS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from mushkhushshu import cli, core, models, naturedynamics, services, utils
    from mushkhushshu.core.config import settings
    from mushkhushshu.models.god import god
    from mushkhushshu.utils.logger import logger

__all__ = [
    "__version__",
    "__author__",
    "cli",
    "core",
    "god",
    "logger",
    "models",
    "naturedynamics",
    "services",
    "settings",
    "utils",
]
