from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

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
    "field_bounds": ("shamash.utils.decorators", "field_bounds"),
    "field_choices": ("shamash.utils.decorators", "field_choices"),
    "field_presets": ("shamash.utils.decorators", "field_presets"),
    "field_keys": ("shamash.utils.decorators", "field_keys"),
    "field_stored_unit": ("shamash.utils.decorators", "field_stored_unit"),
    "field_span": ("shamash.utils.decorators", "field_span"),
    "property_band": ("shamash.utils.decorators", "property_band"),
    "property_span": ("shamash.utils.decorators", "property_span"),
    "span": ("shamash.utils.decorators", "span"),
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
    "replace_file": ("shamash.utils.helpers", "replace_file"),
    "reference_bodies": ("shamash.utils.references", "reference_bodies"),
    "references": ("shamash.utils.references", None),
    "sources": ("shamash.utils.sources", None),
    "docs": ("shamash.utils.docs", None),
    "write_if_changed": ("shamash.utils.helpers", "write_if_changed"),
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
    from shamash.utils import autorepr, decorators, enums, helpers, schema, units
    from shamash.utils.autorepr import AutoReprMixin
    from shamash.utils.decorators import (
        PropertyMeta,
        dimension_name,
        field_backref,
        field_parent_needs,
        field_units,
        field_description,
        field_bounds,
        field_choices,
        field_presets,
        field_keys,
        field_span,
        field_stored_unit,
        property_band,
        property_span,
        span,
        parent_fields,
        provides,
        missing_required_fields,
        property_units,
        property_description,
        required_fields,
        resolve_export_unit,
    )
    from shamash.utils.helpers import replace_file, write_if_changed
    from shamash.utils.references import reference_bodies
    from shamash.utils.schema import describe_config, describe_entities

from shamash.utils.logger import (  # noqa: E402
    configure_logging,
    logger,
    parse_record,
    reporter,
)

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
    "field_bounds",
    "field_choices",
    "field_presets",
    "field_keys",
    "field_span",
    "field_stored_unit",
    "property_band",
    "reference_bodies",
    "property_span",
    "span",
    "helpers",
    "logger",
    "missing_required_fields",
    "parse_record",
    "reporter",
    "property_units",
    "property_description",
    "required_fields",
    "resolve_export_unit",
    "schema",
    "units",
]
