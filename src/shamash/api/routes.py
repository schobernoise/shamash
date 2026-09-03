"""The endpoints.

Every handler that computes a world is `async def` and hands the work to
`run_in_threadpool`, which is not the usual FastAPI advice and is not an
accident:

* A **sync** handler cannot own its request body. Declaring `body: bytes`
  works for YAML and fails for JSON — FastAPI decodes the JSON first, then
  rejects the resulting dict as "not valid bytes" — so the primary content
  type would 422 in FastAPI's own error shape. Reading
  `await request.body()` is the only way to negotiate the notation
  ourselves.
* The compute is ~18 ms of CPU. Running it in the coroutine would block
  the event loop for every other request; `run_in_threadpool` puts it on a
  worker with a *copy* of the context, so the `god.scope()` opened inside
  it is invisible to the loop and to every other request.

The registry scope wraps the load **and** the serialization. Dumping
reaches back into the registry — `orbit.orbital_distance_unit` calls
`god.summons()` to choose between ASol and km — so a `to_dict()` outside
its scope resolves against the wrong world.
"""

from __future__ import annotations

from typing import Any, Dict

import shamash as sh
from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

router = APIRouter()
v1 = APIRouter(prefix="/v1", tags=["world"])

#: Both notations, for every world response. Declared explicitly because
#: the handlers return a raw Response, which FastAPI would otherwise
#: document as JSON only.
_WORLD_CONTENT = {"application/json": {}, "application/yaml": {}}

_ERRORS: Dict[int | str, Dict[str, Any]] = {
    415: {
        "model": sh.api.schemas.ErrorResponse,
        "description": "Body sent as something other than JSON or YAML.",
    },
    422: {
        "model": sh.api.schemas.ErrorResponse,
        "description": "The world is unreadable: malformed payload, unknown "
        "entity type, missing required field, wrong-dimension unit, or a "
        "reference to an entity that isn't there.",
    },
    500: {"model": sh.api.schemas.ErrorResponse, "description": "Our fault."},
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
    """Serialize the loaded world, still inside the caller's scope."""
    return sh.api.payload.render(loader.to_dict(), media_type)


def _compute(data: Dict[str, Any], media_type: str, diagnostics: bool) -> str:
    """Load a world payload and render the computed result.

    Runs whole in one `god.scope()`, on a worker thread. Returns rendered
    text rather than a dict so the registry is never touched after the
    scope closes.
    """
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(data)
        return _serialize(loader, media_type)


def _compute_default(media_type: str, diagnostics: bool) -> str:
    """The same, for the seed world shipped in the package."""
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
            "model": sh.api.schemas.WorldEnvelope,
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
    """Send a world, get it back computed. The `-w` flag over HTTP.

    Nothing is stored: the world exists for the length of the request and
    the response is the whole result. A request may carry only the fields
    an entity cannot be derived without (`GET /v1/schema/entities` says
    which); everything else is computed. Send YAML with
    `Content-Type: application/yaml` — a world file works as-is — and ask
    for it back with `Accept: application/yaml`, which returns exactly
    what `shamash -p` writes.
    """
    media_in = sh.api.payload.media_type_in(request.headers.get("content-type"))
    media_out = sh.api.payload.media_type_out(request.headers.get("accept"))
    data = sh.api.payload.parse(await request.body(), media_in)
    text = await run_in_threadpool(_compute, data, media_out, diagnostics)
    return Response(content=text, media_type=media_out)


@v1.get(
    "/world/default",
    summary="Compute the seed world",
    response_class=Response,
    responses={
        200: {
            "model": sh.api.schemas.WorldEnvelope,
            "content": _WORLD_CONTENT,
            "description": "The packaged example world, computed.",
        },
        **_ERRORS,
    },
)
async def default_world(request: Request, diagnostics: bool = _DIAGNOSTICS) -> Response:
    """The example world that ships with the package, computed.

    Sol, Earth, its moon, atmosphere, biosphere and magnetosphere — enough
    for a frontend to render something real before anyone has typed a
    number, and a worked example of the payload `world:compute` expects.
    """
    media_out = sh.api.payload.media_type_out(request.headers.get("accept"))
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
    orbit_resonance: float,
) -> str:
    """Load a world, create one orbit in it, render the result.

    Same shape as `_compute`: the load, the action and the dump all run in
    one `god.scope()`, because `create_single_orbit` needs to see the
    parent's existing orbits (loaded into that scope) and the dump needs
    the same scope `to_dict()` always needs.
    """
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
            "model": sh.api.schemas.WorldEnvelope,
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
    strategy: str
    | None = Query(
        None,
        description="Required once `parent_id` already has orbit(s): "
        "'add', 'reuse_first', or 'regenerate'. Omit to probe for a "
        "collision -- a 422 with code ORBIT_COLLISION names the existing "
        "orbits so the caller can ask the user and retry.",
    ),
    orbit_resonance: float = Query(
        sh.settings.Config.DEFAULT_LAPLACE_RESONANCE_RATIO,
        description="Spacing ratio used only by strategy='regenerate'.",
    ),
    diagnostics: bool = _DIAGNOSTICS,
) -> Response:
    """Send a world, get it back with one orbit created around `parent_id`.

    World in, world out -- like `world:compute`, nothing is stored. This
    exists as its own action rather than something the client assembles
    itself because deciding what to do about a parent that already has
    orbit(s) is real business logic (see `CelestialService.create_single_orbit`),
    not just picking field defaults.
    """
    media_in = sh.api.payload.media_type_in(request.headers.get("content-type"))
    media_out = sh.api.payload.media_type_out(request.headers.get("accept"))
    data = sh.api.payload.parse(await request.body(), media_in)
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
    """The per-type schema, derived from the models themselves.

    Not written down anywhere: generated from the dataclass fields and
    `@PropertyMeta` annotations at request time, so it cannot drift from
    what the loader accepts. `fields` are what a request may set,
    `required` marks the ones an entity cannot be derived without, and
    `computed` are the properties that come back and cannot be set. Enough
    to build a form from.

    Sync, unlike the world endpoints: this reads class metadata and
    constructs nothing, so there is no body to negotiate and no work to
    move off the event loop.
    """
    media_out = sh.api.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=sh.api.payload.render(sh.api.schemas.describe_entities(), media_out),
        media_type=media_out,
    )


@router.get("/healthz", tags=["meta"], summary="Liveness", response_model=dict)
def healthz() -> dict:
    """Confirm the process is up and can answer.

    Deliberately does no work: it does not load the seed world or touch
    the registry, because a liveness probe that computes a world would
    report a slow dependency as a dead process and get the container
    restarted.
    """
    return {"status": "ok", "version": sh.settings.get_version()}


router.include_router(v1)
