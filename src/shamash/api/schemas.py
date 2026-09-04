"""Request and response shapes for OpenAPI.

The envelope is modelled strictly and the entities are modelled loosely,
and that asymmetry is the whole design.

A world's *entities* cannot be typed here without a second source of truth
for every field on every model. The dataclasses already carry that — name,
type, SI unit, export unit, required — in `field(metadata=...)` and
`@PropertyMeta`, and a response additionally carries every property that
computed, which differs per entity type and silently omits the ones that
raised. Restating all of it in pydantic would reproduce exactly the failure
`CLAUDE.md` records for the old `EXPORT_UNITS` table: two declarations of
the same fact, drifting apart. So `Entity` allows arbitrary extra keys, and
the real per-type schema is *derived from the models at runtime* and served
by `GET /v1/schema/entities`.

What is modelled strictly is what a client cannot discover any other way:
the envelope it must wrap a world in, and the shape every error comes back
in.
"""

from __future__ import annotations

import dataclasses
from functools import cached_property
from typing import Any, Dict, List, Union

from pydantic import BaseModel, ConfigDict, Field

import shamash as sh


class Quantity(BaseModel):
    """A dimensional value plus the unit it is written in.

    The alternative to a bare number in a world file: `mass: 1.989e+30` is
    kilograms because the field says so, while `{value: 1.0, unit: MSol}`
    says it itself. The loader converts to SI on the way in and back to the
    field's preferred unit on the way out, so a response is written in the
    units a person would choose, not in the units the physics runs on.

    `unit` is a symbol from `naturedynamics.utils.units` — `MSol`, `km`,
    `Gyr`, `deg` — and is checked against the dimension the field declares,
    so `{value: 1.0, unit: km}` on a mass is rejected rather than quietly
    loaded as a kilogram.
    """

    value: float
    unit: str


class Entity(BaseModel):
    """One body, orbit or envelope in a world.

    Only `type` and `id` are fixed. `type` names a model class — the
    loadable set is `Star`, `Planet`, `Moon`, `Orbit`, `Atmosphere`,
    `Biosphere`, `Magnetosphere` — and `id` is how other entities refer to
    this one (`Planet.parent_star`, `Moon.parent_planet`), so it has to be
    stable and unique within the payload.

    Everything else is that type's own fields, as a plain number already in
    SI, a dimensionless value, or a `Quantity`. A response carries the
    computed properties too. `GET /v1/schema/entities` is the authority on
    what a given type accepts.
    """

    model_config = ConfigDict(extra="allow")

    # Typing the extras rather than leaving them bare `Any` is what puts
    # Quantity into the OpenAPI components at all — nothing else references
    # it, and a generated client with no name for `{value, unit}` would
    # miss the one shape that appears on nearly every field. The union is
    # wide on purpose: this documents, it does not validate. The loader
    # never sees a pydantic object, because the handler reads the raw body
    # and parses it itself.
    __pydantic_extra__: Dict[
        str, Union[Quantity, float, bool, str, List[Any], Dict[str, Any], None]
    ]

    type: str = Field(description="The model class this entry builds.")
    id: str = Field(description="Unique within the payload; how others refer to it.")


class World(BaseModel):
    """A named collection of entities. There is no container class behind
    this — entities are registered in a flat registry and reference each
    other by id — so `entities` is a list, not a mapping keyed by type.
    Two stars in one world would collide as mapping keys, which is exactly
    the bug the list shape fixed.
    """

    name: str = "Universe"
    description: str = ""
    entities: List[Entity]


class WorldEnvelope(BaseModel):
    """The top-level `{world: ...}` wrapper, in both directions.

    A response is the same shape as a request, which is what lets a
    computed world be edited and posted straight back.
    """

    world: World

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "world": {
                    "name": "Sol",
                    "description": "One star, one planet.",
                    "entities": [
                        {
                            "type": "Star",
                            "id": "sol",
                            "name": "Sol",
                            "mass": {"value": 1.0, "unit": "MSol"},
                            "orbit": "sol_orbit",
                        },
                        {
                            "type": "Orbit",
                            "id": "sol_orbit",
                            "parent_celestial_object": "sol",
                            "orbital_distance": {"value": 1.0, "unit": "ASol"},
                            "eccentricity": 0.0167,
                        },
                    ],
                }
            }
        }
    )


class ConfigEnvelope(BaseModel):
    """The `{config: ...}` wrapper `GET`/`PUT /v1/settings` use.

    Loosely typed for the same reason `Entity` is: `Settings.Config`'s
    fields are the source of truth, and `GET /v1/schema/config` derives
    the real per-field schema from them at request time.
    """

    config: Dict[str, float]


class ErrorDetail(BaseModel):
    """The `error` object every failure carries."""

    message: str = Field(description="Human-readable, and safe to show a user.")
    code: str = Field(
        description="Stable identifier to branch on: MALFORMED_WORLD, "
        "INVALID_UNIT, MISSING_REQUIRED_FIELD, UNKNOWN_ENTITY_TYPE, ..."
    )
    category: int = Field(
        description="Application error category (1000 application / 2000 "
        "calculation / 3000 space-time). For log correlation, not for HTTP."
    )
    status: int = Field(description="The HTTP status, repeated in the body.")
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Machine-readable context — which entity, which field, "
        "which position in the payload.",
    )


class ErrorResponse(BaseModel):
    """The body of every 4xx and 5xx this API produces."""

    error: ErrorDetail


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

    The authority on what a world payload may contain, and the reason
    `Entity` above is deliberately untyped: this is generated from the
    dataclass fields and `@PropertyMeta` annotations themselves, so it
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
    same reasoning as `describe_entities`: the Settings page renders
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
