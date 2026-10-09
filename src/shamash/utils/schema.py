from __future__ import annotations

import dataclasses
from functools import cached_property
from typing import Any, Dict

import shamash as sh


def _unit_names(units) -> Dict[str, Any]:
    if units is None:
        return {"dimension": None, "si_unit": None, "export_unit": None}
    si_unit, export_unit = units
    entry: Dict[str, Any] = {
        "dimension": sh.utils.dimension_name(si_unit),
        "si_unit": si_unit.value,
    }
    if callable(export_unit):
        entry["export_unit"] = None
        entry["export_unit_is_context_dependent"] = True
    else:
        entry["export_unit"] = (export_unit or si_unit).value
    return entry


def describe_entities() -> Dict[str, Any]:
    entities: Dict[str, Any] = {}
    for type_name, cls in sorted(sh.models.ENTITY_TYPES.items()):
        required = sh.utils.required_fields(cls)
        fields = []
        for f in dataclasses.fields(cls):
            if f.name == "_id":
                continue
            fields.append(
                {
                    "name": f.name,
                    "required": f.name in required,
                    "description": sh.utils.field_description(f),
                    **_unit_names(sh.utils.field_units(f)),
                }
            )

        computed, seen = [], set()
        for klass in cls.__mro__:
            for name, attr in vars(klass).items():
                if name in seen or name.startswith("_"):
                    continue
                if isinstance(attr, (property, cached_property)):
                    seen.add(name)
                    computed.append(
                        {
                            "name": name,
                            "description": sh.utils.property_description(cls, name),
                            **_unit_names(sh.utils.property_units(cls, name)),
                        }
                    )

        entities[type_name] = {
            "fields": fields,
            "computed": sorted(computed, key=lambda entry: entry["name"]),
        }
    return {"entities": entities}


def describe_config() -> Dict[str, Any]:
    fields = []
    for f in dataclasses.fields(sh.settings.Config):
        fields.append(
            {
                "name": f.name,
                "type": "int" if f.type is int else "float",
                "default": f.default,
                "description": sh.utils.field_description(f),
            }
        )
    return {"fields": fields}
