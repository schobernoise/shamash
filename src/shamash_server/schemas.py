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
the real per-type schema is *derived from the models at runtime*
(`sh.utils.describe_entities`, in shamash-core) and served by
`GET /v1/schema/entities`.

What is modelled strictly is what a client cannot discover any other way:
the envelope it must wrap a world in, and the shape every error comes back
in.
"""

from __future__ import annotations

from typing import Any, Dict, List, Union

from pydantic import BaseModel, ConfigDict, Field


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


class CrsEnvelope(BaseModel):
    """What `POST /v1/world:crs` answers with, unless `text/plain` is asked
    for -- then the WKT alone, exactly as `shamash crs` prints it.
    """

    entity_id: str
    projection: str
    central_meridian: float = Field(description="Degrees.")
    wkt: str = Field(description="WKT2:2019 for a sphere of the body's radius.")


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
