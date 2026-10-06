"""The per-type schema of a world, derived from the models at runtime.

The dataclasses already carry everything a client needs to know about a
field -- name, SI unit, export unit, required, description -- in
`field(metadata=...)` and `@PropertyMeta`. Restating any of it in a second
place would reproduce exactly the failure `CLAUDE.md` records for the old
`EXPORT_UNITS` table: two declarations of the same fact, drifting apart. So
the schema is read off the classes instead, and a server or a form builder
renders straight from it.
"""

from __future__ import annotations

import dataclasses
from functools import cached_property
from typing import Any, Dict

import shamash as sh


def _unit_names(units) -> Dict[str, Any]:
    """Describe a (si_unit, export_unit) pair for a schema entry.

    A `None` pair means the value is dimensionless — albedo, eccentricity,
    a colour, a boolean, an id — and exports as a plain number or string
    rather than a `Quantity`.

    An `export_unit` may be a *callable* of the entity rather than a unit
    member, for the one case where the natural unit depends on what the
    entity relates to: an orbit around a star reads in ASol, the same orbit
    around a planet in km. There is no entity to resolve it against at
    schema time, so it is reported as context-dependent rather than
    guessed at — naming one of the two would be wrong half the time.
    """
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
    """The per-type input and output schema, derived from the models.

    The authority on what a world payload may contain: this is generated
    from the dataclass fields and `@PropertyMeta` annotations themselves, so it
    cannot drift from what the loader accepts and the exporter produces.
    A form builder can render straight from it.

    `fields` are what a request may set — `required` marks the ones an
    entity cannot be derived without. `computed` are the properties a
    response carries back and a request cannot set; a re-posted response
    is still valid because the loader ignores keys that are not fields.

    Property *units* are read off the class, so nothing here constructs an
    entity or evaluates a property — an important difference from the
    export path, which can only find out that a property raises by calling
    it.
    """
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
    """The `Settings.Config` schema, derived from its dataclass fields --
    same reasoning as `describe_entities`: a settings form renders
    straight from this rather than hardcoding a field list that would
    drift the moment a new setting is added.
    """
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
