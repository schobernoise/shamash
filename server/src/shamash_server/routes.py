from __future__ import annotations

import asyncio
import dataclasses
import enum
import importlib.metadata
import math
from typing import Any, Dict

import yaml
import shamash as sh
import shamash.services.cartography.samples as samples
import shamash_server as srv
from fastapi import APIRouter, Depends, Header, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from starlette.exceptions import HTTPException as StarletteHTTPException

DEFAULT_MAP_WIDTH = 10000
SolvedField = enum.Enum("SolvedField", {f: f for f in sh.services.SolveService.FREE})

router = APIRouter()
v1 = APIRouter(prefix="/v1", tags=["world"])

_WORLD_CONTENT = {"application/json": {}, "application/yaml": {}}

_ERRORS: Dict[int | str, Dict[str, Any]] = {
    415: {
        "model": srv.schemas.ErrorResponse,
        "description": "Body sent as something other than JSON or YAML.",
    },
    422: {
        "model": srv.schemas.ErrorResponse,
        "description": "The world is unreadable: malformed payload, unknown "
        "entity type, missing required field, wrong-dimension unit, or a "
        "reference to an entity that isn't there.",
    },
    500: {"model": srv.schemas.ErrorResponse, "description": "Our fault."},
}

_DIAGNOSTICS = Query(
    default=False,
    description="Report the properties that could not be computed. A "
    "property that raises is normally omitted, so a world that is "
    "parseable but wrong comes back 200 with fields quietly missing. With "
    "this on, each entity also carries `_unavailable`, mapping the "
    "property name to the error it raised.",
)


_SPANS = Query(
    default=False,
    description="Also give each entity `_spans`: every field's plausible "
    "range or domain resolved for that entity, in its export unit. The "
    "entity schema has the same spans except those that depend on the "
    "entity (an orbit's around a star or a planet), which only this has.",
)


def _serialize(loader, media_type: str, spans: bool = False) -> str:
    data = loader.to_dict()
    if spans:
        for entry in data["world"]["entities"]:
            entry["_spans"] = sh.utils.schema.entity_spans(sh.god.summons(entry["id"]))
    return srv.payload.render(data, media_type)


def _compute(
    data: Dict[str, Any], media_type: str, diagnostics: bool, spans: bool = False
) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(data)
        return _serialize(loader, media_type, spans)


def _compute_file(path, media_type: str, diagnostics: bool) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load(path)
        return _serialize(loader, media_type)


@v1.post(
    "/world:compute",
    summary="Compute a world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The same world with every derivable property "
            "filled in, in the same shape it was sent — so it can be "
            "edited and posted straight back.",
        },
        **_ERRORS,
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
                "application/yaml": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
            },
        }
    },
)
async def compute_world(
    request: Request, diagnostics: bool = _DIAGNOSTICS, spans: bool = _SPANS
) -> Response:
    """Send a world, get it back computed."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(_compute, data, media_out, diagnostics, spans)
    return Response(content=text, media_type=media_out)


@v1.get(
    "/world/default",
    summary="Compute the seed world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The packaged example world, computed.",
        },
        **_ERRORS,
    },
)
async def default_world(request: Request, diagnostics: bool = _DIAGNOSTICS) -> Response:
    """The example world that ships with the package, computed."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    text = await run_in_threadpool(
        _compute_file, sh.services.BaseService.default_world_path(), media_out, diagnostics
    )
    return Response(content=text, media_type=media_out)


def _create_orbit(
    data: Dict[str, Any],
    media_type: str,
    diagnostics: bool,
    parent_id: str,
    orbit_id: str,
    semi_major_axis: float,
    eccentricity: float,
    inclination: float,
    longitude_of_periapsis: float,
    strategy: str | None,
    orbit_resonance: float | None,
) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(data)
        sh.services.CelestialService().create_single_orbit(
            parent_id,
            orbit_id,
            semi_major_axis,
            eccentricity=eccentricity,
            inclination=inclination,
            longitude_of_periapsis=longitude_of_periapsis,
            strategy=strategy,
            orbit_resonance=orbit_resonance,
        )
        return _serialize(loader, media_type)


@v1.post(
    "/world:create-orbit",
    summary="Create one orbit in a world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The submitted world with the new (or "
            "reconciled) orbit added, computed the same way "
            "`world:compute` would.",
        },
        **_ERRORS,
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
                "application/yaml": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
            },
        }
    },
)
async def create_orbit(
    request: Request,
    parent_id: str = Query(..., description="Id of the Star or Planet to orbit."),
    orbit_id: str = Query(..., description="Id for the new orbit."),
    semi_major_axis: float = Query(..., description="Metres."),
    eccentricity: float = Query(0.0),
    inclination: float = Query(0.0, description="Radians."),
    longitude_of_periapsis: float = Query(0.0, description="Radians."),
    strategy: str | None = Query(
        None,
        description="Required once `parent_id` already has orbit(s): "
        "'add', 'reuse_first', or 'regenerate'. Omit to probe for a "
        "collision -- a 422 with code ORBIT_COLLISION names the existing "
        "orbits so the caller can ask the user and retry.",
    ),
    orbit_resonance: float | None = Query(
        None,
        description="Spacing ratio used only by strategy='regenerate'. "
        "Defaults to the live default_laplace_resonance_ratio setting.",
    ),
    diagnostics: bool = _DIAGNOSTICS,
) -> Response:
    """Send a world, get it back with one orbit created around `parent_id`."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(
        _create_orbit,
        data,
        media_out,
        diagnostics,
        parent_id,
        orbit_id,
        semi_major_axis,
        eccentricity,
        inclination,
        longitude_of_periapsis,
        strategy,
        orbit_resonance,
    )
    return Response(content=text, media_type=media_out)


def _pairs(pairs: list[str], what: str) -> Dict[str, str]:
    values = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise sh.core.exceptions.MalformedWorldError(
                "{} expects KEY=VALUE, got {!r}".format(what, pair), where=what
            )
        values[key.strip()] = value
    return values


def _answering(answers: Dict[str, str]):
    def ask(questions: list) -> dict:
        unanswered = [q for q in questions if q["name"] not in answers]
        if unanswered:
            sh.services.refuse_to_ask(unanswered)
        return {q["name"]: answers[q["name"]] for q in questions}

    return ask


def _create_entity(
    data: Dict[str, Any],
    media_type: str,
    entity_type: str,
    parent_id: str | None,
    entity_id: str | None,
    values: Dict[str, str],
    answers: Dict[str, str],
) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=True)
        loader.load_data(data)
        sh.services.CreateService(ask=_answering(answers)).create(
            entity_type, parent_id, values=values, entity_id=entity_id
        )
        return _serialize(loader, media_type, spans=True)


def _add_local_group(data: Dict[str, Any], media_type: str) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=True)
        loader.load_data(data)
        sh.services.neighbourhood.add_local_group()
        return _serialize(loader, media_type, spans=True)


def _delete_entity(
    data: Dict[str, Any], media_type: str, entity_id: str, cascade: bool
) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=True)
        loader.load_data(data)
        sh.services.EditService().delete(entity_id, cascade=cascade)
        return _serialize(loader, media_type, spans=True)


_WORLD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
            },
            "application/yaml": {
                "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
            },
        },
    }
}


@v1.post(
    "/world:create",
    summary="Create one entity in a world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The submitted world with the new entity (and any "
            "orbit it needed), computed with diagnostics and spans.",
        },
        **_ERRORS,
    },
    openapi_extra=_WORLD_BODY,
)
async def create_entity(
    request: Request,
    entity_type: str = Query(..., alias="type", description="Star, Planet, Moon, ..."),
    parent: str | None = Query(None, description="Id of the parent entity."),
    entity_id: str | None = Query(
        None,
        alias="id",
        description="Id for the new entity; the next free one if omitted.",
    ),
    values: list[str] = Query(
        [],
        alias="set",
        description="KEY=VALUE, as the CLI's --set: SI unless given a unit, "
        "as in mass=1.0:MSol. Repeatable.",
    ),
    answers: list[str] = Query(
        [],
        alias="answer",
        description="NAME=ANSWER for a question a 422 ADDITIONAL_INPUT_REQUIRED "
        "asked, such as orbit=*new*. Repeatable.",
    ),
) -> Response:
    """Send a world, get it back with one entity created, as `shamash create` does."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(
        _create_entity,
        data,
        media_out,
        entity_type,
        parent,
        entity_id,
        _pairs(values, "set"),
        _pairs(answers, "answer"),
    )
    return Response(content=text, media_type=media_out)


@v1.post(
    "/world:local-group",
    summary="Add the Local Group to a world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The submitted world with every Local Group galaxy "
            "whose id is free, and every star without a galaxy in the Milky "
            "Way, computed with diagnostics and spans.",
        },
        **_ERRORS,
    },
    openapi_extra=_WORLD_BODY,
)
async def add_local_group(request: Request) -> Response:
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(_add_local_group, data, media_out)
    return Response(content=text, media_type=media_out)


@v1.post(
    "/world:delete",
    summary="Delete one entity from a world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The submitted world without the entity (and, with "
            "cascade, everything that depended on it), computed with "
            "diagnostics and spans.",
        },
        **_ERRORS,
    },
    openapi_extra=_WORLD_BODY,
)
async def delete_entity(
    request: Request,
    entity_id: str = Query(..., alias="id"),
    cascade: bool = Query(
        False,
        description="Also delete what depends on it. Without, an entity with "
        "dependents is a 422 ENTITY_HAS_DEPENDENTS naming them.",
    ),
) -> Response:
    """Send a world, get it back without one entity, as `shamash delete` does."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(_delete_entity, data, media_out, entity_id, cascade)
    return Response(content=text, media_type=media_out)


def _crs(
    data: Dict[str, Any], entity_id: str, projection: str, central_meridian: float
) -> str:
    with sh.god.scope():
        sh.services.Worldloader().load_data(data)
        return sh.services.CartographyService().crs(
            entity_id, projection, central_meridian
        )


@v1.post(
    "/world:crs",
    summary="A coordinate reference system for a body's surface",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.CrsEnvelope,
            "content": {**_WORLD_CONTENT, srv.payload.TEXT: {}},
            "description": "WKT2:2019 for a sphere of the body's radius, in "
            "an envelope -- or, with `Accept: text/plain`, the WKT alone, "
            "byte-identical to `shamash crs`. Errors stay JSON either way.",
        },
        **_ERRORS,
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
                "application/yaml": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
            },
        }
    },
)
async def world_crs(
    request: Request,
    entity_id: str = Query(
        ..., description="A Star, Planet or Moon in the submitted world."
    ),
    projection: str = Query(
        "geographic",
        description="geographic is latitude/longitude; the rest are projected, in metres.",
        json_schema_extra={"enum": list(sh.services.cartography.PROJECTIONS)},
    ),
    central_meridian: float = Query(
        0.0,
        description="Degrees. The polar projections refuse anything but 0.",
    ),
) -> Response:
    """Send a world, get back the CRS of one body in it."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(
        request.headers.get("accept"), plain_text=True
    )
    data = srv.payload.parse(await request.body(), media_in)
    wkt = await run_in_threadpool(_crs, data, entity_id, projection, central_meridian)
    if media_out == srv.payload.TEXT:
        return Response(content=wkt + "\n", media_type="text/plain; charset=utf-8")
    body = {
        "entity_id": entity_id,
        "projection": projection,
        "central_meridian": central_meridian,
        "wkt": wkt,
    }
    return Response(content=srv.payload.render(body, media_out), media_type=media_out)


_LENS_OPTIONS = {
    "tides": {"moon", "moment"},
    "calendar": {"moon", "moment", "kind", "year_start", "year"},
}


def _lens(
    data: Dict[str, Any], entity_id: str, lens: str, options: Dict[str, Any]
) -> Dict[str, Any]:
    known = sh.services.lenses.LENSES
    if lens not in known:
        raise srv.errors.InvalidLensError(
            lens, entity_id, "no lens {!r}; there are {}".format(lens, ", ".join(known))
        )
    wanted, compute = known[lens]
    refused = sorted(options.keys() - _LENS_OPTIONS.get(lens, set()))
    if refused:
        raise srv.errors.InvalidLensError(
            lens, entity_id, "the {} lens takes no {}".format(lens, ", ".join(refused))
        )
    with sh.god.scope():
        sh.services.Worldloader().load_data(data)
        entity = sh.god.summons(entity_id)
        if type(entity).__name__ != wanted:
            raise srv.errors.InvalidLensError(
                lens,
                entity_id,
                "the {} lens takes a {}; {} is a {}".format(
                    lens, wanted, entity_id, type(entity).__name__
                ),
            )
        return {"lens": lens, "entity_id": entity_id, **compute(entity_id, **options)}


@v1.post(
    "/world:lens",
    summary="A lens on one entity: data assembled from several objects",
    response_class=Response,
    responses={200: {"content": _WORLD_CONTENT}, **_ERRORS},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
                "application/yaml": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
            },
        }
    },
)
async def world_lens(
    request: Request,
    entity_id: str = Query(..., description="The entity the lens looks at."),
    lens: str = Query(
        ...,
        description="seasons (a Planet: insolation by latitude over the year) or "
        "plant-colour (a Biosphere: its star's light at the top of the "
        "atmosphere and the surface, and the leaves' reflectance), climate (a "
        "Planet: its temperatures by latitude), tides (a Planet: the water's "
        "height at a spot on the equator over a month), calendar (a Planet: "
        "one year of its calendar, with the seasons, moons and eclipses in it) "
        "or life (a planet's Biosphere: which limits of cells, animals and "
        "humans the planet keeps).",
        json_schema_extra={"enum": list(sh.services.lenses.LENSES)},
    ),
    moon: str | None = Query(
        None,
        description="tides, calendar: the moon whose month counts; without it "
        "the one raising the largest tide.",
    ),
    moment: float | None = Query(
        None,
        allow_inf_nan=False,
        description="tides, calendar: seconds after the epoch, when it is "
        "midnight, the spring equinox and every moon is new.",
    ),
    kind: str | None = Query(
        None, description="calendar: solar (the default), lunar or lunisolar."
    ),
    year_start: str | None = Query(
        None,
        description="calendar: winter_solstice, spring_equinox, summer_solstice "
        "or autumn_equinox; lunar and lunisolar take nm_winter_solstice or "
        "nm_spring_equinox, the first new moon after it.",
    ),
    year: int | None = Query(
        None,
        ge=1,
        le=9999,
        description="calendar: the year, from 1; without it the one the moment "
        "falls in, or 1 if that is not within 1 to 9999.",
    ),
) -> Response:
    """Send a world, get back the arrays a lens draws: too large to send with every compute."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    given = {
        "moon": moon,
        "moment": moment,
        "kind": kind,
        "year_start": year_start,
        "year": year,
    }
    options = {name: value for name, value in given.items() if value is not None}
    body = await run_in_threadpool(_lens, data, entity_id, lens, options)
    return Response(content=srv.payload.render(body, media_out), media_type=media_out)


def _solve(data: Dict[str, Any], entity_id: str, free: str, mean: float, runs: int) -> Dict[str, Any]:
    with sh.god.scope():
        loader = sh.services.Worldloader()
        loader.load_data(data)
        entity = sh.god.summons(entity_id)
        if not isinstance(entity, sh.models.Planet):
            raise srv.errors.InvalidLensError(
                "climate",
                entity_id,
                "only a Planet has a mean to solve for; {} is a {}".format(
                    entity_id, type(entity).__name__
                ),
            )
        zero = sh.utils.units.convert(
            0.0, sh.utils.units.TemperatureUnit.C, sh.utils.units.TemperatureUnit.K
        )
        solved_id, value, means = sh.services.SolveService().nearest(
            entity_id, mean + zero, free, runs=runs
        )
        solved = next(
            e for e in loader.to_dict()["world"]["entities"] if e["id"] == solved_id
        )
        return {
            "entity_id": solved_id,
            "field": free,
            "value": solved[free],
            "global_mean": means[value] - zero,
        }


@v1.post(
    "/world:solve",
    summary="One field moved until a planet has a mean temperature",
    response_class=Response,
    responses={200: {"content": _WORLD_CONTENT}, **_ERRORS},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
                "application/yaml": {
                    "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
                },
            },
        }
    },
)
async def world_solve(
    request: Request,
    entity_id: str = Query(..., description="A Planet in the submitted world."),
    free: SolvedField = Query(..., description="The field that moves."),
    mean: float = Query(
        ..., gt=-273.15, le=5000, description="The Climate lens's mean to reach, in °C."
    ),
    runs: int = Query(
        12, ge=1, le=30, description="How often the lens may be computed."
    ),
) -> Response:
    """Send a world, get back the field's value and the mean it gives: the nearest one found."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    body = await run_in_threadpool(_solve, data, entity_id, free.value, mean, runs)
    return Response(content=srv.payload.render(body, media_out), media_type=media_out)


@v1.get(
    "/schema/entities",
    tags=["meta"],
    summary="What each entity type accepts and returns",
    response_class=Response,
    responses={
        200: {
            "content": _WORLD_CONTENT,
            "description": "Per-type fields and computed properties, with "
            "units and which fields are required.",
        }
    },
)
def entity_schema(request: Request) -> Response:
    """The per-type schema, derived from the models themselves."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=srv.payload.render(sh.utils.describe_entities(), media_out),
        media_type=media_out,
    )


@v1.get(
    "/schema/main-sequence",
    tags=["meta"],
    summary="The main sequence, for an HR diagram",
    response_class=Response,
    responses={
        200: {
            "content": _WORLD_CONTENT,
            "description": "Stars over Star's mass span as the model computes "
            "them at the given age, and cited reference stars.",
        }
    },
)
def main_sequence(
    request: Request,
    age: float = Query(4.6, ge=0, description="The stars' age in Gyr."),
) -> Response:
    """Temperature, luminosity, class and colour of a star of each mass."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=srv.payload.render(sh.utils.schema.main_sequence(age), media_out),
        media_type=media_out,
    )


@v1.get(
    "/schema/config",
    tags=["meta"],
    summary="What the Settings page can edit",
    response_class=Response,
    responses={
        200: {
            "content": _WORLD_CONTENT,
            "description": "Per-field name, type ('int'/'float') and "
            "default, derived from Settings.Config.",
        }
    },
)
def config_schema(request: Request) -> Response:
    """The Settings.Config schema, derived from the dataclass itself."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=srv.payload.render(sh.utils.describe_config(), media_out),
        media_type=media_out,
    )


_STORAGE_ERRORS: Dict[int | str, Dict[str, Any]] = {
    404: {
        "model": srv.schemas.ErrorResponse,
        "description": "No such world or revision (code WORLD_NOT_FOUND).",
    },
    503: {
        "model": srv.schemas.ErrorResponse,
        "description": "Storage is off (STORAGE_DISABLED: SHAMASH_DATABASE_URL "
        "unset) or the database is down (STORAGE_UNAVAILABLE).",
    },
    500: _ERRORS[500],
}

_SAVE_ERRORS: Dict[int | str, Dict[str, Any]] = {
    **_ERRORS,
    **_STORAGE_ERRORS,
    409: {
        "model": srv.schemas.ErrorResponse,
        "description": "Another save took this revision number first "
        "(code REVISION_CONFLICT).",
    },
}

_WORLD_ID = Path(ge=1, le=2**63 - 1, description="The id a save returned.")
_REVISION = Path(ge=1, le=2**31 - 1, description="A revision number, from 1.")

_WORLD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
            },
            "application/yaml": {
                "schema": {"$ref": "#/components/schemas/WorldEnvelope"}
            },
        },
    }
}


def _create(data: Dict[str, Any]) -> Dict[str, Any]:
    _compute(data, srv.payload.JSON, False)
    return srv.storage.create_world(data)


def _append(world_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
    _compute(data, srv.payload.JSON, False)
    return srv.storage.append_revision(world_id, data)


def _open(
    world_id: int, number: int | None, media_type: str, diagnostics: bool
) -> tuple[int, str]:
    revision, document = srv.storage.read_revision(world_id, number)
    return revision, _compute(document, media_type, diagnostics)


async def _saved_response(request: Request, save, *args) -> Response:
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    saved = await run_in_threadpool(save, *args, data)
    return Response(
        content=srv.payload.render(saved, media_out),
        media_type=media_out,
        status_code=201,
    )


async def _opened_response(
    request: Request, world_id: int, number: int | None, diagnostics: bool
) -> Response:
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    revision, text = await run_in_threadpool(
        _open, world_id, number, media_out, diagnostics
    )
    return Response(
        content=text,
        media_type=media_out,
        headers={"Shamash-Revision": str(revision)},
    )


@v1.post(
    "/worlds",
    tags=["worlds"],
    summary="Store a new world",
    status_code=201,
    response_class=Response,
    responses={
        201: {
            "model": srv.schemas.SavedWorld,
            "content": _WORLD_CONTENT,
            "description": "Stored as revision 1 of a new world.",
        },
        **_SAVE_ERRORS,
    },
    openapi_extra=_WORLD_BODY,
)
async def create_stored_world(request: Request) -> Response:
    """Store a world; it is computed first, and an unreadable one is refused."""
    return await _saved_response(request, _create)


@v1.get(
    "/worlds",
    tags=["worlds"],
    summary="List stored worlds",
    response_class=Response,
    responses={
        200: {"model": srv.schemas.WorldList, "content": _WORLD_CONTENT},
        503: _STORAGE_ERRORS[503],
        500: _ERRORS[500],
    },
)
async def list_stored_worlds(request: Request) -> Response:
    """Every stored world, most recently saved first."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    worlds = await run_in_threadpool(srv.storage.list_worlds)
    return Response(
        content=srv.payload.render({"worlds": worlds}, media_out),
        media_type=media_out,
    )


@v1.get(
    "/worlds/{world_id}",
    tags=["worlds"],
    summary="Open a stored world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The latest revision, computed: the same body "
            "`world:compute` returns for it. The `Shamash-Revision` header "
            "names the revision.",
        },
        **_ERRORS,
        **_STORAGE_ERRORS,
    },
)
async def open_stored_world(
    request: Request, world_id: int = _WORLD_ID, diagnostics: bool = _DIAGNOSTICS
) -> Response:
    """The latest revision of a stored world, computed."""
    return await _opened_response(request, world_id, None, diagnostics)


@v1.delete(
    "/worlds/{world_id}",
    tags=["worlds"],
    summary="Delete a stored world",
    status_code=204,
    response_class=Response,
    responses={204: {"description": "Gone, with every revision."}, **_STORAGE_ERRORS},
)
async def delete_stored_world(world_id: int = _WORLD_ID) -> Response:
    """Delete a world and all its revisions."""
    await run_in_threadpool(srv.storage.delete_world, world_id)
    return Response(status_code=204)


@v1.get(
    "/worlds/{world_id}/revisions",
    tags=["worlds"],
    summary="List a world's revisions",
    response_class=Response,
    responses={
        200: {"model": srv.schemas.RevisionList, "content": _WORLD_CONTENT},
        **_STORAGE_ERRORS,
    },
)
async def list_stored_revisions(
    request: Request, world_id: int = _WORLD_ID
) -> Response:
    """Every revision of a world, oldest first."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    revisions = await run_in_threadpool(srv.storage.list_revisions, world_id)
    return Response(
        content=srv.payload.render({"revisions": revisions}, media_out),
        media_type=media_out,
    )


@v1.post(
    "/worlds/{world_id}/revisions",
    tags=["worlds"],
    summary="Save a new revision",
    status_code=201,
    response_class=Response,
    responses={
        201: {
            "model": srv.schemas.SavedWorld,
            "content": _WORLD_CONTENT,
            "description": "Stored as the world's next revision.",
        },
        **_SAVE_ERRORS,
    },
    openapi_extra=_WORLD_BODY,
)
async def save_stored_revision(request: Request, world_id: int = _WORLD_ID) -> Response:
    """Append a revision; it is computed first, and an unreadable one is refused."""
    return await _saved_response(request, _append, world_id)


@v1.get(
    "/worlds/{world_id}/revisions/{number}",
    tags=["worlds"],
    summary="Open one revision",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "That revision, computed.",
        },
        **_ERRORS,
        **_STORAGE_ERRORS,
    },
)
async def open_stored_revision(
    request: Request,
    world_id: int = _WORLD_ID,
    number: int = _REVISION,
    diagnostics: bool = _DIAGNOSTICS,
) -> Response:
    """One revision of a stored world, computed."""
    return await _opened_response(request, world_id, number, diagnostics)


def _config_dict() -> Dict[str, Any]:
    return dataclasses.asdict(sh.settings.config)


@v1.get(
    "/settings",
    tags=["meta"],
    summary="The live simulation settings",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.ConfigEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The current Settings.Config, as loaded from "
            "SHAMASH_CONFIG_PATH (or the dataclass defaults, if nothing "
            "has been saved yet).",
        }
    },
)
def get_settings(request: Request) -> Response:
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=srv.payload.render({"config": _config_dict()}, media_out),
        media_type=media_out,
    )


_INT_FIELDS = {"default_moon_orbit_slots"}


def _validate_config(payload: Dict[str, Any]) -> Dict[str, float]:
    fields = {f.name: f for f in dataclasses.fields(sh.settings.Config)}
    known = set(fields)
    problems = []
    clean: Dict[str, float] = {}
    for name, value in payload.items():
        if name not in known:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append(f"'{name}': expected a number, got {type(value).__name__}")
            continue
        if not math.isfinite(value):
            problems.append(f"'{name}': must be finite")
            continue
        choices = sh.utils.field_choices(fields[name])
        if choices:
            allowed = [choice for choice, _ in choices]
            if value not in allowed:
                problems.append(f"'{name}': must be one of {', '.join(map(str, allowed))}")
                continue
            clean[name] = allowed[allowed.index(value)]
            continue
        if name in _INT_FIELDS:
            if value != int(value) or value < 1:
                problems.append(f"'{name}': must be a positive integer")
                continue
            value = int(value)
        elif value <= 0:
            problems.append(f"'{name}': must be greater than 0")
            continue
        low, _, high = sh.utils.field_bounds(fields[name])
        if (low is not None and value < low) or (high is not None and value > high):
            problems.append(f"'{name}': must lie between {low:g} and {high:g}")
            continue
        if name == "preview_resolution" and not (180 / value).is_integer():
            problems.append(f"'{name}': must divide 180 into whole cells")
            continue
        clean[name] = value
    if problems:
        raise sh.core.exceptions.InvalidConfigError(problems)
    return clean


@v1.put(
    "/settings",
    tags=["meta"],
    summary="Update the live simulation settings",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.ConfigEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The settings after the update -- same shape "
            "as GET /v1/settings.",
        },
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "A field failed validation (code INVALID_CONFIG) "
            "or the body couldn't be read as a settings payload.",
        },
        415: _ERRORS[415],
        500: _ERRORS[500],
    },
)
async def put_settings(request: Request) -> Response:
    """Merge `{config: {...}}` into the live settings and persist them."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    submitted = data.get("config", {}) if isinstance(data, dict) else {}
    clean = _validate_config(submitted if isinstance(submitted, dict) else {})

    merged = {**_config_dict(), **clean}
    sh.settings.config = sh.settings.Config(**merged)
    with open(sh.settings.config_path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(merged, handle, allow_unicode=True)

    return Response(
        content=srv.payload.render({"config": _config_dict()}, media_out),
        media_type=media_out,
    )


_PROJECT_ERRORS: Dict[int | str, Dict[str, Any]] = {
    404: {
        "model": srv.schemas.ErrorResponse,
        "description": "No such project, body or layer (PROJECT_NOT_FOUND, "
        "LAYER_NOT_FOUND).",
    },
    503: {
        "model": srv.schemas.ErrorResponse,
        "description": "SHAMASH_PROJECT_ROOT is not set (PROJECTS_DISABLED).",
    },
    500: _ERRORS[500],
}

_EDIT_ERRORS: Dict[int | str, Dict[str, Any]] = {
    **_PROJECT_ERRORS,
    412: {
        "model": srv.schemas.ErrorResponse,
        "description": "The layer's file changed since it was read (LAYER_CHANGED); "
        "`details.etag` is the current one.",
    },
    422: {
        "model": srv.schemas.ErrorResponse,
        "description": "Wrong geometry type, an unknown column or fid "
        "(FEATURE_REJECTED).",
    },
    428: {
        "model": srv.schemas.ErrorResponse,
        "description": "No If-Match header (PRECONDITION_REQUIRED).",
    },
}

_GEOJSON = "application/geo+json"
_FID = Path(ge=1, le=2**63 - 1, description="The feature's GeoPackage fid.")


def _geojson(content: Dict[str, Any], etag: str) -> Response:
    return Response(
        content=srv.payload.render(content, srv.payload.JSON),
        media_type=_GEOJSON,
        headers={"ETag": etag},
    )


async def _feature(request: Request) -> Dict[str, Any]:
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    return srv.projects.checked_feature(
        srv.payload.parse(await request.body(), media_in)
    )


@v1.get(
    "/projects",
    tags=["projects"],
    summary="List map projects",
    responses={503: _PROJECT_ERRORS[503]},
)
async def list_projects() -> dict:
    """The folders under SHAMASH_PROJECT_ROOT that map a body (an <id>/map.yml), with the mapped body ids."""
    return {"projects": await run_in_threadpool(srv.projects.list_projects)}


@v1.get(
    "/projects/{project}",
    tags=["projects"],
    summary="Describe a map project",
    responses=_PROJECT_ERRORS,
)
async def describe_project(
    project: str,
    snapshot: str | None = Query(
        None, description="The snapshot, <body>-<years>, whose builds to read; left out: the latest."
    ),
    at: int | None = Query(
        None, ge=1, description="A moment between snapshots, whole Myr before the present: its cached preview."
    ),
) -> dict:
    """Its planet, and its bodies with their radius, grid and layers, each layer's ETag if it is editable. A body's boiled says why its oceans boiled off (surface_c, boiling_c, pressure_bar, critical, critical_c), or is null."""
    return await run_in_threadpool(srv.projects.describe, project, snapshot, at)


@v1.get(
    "/projects/{project}/bodies/{body}/raster/{layer}",
    tags=["projects"],
    summary="A raster layer",
    response_class=FileResponse,
    responses=_PROJECT_ERRORS,
)
async def project_raster(
    project: str,
    body: str,
    layer: str,
    snapshot: str | None = Query(
        None, description="The snapshot, <body>-<years>, whose builds to read; left out: the latest."
    ),
    at: int | None = Query(
        None, ge=1, description="A moment between snapshots, whole Myr before the present: its cached preview."
    ),
) -> FileResponse:
    """The PNG as exported: a 2:1 equirectangular image covering ±180°/±90°."""
    return FileResponse(
        await run_in_threadpool(srv.projects.raster, project, body, layer, snapshot, at),
        headers={"Cache-Control": "no-cache"},
    )


@v1.get(
    "/projects/{project}/bodies/{body}/point",
    tags=["projects"],
    summary="The values at a point of the map",
    response_model=dict,
    responses=_PROJECT_ERRORS,
)
async def project_point(
    project: str,
    body: str,
    lon: float = Query(ge=-180, le=180),
    lat: float = Query(ge=-90, le=90),
    snapshot: str | None = Query(
        None, description="The snapshot, <body>-<years>, whose builds to read; left out: the latest."
    ),
    at: int | None = Query(
        None, ge=1, description="A moment between snapshots, whole Myr before the present: its cached preview."
    ),
) -> dict:
    """Height, the twelve months, plate, crust, and the nearest river and city within 500 km; null where nothing is built."""
    return await run_in_threadpool(srv.projects.point, project, body, lon, lat, snapshot, at)


@v1.get(
    "/projects/{project}/bodies/{body}/koppen",
    tags=["projects"],
    summary="The Köppen climate classes",
    response_model=list,
    responses=_PROJECT_ERRORS,
)
async def project_koppen(
    project: str,
    body: str,
    snapshot: str | None = Query(
        None, description="The snapshot, <body>-<years>, whose builds to read; left out: the latest."
    ),
    at: int | None = Query(
        None, ge=1, description="A moment between snapshots, whole Myr before the present: its cached preview."
    ),
) -> list:
    """Each class with its code, name, description and colour, and whether it occurs on the snapshot's map."""
    return await run_in_threadpool(srv.projects.koppen, project, body, snapshot, at)


@v1.get(
    "/projects/{project}/bodies/{body}/vector/{layer}",
    tags=["projects"],
    summary="A vector layer as GeoJSON",
    response_class=Response,
    responses=_PROJECT_ERRORS,
)
async def project_vector(
    project: str,
    body: str,
    layer: str,
    snapshot: str | None = Query(
        None, description="The snapshot, <body>-<years>, whose builds to read; left out: the latest."
    ),
    at: int | None = Query(
        None, ge=1, description="A moment between snapshots, whole Myr before the present: its cached preview."
    ),
) -> Response:
    """A FeatureCollection in lon/lat; an editable layer's fids are the feature ids."""
    path, collection, etag = await run_in_threadpool(
        srv.projects.vector, project, body, layer, snapshot, at
    )
    if path is not None:
        return FileResponse(path, media_type=_GEOJSON)
    return _geojson(collection, etag)


@v1.get(
    "/projects/{project}/bodies/{body}/states",
    tags=["projects"],
    summary="The state of each map step of a body",
    responses=_PROJECT_ERRORS,
)
async def body_states(
    project: str,
    body: str,
    snapshot: str | None = Query(
        None, description="The snapshot, <body>-<years>, whose builds to read; left out: the latest."
    ),
) -> dict:
    """Per step, in build order: built, stale, ready, blocked or off, with core's reason."""
    return await run_in_threadpool(srv.projects.states, project, body, snapshot)


@v1.get(
    "/projects/{project}/bodies/{body}/snapshots",
    tags=["projects"],
    summary="A body's snapshots and what is built for each",
    responses=_PROJECT_ERRORS,
)
async def body_snapshots(project: str, body: str) -> dict:
    """Each snapshot (<body>-<years>, the star's age at that moment) with the phase it lies in, whether it is the present, the steps built for it and its folder relative to the project, oldest first, and the present's id as latest."""
    return await run_in_threadpool(srv.projects.snapshots, project, body)


@v1.get(
    "/projects/{project}/bodies/{body}/wells",
    tags=["projects"],
    summary="A body's convection wells",
    responses=_PROJECT_ERRORS,
)
async def body_wells(project: str, body: str) -> dict:
    """The upwellings and downwellings in the body's map.yml that `map plates` follows."""
    return {"wells": await run_in_threadpool(srv.projects.wells, project, body)}


@v1.put(
    "/projects/{project}/bodies/{body}/painter",
    tags=["projects"],
    summary="Choose what a body is painted in",
    responses={
        **_PROJECT_ERRORS,
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "Neither inkscape nor photoshop (SETTING_REJECTED).",
        },
    },
)
async def choose_painter(project: str, body: str, given: srv.schemas.Painter) -> dict:
    """Write painter to the body's map.yml; the next refresh writes its map.psd, the export reads it."""
    return {"painter": await run_in_threadpool(srv.projects.set_painter, project, body, given.painter)}


@v1.put(
    "/projects/{project}/bodies/{body}/view",
    tags=["projects"],
    summary="Set how φ draws a body's map",
    responses=_PROJECT_ERRORS,
)
async def set_view(project: str, body: str, given: srv.schemas.View) -> dict:
    """Write view to the body's map.yml; the project description gives it back."""
    return await run_in_threadpool(
        srv.projects.set_view, project, body, given.model_dump(exclude_none=True)
    )


@v1.put(
    "/projects/{project}/bodies/{body}/wells",
    tags=["projects"],
    summary="Replace the convection wells",
    responses={
        **_PROJECT_ERRORS,
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "A well core refuses (SETTING_REJECTED).",
        },
    },
)
async def replace_wells(project: str, body: str, given: srv.schemas.Wells) -> dict:
    """Write them to the body's map.yml; comments stay. Takes effect at the next `map plates`."""
    wells = [well.model_dump() for well in given.wells]
    return {"wells": await run_in_threadpool(srv.projects.set_wells, project, body, wells)}


@v1.get(
    "/projects/{project}/bodies/{body}/tectonics/frames",
    tags=["projects"],
    summary="The reconstructed moments",
    responses=_PROJECT_ERRORS,
)
async def tectonic_frames(project: str, body: str) -> dict:
    """The latest phase and the times (Ma, ascending) its reconstruction wrote, each phase's duration, offset and times, and start: the star's age in years where the latest phase's motion begins."""
    return await run_in_threadpool(srv.projects.frames, project, body)


@v1.get(
    "/projects/{project}/bodies/{body}/tectonics/frames/{time}/{layer}",
    tags=["projects"],
    summary="One reconstructed moment",
    response_class=FileResponse,
    responses=_PROJECT_ERRORS,
)
async def tectonic_frame(
    project: str,
    body: str,
    time: int,
    layer: str,
    phase: str | None = Query(
        None, description="A phase as frames lists it, earth-4800000000; left out: the latest."
    ),
    merged: bool = Query(
        False, description="The continents as one mass, closed by 50 km; continents only."
    ),
) -> Response:
    """The plates or continents of that moment as GeoJSON; a whole Myr between the written frames is turned once and kept in the phase's reconstructed folder."""
    if merged:
        return Response(
            await run_in_threadpool(
                srv.projects.merged_frame, project, body, time, layer, phase
            ),
            media_type=_GEOJSON,
        )
    return FileResponse(
        await run_in_threadpool(srv.projects.frame, project, body, time, layer, phase),
        media_type=_GEOJSON,
    )


@v1.get(
    "/projects/{project}/bodies/{body}/settings",
    tags=["projects"],
    summary="A body's map settings",
    responses=_PROJECT_ERRORS,
)
async def body_settings(project: str, body: str) -> dict:
    """Every settings section of the body's map.yml, its values over core's defaults."""
    return await run_in_threadpool(srv.projects.settings, project, body)


@v1.patch(
    "/projects/{project}/bodies/{body}/settings/{section}",
    tags=["projects"],
    summary="Change map settings",
    responses={
        **_PROJECT_ERRORS,
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "An unknown section or key, or a value core refuses "
            "(SETTING_REJECTED).",
        },
    },
)
async def change_settings(
    project: str, body: str, section: str, change: srv.schemas.SettingValues
) -> dict:
    """Set the numbers given, as `shamash map set` does; comments in map.yml stay."""
    return await run_in_threadpool(
        srv.projects.set_settings, project, body, section, change.values
    )


@v1.post(
    "/projects/{project}/bodies/{body}/vector/{layer}/features",
    tags=["projects"],
    summary="Add a feature",
    status_code=201,
    responses=_EDIT_ERRORS,
)
async def add_feature(
    request: Request, project: str, body: str, layer: str
) -> Response:
    """Insert one GeoJSON feature; a missing GeoPackage is created first."""
    written = await run_in_threadpool(
        srv.projects.insert,
        project,
        body,
        layer,
        request.headers.get("if-match"),
        await _feature(request),
    )
    return _written(written, 201)


@v1.put(
    "/projects/{project}/bodies/{body}/vector/{layer}/features/{fid}",
    tags=["projects"],
    summary="Replace a feature",
    responses=_EDIT_ERRORS,
)
async def replace_feature(
    request: Request, project: str, body: str, layer: str, fid: int = _FID
) -> Response:
    """Replace the geometry and the given columns of one feature."""
    written = await run_in_threadpool(
        srv.projects.update,
        project,
        body,
        layer,
        request.headers.get("if-match"),
        fid,
        await _feature(request),
    )
    return _written(written, 200)


@v1.delete(
    "/projects/{project}/bodies/{body}/vector/{layer}/features/{fid}",
    tags=["projects"],
    summary="Delete a feature",
    responses=_EDIT_ERRORS,
)
async def delete_feature(
    request: Request, project: str, body: str, layer: str, fid: int = _FID
) -> Response:
    """Delete one feature; the other fids stay as they are."""
    written = await run_in_threadpool(
        srv.projects.delete, project, body, layer, request.headers.get("if-match"), fid
    )
    return _written(written, 200)


_OPEN_PROJECT_ERRORS: Dict[int | str, Dict[str, Any]] = {
    503: {
        "model": srv.schemas.ErrorResponse,
        "description": "SHAMASH_PROJECT is not set (PROJECT_NOT_OPEN).",
    },
    500: _ERRORS[500],
}


@v1.get(
    "/project",
    tags=["project"],
    summary="The open project",
    responses=_OPEN_PROJECT_ERRORS,
)
async def open_project() -> dict:
    """The folder SHAMASH_PROJECT names, and whether it holds a world.yml and maps a body yet."""
    return await run_in_threadpool(srv.projects.describe_open)


WATCH_SECONDS = 1.0


async def _fingerprint() -> Dict[str, Any]:
    return await run_in_threadpool(srv.projects.fingerprint)


@v1.get(
    "/project/changes",
    tags=["project"],
    summary="Follow changes to the open project's files",
    response_class=EventSourceResponse,
    responses=_OPEN_PROJECT_ERRORS,
)
async def follow_project_changes(first=Depends(_fingerprint)):
    """Server-sent `state` with the ETags of world.yml, each body's map.yml and every map layer, then `changed` whenever one differs."""
    current = first
    yield ServerSentEvent(data=current, event="state")
    while True:
        await asyncio.sleep(WATCH_SECONDS)
        latest = await run_in_threadpool(srv.projects.fingerprint)
        if latest != current:
            current = latest
            yield ServerSentEvent(data=current, event="changed")


def _open_world(media_type: str, diagnostics: bool) -> tuple[str, str]:
    world, etag = srv.projects.open_world()
    return _compute_file(world, media_type, diagnostics), etag


@v1.get(
    "/project/world",
    tags=["project"],
    summary="Open the project's world",
    response_class=Response,
    responses={
        200: {
            "model": srv.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "world.yml computed, with its ETag.",
        },
        404: {
            "model": srv.schemas.ErrorResponse,
            "description": "The folder holds no world.yml yet (PROJECT_HAS_NO_WORLD).",
        },
        **_ERRORS,
        **_OPEN_PROJECT_ERRORS,
    },
)
async def open_project_world(
    request: Request, diagnostics: bool = _DIAGNOSTICS
) -> Response:
    """The project's world.yml, computed like world:compute; the ETag guards a save."""
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    text, etag = await run_in_threadpool(_open_world, media_out, diagnostics)
    return Response(content=text, media_type=media_out, headers={"ETag": etag})


def _save_world(if_match: str | None, data: Dict[str, Any]) -> Dict[str, Any]:
    text = _compute(data, srv.payload.YAML, False)
    return {"etag": srv.projects.save_world(if_match, text)}


@v1.put(
    "/project/world",
    tags=["project"],
    summary="Save the project's world",
    responses={
        412: {
            "model": srv.schemas.ErrorResponse,
            "description": "world.yml changed since it was read (WORLD_CHANGED); "
            "`details.etag` is the current one.",
        },
        428: {
            "model": srv.schemas.ErrorResponse,
            "description": "No If-Match header (PRECONDITION_REQUIRED).",
        },
        **_ERRORS,
        **_OPEN_PROJECT_ERRORS,
    },
)
async def save_project_world(request: Request) -> Response:
    """Write the world to world.yml as shamash -p would print it; an unreadable world writes nothing."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    data = srv.payload.parse(await request.body(), media_in)
    saved = await run_in_threadpool(
        _save_world, request.headers.get("if-match"), data
    )
    return _written(saved, 200)


@v1.get(
    "/project/time",
    tags=["project"],
    summary="The project's time",
    response_model=srv.schemas.ProjectTime,
    responses=_OPEN_PROJECT_ERRORS,
)
async def open_project_time() -> dict:
    """time.yml: each star's epoch and the moment Σ and φ show; a star left out is at its formation and current age."""
    return await run_in_threadpool(srv.projects.read_time)


@v1.put(
    "/project/time",
    tags=["project"],
    summary="Save the project's time",
    response_model=srv.schemas.ProjectTime,
    responses=_OPEN_PROJECT_ERRORS,
)
async def save_project_time(time: srv.schemas.ProjectTime) -> dict:
    """Write time.yml; moving the moment builds or changes nothing else."""
    return await run_in_threadpool(srv.projects.save_time, time)


@v1.post(
    "/project:create",
    tags=["project"],
    summary="Start a world in the open project",
    status_code=201,
    responses={
        409: {
            "model": srv.schemas.ErrorResponse,
            "description": "The folder is not empty (PROJECT_NOT_EMPTY).",
        },
        **_OPEN_PROJECT_ERRORS,
    },
)
async def create_project_world(body: srv.schemas.NewProject | None = None) -> Response:
    """Start a project in the empty folder: the seed world, or a preset planet, as world.yml, renamed when names are given, and, with a width, maps for its planet and moons as `shamash map init` writes them. Renamed or preset worlds get generated maps, no sample data."""
    body = body or srv.schemas.NewProject()
    names = body.names.model_dump() if body.names else None
    return _written({"etag": await run_in_threadpool(srv.projects.create_world, body.width, names, body.preset)}, 201)


@v1.post(
    "/project/maps",
    tags=["project"],
    summary="Start the maps of the open project's planet and moons",
    response_model=dict,
    responses=_OPEN_PROJECT_ERRORS,
)
async def start_project_maps(body: srv.schemas.NewProject | None = None) -> dict:
    """Run `shamash map init` on the project's own world.yml, for a folder that holds nothing else yet; answers the mapped bodies."""
    width = (body or srv.schemas.NewProject()).width or DEFAULT_MAP_WIDTH
    return {"bodies": await run_in_threadpool(srv.projects.start_maps, width)}


_IMPORT_ERRORS: Dict[int | str, Dict[str, Any]] = {
    404: {
        "model": srv.schemas.ErrorResponse,
        "description": "No such body (LAYER_NOT_FOUND).",
    },
    409: {
        "model": srv.schemas.ErrorResponse,
        "description": "A job is running (JOB_RUNNING).",
    },
    422: {
        "model": srv.schemas.ErrorResponse,
        "description": "The file is refused: its kind, CRS, layer, fields or drawing (IMPORT_REJECTED).",
    },
    **_OPEN_PROJECT_ERRORS,
}


def _import_given(
    intent: str | None = Query(
        default=None,
        description="land, plates or texture; left out: only the file's layers.",
    ),
    snapshot: str | None = Query(
        default=None,
        description="With texture: the snapshot whose texture it becomes (default: the latest).",
    ),
    layer: str | None = Query(
        default=None,
        description="The layer to read (default: continents for land, plates for plates, a GeoJSON's only one).",
    ),
    continents_layer: str | None = Query(
        default=None, description="With plates: the layer of continents riding on them."
    ),
    field: list[str] = Query(
        default=[],
        description="FIELD=COLUMN: read plate_id, name, direction, speed or spin from COLUMN. Repeatable.",
    ),
) -> Dict[str, Any]:
    fields = {}
    for pair in field:
        key, sep, column = pair.partition("=")
        if not sep:
            raise srv.errors.ImportRejectedError(
                "", "field takes FIELD=COLUMN, got {!r}".format(pair)
            )
        fields[key] = column
    return {
        "intent": intent,
        "snapshot": snapshot,
        "layer": layer,
        "continents_layer": continents_layer,
        "fields": fields,
    }


@v1.post(
    "/project/imports/{body}:check",
    tags=["project"],
    summary="Read a drawing to import and report on it",
    responses=_IMPORT_ERRORS,
)
async def check_import(
    request: Request,
    body: str,
    name: str = Query(
        ...,
        description="The file's name; its extension says GeoPackage, GeoJSON or an image.",
    ),
    given: Dict[str, Any] = Depends(_import_given),
) -> dict:
    """The request body is the file. Answers its layers and, with intent, what placing it would do: the repaired features, the land share or the plates' tiling and motion, and the target."""
    data = await request.body()
    return await run_in_threadpool(srv.projects.check_import, body, name, data, given)


@v1.post(
    "/project/imports/{body}:place",
    tags=["project"],
    summary="Place a drawing in the project",
    responses=_IMPORT_ERRORS,
)
async def place_import(
    request: Request,
    body: str,
    name: str = Query(
        ...,
        description="The file's name; its extension says GeoPackage, GeoJSON or an image.",
    ),
    given: Dict[str, Any] = Depends(_import_given),
    build: bool = Query(
        default=False,
        description="Land on a body without a snapshot: also generate its plates. Without it such land is refused.",
    ),
    duration: float | None = Query(
        default=None,
        gt=0,
        description="Land or plates: the drawing is the end of a new snapshot this many Myr long (tectonics.drawn 1; land gets plates fitted to it). Build Tectonics next.",
    ),
    give_motion: bool = Query(
        default=False,
        description="Plates: those standing still get a motion from the body's Tectonics, fitted to its convection as Generate plates does (report.moved).",
    ),
) -> dict:
    """The request body is the file. Writes it, repaired, to <body>/continents.gpkg (land, terrain.continents 1) or <body>/tectonics/temp/plates.gpkg (plates), or an image resampled to <body>/texture/<snapshot>/texture.png (texture), the old file kept as .bak. report.generated says plates were generated: build Tectonics next."""
    data = await request.body()
    return await run_in_threadpool(
        srv.projects.place_import, body, name, data, given, build, duration, give_motion
    )


@v1.get(
    "/project/imports/{body}/skeleton",
    tags=["project"],
    summary="An empty GeoPackage to draw in",
    responses=_IMPORT_ERRORS,
)
async def import_skeleton(body: str) -> Response:
    """Layers plates and continents with the drawing standard's fields, a graticule every 10° and the antimeridian, in the body's CRS."""
    data = await run_in_threadpool(srv.projects.import_skeleton, body)
    return Response(
        content=data,
        media_type="application/geopackage+sqlite3",
        headers={
            "Content-Disposition": 'attachment; filename="{} skeleton.gpkg"'.format(
                body
            )
        },
    )


def _written(written: Dict[str, Any], status: int) -> Response:
    return Response(
        content=srv.payload.render(written, srv.payload.JSON),
        media_type=srv.payload.JSON,
        status_code=status,
        headers={"ETag": written["etag"]},
    )


@v1.get(
    "/schema/map-sources",
    tags=["meta"],
    summary="The sources each map layer cites",
    response_model=dict,
)
def map_sources_schema() -> dict:
    """Per section: the sources of its formulas, each with authors, year, title and link."""
    return srv.projects.layer_sources()


@v1.get(
    "/schema/map-ramps",
    tags=["meta"],
    summary="The colour ramps of the map layers",
    response_model=dict,
)
def map_ramps_schema() -> dict:
    """Per raster layer painted from values: the unit and the stops, each a value and its colour."""
    return srv.projects.layer_ramps()


@v1.get(
    "/schema/map-settings",
    tags=["meta"],
    summary="What each map.yml setting means",
    response_model=dict,
)
def map_settings_schema() -> dict:
    """Per section and key: description, stored unit, span and choices."""
    return srv.projects.setting_specs()


@v1.get(
    "/schema/build-steps",
    tags=["jobs"],
    summary="The steps a job can run",
    response_model=list,
)
def build_steps() -> list:
    """Every step of `shamash map build`, in the order a build runs them."""
    return srv.jobs.build_steps()


_JOB_ERRORS: Dict[int | str, Dict[str, Any]] = {
    404: {
        "model": srv.schemas.ErrorResponse,
        "description": "No such job since this server started (JOB_NOT_FOUND).",
    },
    500: _ERRORS[500],
}


@v1.post(
    "/project/jobs",
    tags=["jobs"],
    summary="Start a build of the open project",
    status_code=201,
    response_model=srv.schemas.Job,
    responses={
        409: {
            "model": srv.schemas.ErrorResponse,
            "description": "A job is still running (JOB_RUNNING).",
        },
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "A step that is no build step (UNKNOWN_BUILD_STEP).",
        },
        **_OPEN_PROJECT_ERRORS,
    },
)
async def start_job(asked: srv.schemas.JobRequest) -> dict:
    """Run `shamash map build` on the open project as its own process; follow it through its events."""
    job = await run_in_threadpool(
        srv.jobs.start, asked.steps, asked.snapshot, asked.plates, asked.next_snapshot, asked.export, asked.body, asked.verbose, asked.repaint_texture, asked.template, asked.snapshot_at, asked.remove_snapshot, asked.extend, asked.remove_snapshots
    )
    return job.describe()


@v1.get(
    "/templates/{template}",
    tags=["jobs"],
    summary="Whether a template is downloaded",
    response_model=srv.schemas.TemplateStatus,
    responses={404: {"model": srv.schemas.ErrorResponse, "description": "No such template (UNKNOWN_TEMPLATE)."}},
)
def template_status(template: str) -> dict:
    """The template's cache and its download; needs no open project."""
    return srv.templates.status(template)


@v1.post(
    "/templates/{template}:download",
    tags=["jobs"],
    summary="Download a template into the cache",
    status_code=202,
    response_model=srv.schemas.TemplateStatus,
    responses={404: {"model": srv.schemas.ErrorResponse, "description": "No such template (UNKNOWN_TEMPLATE)."}},
)
def download_template(template: str) -> dict:
    """Start the download unless the template is cached or downloading; poll GET for its progress."""
    return srv.templates.download(template)


@v1.get(
    "/project/jobs",
    tags=["jobs"],
    summary="The jobs since this server started",
    response_model=srv.schemas.JobList,
)
async def list_jobs() -> dict:
    """Newest first; a running one is the job to follow after a reload."""
    return {"jobs": srv.jobs.jobs()}


@v1.post(
    "/project/previews/{body}/{step}",
    tags=["jobs"],
    summary="Preview a step of one body at a coarse resolution",
    status_code=202,
    responses={
        409: {
            "model": srv.schemas.ErrorResponse,
            "description": "A build job is running (JOB_RUNNING).",
        },
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "No preview for this step (UNKNOWN_PREVIEW).",
        },
        **_OPEN_PROJECT_ERRORS,
    },
)
async def start_preview(
    body: str = Path(description="The mapped body."),
    step: str = Path(
        description="tectonics, terrain or climate.",
        json_schema_extra={"enum": list(sh.services.previews.STEPS)},
    ),
    at: int | None = Query(
        None, ge=1, description="A moment, whole Myr before the present, previewed into the preview cache."
    ),
) -> dict:
    """Run `shamash map preview` for the body, replacing a preview of it still running; the files arrive through the change stream."""
    return srv.previews.start(body, step, at).describe()


@v1.get("/project/previews", tags=["jobs"], summary="The previews since this server started")
async def list_previews() -> dict:
    """Per body the latest preview: its step, state and the last error it logged."""
    return {"previews": srv.previews.describe()}


@v1.post(
    "/project/renders/{body}/{step}",
    tags=["jobs"],
    summary="Preview a step at moments along the timeline",
    status_code=202,
    responses={
        409: {
            "model": srv.schemas.ErrorResponse,
            "description": "A build job is running (JOB_RUNNING).",
        },
        422: {
            "model": srv.schemas.ErrorResponse,
            "description": "No preview for this step (UNKNOWN_PREVIEW).",
        },
        **_OPEN_PROJECT_ERRORS,
    },
)
async def start_render(
    body: str = Path(description="The mapped body."),
    step: str = Path(
        description="The step to render.",
        json_schema_extra={"enum": list(sh.services.previews.STEPS)},
    ),
    start: int = Query(ge=0, description="The first moment, whole Myr before the present."),
    end: int = Query(ge=0, description="The last moment, whole Myr before the present."),
    frames: int = Query(ge=1, description="How many moments at most."),
) -> dict:
    """Run `shamash map render` into the preview cache, stopping a render still running; progress in `done` and `total`."""
    return srv.previews.start_render(body, step, start, end, frames).describe()


@v1.get(
    "/project/renders/{body}/{step}",
    tags=["jobs"],
    summary="The moments rendered for a step",
    responses={422: {"model": srv.schemas.ErrorResponse, "description": "No preview for this step (UNKNOWN_PREVIEW)."}, **_OPEN_PROJECT_ERRORS},
)
async def list_rendered(
    body: str = Path(description="The mapped body."),
    step: str = Path(description="The step.", json_schema_extra={"enum": list(sh.services.previews.STEPS)}),
) -> dict:
    """Whole Myr before the present of every moment whose cached preview holds the step and is not stale."""
    return {"rendered": await run_in_threadpool(srv.previews.rendered, body, step)}


@v1.get("/project/render", tags=["jobs"], summary="The latest render")
async def get_render() -> dict:
    """The latest render since this server started, or null."""
    return {"render": srv.previews.describe_render()}


@v1.delete("/project/render", tags=["jobs"], summary="Stop the running render")
async def stop_render() -> dict:
    """Kill the running render; the frames it finished stay in the cache."""
    return {"render": await run_in_threadpool(srv.previews.stop_render)}


@v1.get("/project/preview-cache", tags=["jobs"], summary="The size of the preview cache")
async def preview_cache() -> dict:
    """The bytes the open project's cached moment previews take on disk."""
    return {"bytes": await run_in_threadpool(srv.previews.cache_size)}


@v1.delete(
    "/project/preview-cache",
    tags=["jobs"],
    summary="Clear the preview cache",
    responses={409: {"model": srv.schemas.ErrorResponse, "description": "A build job is running (JOB_RUNNING)."}},
)
async def clear_preview_cache() -> dict:
    """Stop running previews and delete every cached moment preview of the open project; answers the bytes freed."""
    return {"bytes": await run_in_threadpool(srv.previews.clear_cache)}


_JOB_ID = Path(description="The job's id, from starting it or from the list.")


def _job(job_id: int = _JOB_ID):
    return srv.jobs.find(job_id)


@v1.get(
    "/project/jobs/{job_id}",
    tags=["jobs"],
    summary="One job",
    response_model=srv.schemas.Job,
    responses=_JOB_ERRORS,
)
async def describe_job(job=Depends(_job)) -> dict:
    """The job's state, and its exit code once it has ended."""
    return job.describe()


@v1.get(
    "/project/jobs/{job_id}/events",
    tags=["jobs"],
    summary="Follow a job",
    response_class=EventSourceResponse,
    responses=_JOB_ERRORS,
)
async def follow_job(
    job=Depends(_job),
    last_event_id: int = Header(
        default=0,
        ge=0,
        description="Resume after this event; EventSource sends it when it reconnects.",
    ),
):
    """Server-sent events `step`, `progress` (how far a step is, where it says), `log` and a final `done`, from the job's first unless Last-Event-ID says otherwise."""
    async for number, event in srv.jobs.follow(job, last_event_id):
        yield ServerSentEvent(data=event, event=event["type"], id=str(number))


@v1.post(
    "/project/jobs/{job_id}:cancel",
    tags=["jobs"],
    summary="Cancel a running job",
    response_model=srv.schemas.Job,
    responses={
        409: {
            "model": srv.schemas.ErrorResponse,
            "description": "The job has already ended (JOB_NOT_RUNNING).",
        },
        **_JOB_ERRORS,
    },
)
async def cancel_job(job_id: int = _JOB_ID) -> dict:
    """Terminate the job's process and everything it started; its events end with `done`, state cancelled."""
    job = await run_in_threadpool(srv.jobs.cancel, job_id)
    return job.describe()


@v1.get("/video", tags=["meta"], summary="Which video formats the server converts to")
async def video_formats() -> dict:
    """`mp4` is true when ffmpeg is on the server's PATH; WebM needs no server."""
    return {"mp4": srv.video.converter() is not None}


@v1.post(
    "/video:mp4",
    tags=["meta"],
    summary="Convert a WebM video to MP4",
    response_class=Response,
    responses={200: {"content": {"video/mp4": {}}}, 503: {"model": srv.schemas.ErrorResponse, "description": "No ffmpeg (VIDEO_CONVERTER_MISSING)."}},
)
async def video_to_mp4(request: Request) -> Response:
    """The WebM in the body as H.264 MP4, through ffmpeg."""
    return Response(await run_in_threadpool(srv.video.to_mp4, await request.body()), media_type="video/mp4")


@router.get("/healthz", tags=["meta"], summary="Liveness", response_model=dict)
def healthz() -> dict:
    """Confirm the process is up and can answer."""
    return {
        "status": "ok",
        "version": srv.settings.version,
        "core": sh.__version__,
        "orogen": importlib.metadata.version("shamash-orogen"),
        "naturedynamics": importlib.metadata.version("naturedynamics"),
        "storage": "on" if srv.settings.database_url else "off",
    }


@v1.get(
    "/about/attribution",
    tags=["meta"],
    summary="Credits for the sample data",
    response_class=Response,
)
def attribution() -> Response:
    """Core's ATTRIBUTION.md, the sources and licences of the sample Earth and Moon."""
    return Response(
        content=samples.ATTRIBUTION.read_text(encoding="utf-8"),
        media_type="text/markdown; charset=utf-8",
    )


@v1.get(
    "/docs/layers/{section}.md",
    tags=["meta"],
    summary="The docs page of a map layer",
    response_class=Response,
)
def layer_docs(section: str) -> Response:
    """A layer's map.yml settings and sources, written from core's declarations."""
    if section not in sh.services.cartography.SECTION_SOURCES:
        raise StarletteHTTPException(404)
    return Response(content=sh.utils.docs.layer_page(section), media_type="text/markdown; charset=utf-8")


@v1.get(
    "/docs/sources.md",
    tags=["meta"],
    summary="Every source shamash's formulas cite",
    response_class=Response,
)
def sources_docs() -> Response:
    """The sources of the world's properties and of the map layers."""
    return Response(content=sh.utils.docs.sources_page(), media_type="text/markdown; charset=utf-8")


router.include_router(v1)
