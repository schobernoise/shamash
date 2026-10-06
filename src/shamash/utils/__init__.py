"""Re-exports for the shared utilities.

    import shamash as sh

    sh.utils.units.MassUnit, sh.utils.decorators.PropertyMeta, sh.logger

Both the submodules and the handful of symbols worth a shortcut are exposed;
unit enums keep their own namespace at `sh.utils.units` rather than being
flattened in here.

`logger` is the shared *object*, not `utils/logger.py`, and it is the one name
bound *eagerly*, at the bottom of this file. Anything importing
`shamash.utils.logger` by module path makes the import machinery bind that
module as this package's `logger` attribute — and a present attribute means
`__getattr__` never fires, so a lazy entry would hand back the module and
`logger.info()` would fail with AttributeError rather than ImportError, far
from the cause. Binding it here wins the name back once and for all (the
machinery sets a parent attribute only on a submodule's first load).
`utils/logger.py` only reads `core.config`, so this costs no cycle. Same trap
as `god` in `shamash.models`.

Resolution is lazy (PEP 562 `__getattr__`) — see `shamash/__init__.py`
for why. Add new exports to both `_EXPORTS` and the TYPE_CHECKING block.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

# name -> (module path, attribute); a None attribute means the module itself.
_EXPORTS = {
    "autorepr": ("shamash.utils.autorepr", None),
    "decorators": ("shamash.utils.decorators", None),
    "enums": ("shamash.utils.enums", None),
    "helpers": ("shamash.utils.helpers", None),
    "schema": ("shamash.utils.schema", None),
    "units": ("shamash.utils.units", None),
    "AutoReprMixin": ("shamash.utils.autorepr", "AutoReprMixin"),
    "PropertyMeta": ("shamash.utils.decorators", "PropertyMeta"),
    "dimension_name": ("shamash.utils.decorators", "dimension_name"),
    "field_backref": ("shamash.utils.decorators", "field_backref"),
    "field_parent_needs": ("shamash.utils.decorators", "field_parent_needs"),
    "field_units": ("shamash.utils.decorators", "field_units"),
    "parent_fields": ("shamash.utils.decorators", "parent_fields"),
    "provides": ("shamash.utils.decorators", "provides"),
    "field_description": ("shamash.utils.decorators", "field_description"),
    "missing_required_fields": (
        "shamash.utils.decorators",
        "missing_required_fields",
    ),
    "property_units": ("shamash.utils.decorators", "property_units"),
    "property_description": ("shamash.utils.decorators", "property_description"),
    "required_fields": ("shamash.utils.decorators", "required_fields"),
    "resolve_export_unit": ("shamash.utils.decorators", "resolve_export_unit"),
    "describe_config": ("shamash.utils.schema", "describe_config"),
    "describe_entities": ("shamash.utils.schema", "describe_entities"),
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
    from shamash.utils import autorepr, decorators, enums, helpers, schema, units
    from shamash.utils.autorepr import AutoReprMixin
    from shamash.utils.decorators import (
        PropertyMeta,
        dimension_name,
        field_backref,
        field_parent_needs,
        field_units,
        field_description,
        parent_fields,
        provides,
        missing_required_fields,
        property_units,
        property_description,
        required_fields,
        resolve_export_unit,
    )
    from shamash.utils.schema import describe_config, describe_entities

# Eager, and last — see the `logger` note in the module docstring.
from shamash.utils.logger import configure_logging, logger  # noqa: E402

__all__ = [
    "AutoReprMixin",
    "PropertyMeta",
    "autorepr",
    "configure_logging",
    "decorators",
    "describe_config",
    "describe_entities",
    "enums",
    "field_units",
    "field_description",
    "helpers",
    "logger",
    "missing_required_fields",
    "property_units",
    "property_description",
    "required_fields",
    "resolve_export_unit",
    "schema",
    "units",
]
