from __future__ import annotations

import dataclasses
import math
from typing import Any, Dict

import yaml
import shamash as sh
import shamash_server as srv
from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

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


def _serialize(loader, media_type: str) -> str:
    return srv.payload.render(loader.to_dict(), media_type)


def _compute(data: Dict[str, Any], media_type: str, diagnostics: bool) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(data)
        return _serialize(loader, media_type)


def _compute_default(media_type: str, diagnostics: bool) -> str:
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load(sh.services.BaseService.default_world_path())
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
async def compute_world(request: Request, diagnostics: bool = _DIAGNOSTICS) -> Response:
    """Send a world, get it back computed."""
    media_in = srv.payload.media_type_in(request.headers.get("content-type"))
    media_out = srv.payload.media_type_out(request.headers.get("accept"))
    data = srv.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(_compute, data, media_out, diagnostics)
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
    text = await run_in_threadpool(_compute_default, media_out, diagnostics)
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
    known = {f.name for f in dataclasses.fields(sh.settings.Config)}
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
        if name in _INT_FIELDS:
            if value != int(value) or value < 1:
                problems.append(f"'{name}': must be a positive integer")
                continue
            value = int(value)
        elif value <= 0:
            problems.append(f"'{name}': must be greater than 0")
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


@router.get("/healthz", tags=["meta"], summary="Liveness", response_model=dict)
def healthz() -> dict:
    """Confirm the process is up and can answer."""
    return {"status": "ok", "version": srv.settings.version, "core": sh.__version__}


router.include_router(v1)
