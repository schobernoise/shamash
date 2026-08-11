"""Re-exports for the shared utilities.

    import mushkhushshu as mk

    mk.utils.units.MassUnit, mk.utils.decorators.PropertyMeta, mk.logger

Both the submodules and the handful of symbols worth a shortcut are exposed;
unit enums keep their own namespace at `mk.utils.units` rather than being
flattened in here.

`logger` is the shared *object*, not `utils/logger.py`, and it is the one name
bound *eagerly*, at the bottom of this file. Anything importing
`mushkhushshu.utils.logger` by module path makes the import machinery bind that
module as this package's `logger` attribute — and a present attribute means
`__getattr__` never fires, so a lazy entry would hand back the module and
`logger.info()` would fail with AttributeError rather than ImportError, far
from the cause. Binding it here wins the name back once and for all (the
machinery sets a parent attribute only on a submodule's first load).
`utils/logger.py` only reads `core.config`, so this costs no cycle. Same trap
as `god` in `mushkhushshu.models`.

Resolution is lazy (PEP 562 `__getattr__`) — see `mushkhushshu/__init__.py`
for why. Add new exports to both `_EXPORTS` and the TYPE_CHECKING block.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

# name -> (module path, attribute); a None attribute means the module itself.
_EXPORTS = {
    "autorepr": ("mushkhushshu.utils.autorepr", None),
    "decorators": ("mushkhushshu.utils.decorators", None),
    "enums": ("mushkhushshu.utils.enums", None),
    "helpers": ("mushkhushshu.utils.helpers", None),
    "units": ("mushkhushshu.utils.units", None),
    "AutoReprMixin": ("mushkhushshu.utils.autorepr", "AutoReprMixin"),
    "PropertyMeta": ("mushkhushshu.utils.decorators", "PropertyMeta"),
    "field_units": ("mushkhushshu.utils.decorators", "field_units"),
    "missing_required_fields": (
        "mushkhushshu.utils.decorators",
        "missing_required_fields",
    ),
    "property_units": ("mushkhushshu.utils.decorators", "property_units"),
    "required_fields": ("mushkhushshu.utils.decorators", "required_fields"),
    "resolve_export_unit": ("mushkhushshu.utils.decorators", "resolve_export_unit"),
}


def __getattr__(name: str):
    """Import a utility submodule or symbol on first access."""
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
    from mushkhushshu.utils import autorepr, decorators, enums, helpers, units
    from mushkhushshu.utils.autorepr import AutoReprMixin
    from mushkhushshu.utils.decorators import (
        PropertyMeta,
        field_units,
        missing_required_fields,
        property_units,
        required_fields,
        resolve_export_unit,
    )

# Eager, and last — see the `logger` note in the module docstring.
from mushkhushshu.utils.logger import configure_logging, logger  # noqa: E402

__all__ = [
    "AutoReprMixin",
    "PropertyMeta",
    "autorepr",
    "configure_logging",
    "decorators",
    "enums",
    "field_units",
    "helpers",
    "logger",
    "missing_required_fields",
    "property_units",
    "required_fields",
    "resolve_export_unit",
    "units",
]
