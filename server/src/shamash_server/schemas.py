from __future__ import annotations

from typing import Any, Dict, List, Union

from pydantic import BaseModel, ConfigDict, Field


class Quantity(BaseModel):
    """A dimensional value plus the unit it is written in."""

    value: float
    unit: str


class Entity(BaseModel):
    """One body, orbit or envelope in a world."""

    model_config = ConfigDict(extra="allow")

    __pydantic_extra__: Dict[
        str, Union[Quantity, float, bool, str, List[Any], Dict[str, Any], None]
    ]

    type: str = Field(description="The model class this entry builds.")
    id: str = Field(description="Unique within the payload; how others refer to it.")


class World(BaseModel):
    """A named collection of entities."""

    name: str = "Universe"
    description: str = ""
    entities: List[Entity]


JULIAN_YEAR_SECONDS = 31557600


class Instant(BaseModel):
    """A moment in a star's life: whole Julian years since it formed, plus seconds into the next."""

    years: int = Field(ge=0)
    seconds: float = Field(0, ge=0, lt=JULIAN_YEAR_SECONDS)


class StarTime(BaseModel):
    """A star's epoch and the moment Σ and φ show; left out, the star's formation and its current age."""

    epoch: Instant | None = None
    moment: Instant | None = None


class ProjectTime(BaseModel):
    """time.yml: per star id, its epoch and moment."""

    stars: Dict[str, StarTime] = {}


class WorldEnvelope(BaseModel):
    """The top-level `{world: ...}` wrapper, in both directions."""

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
    """The `{config: ...}` wrapper `GET`/`PUT /v1/settings` use."""

    config: Dict[str, float]


class CrsEnvelope(BaseModel):
    """What `POST /v1/world:crs` answers with, unless `text/plain` is asked for."""

    entity_id: str
    projection: str
    central_meridian: float = Field(description="Degrees.")
    wkt: str = Field(description="WKT2:2019 for a sphere of the body's radius.")


class SavedWorld(BaseModel):
    """The revision a save just stored."""

    id: int
    revision: int
    name: str | None = Field(description="The world's `name` in this revision.")
    saved_at: str = Field(description="ISO 8601, with time zone.")


class WorldSummary(BaseModel):
    """One stored world, described by its latest revision."""

    id: int
    name: str | None
    revision: int = Field(description="The latest revision's number.")
    created_at: str
    updated_at: str = Field(description="When the latest revision was saved.")


class WorldList(BaseModel):
    """Every stored world, most recently saved first."""

    worlds: List[WorldSummary]


class RevisionSummary(BaseModel):
    """One saved revision of a world."""

    number: int
    name: str | None
    saved_at: str


class RevisionList(BaseModel):
    """A world's revisions, oldest first."""

    revisions: List[RevisionSummary]


class NewNames(BaseModel):
    """The names a new world gives the seed's galaxy, star, planet and moon; ids are made from them."""

    galaxy: str
    star: str
    planet: str
    moon: str


class NewProject(BaseModel):
    """How a new project's world and maps start."""

    names: NewNames | None = Field(
        default=None,
        description="Rename the seed's Milky Way, Sol, Earth and Moon. Left out: "
        "the seed world as it is, without a galaxy.",
    )
    width: int | None = Field(
        default=None,
        ge=512,
        description="Pixel width of the planet's map; its moons get 4096. "
        "Left out or null on project:create: the world only, no maps.",
    )
    preset: str | None = Field(
        default=None,
        description="Start from a preset planet (desert, hothouse, ice, ocean or "
        "jungle, as `shamash map init --preset`) instead of the seed world.",
    )


class JobRequest(BaseModel):
    """Which build steps a job runs."""

    steps: List[str] | None = Field(
        default=None,
        description="Names from /v1/schema/build-steps, run in the build's "
        "order. Left out or null: every step.",
    )
    plates: bool = Field(
        default=False,
        description="Run `shamash map plates <dir> --overwrite` instead of a build: "
        "the first snapshot's plates generated anew from the convection and its wells; a "
        "drawn plates.gpkg is kept as plates.gpkg.bak. steps is ignored.",
    )
    next_snapshot: bool = Field(
        default=False,
        description="Run `shamash map next-snapshot <dir>` instead of a build: every "
        "body's latest snapshot starts the next one's drawing, <body>/tectonics/temp, "
        "from its present. steps is ignored.",
    )
    export: str | None = Field(
        default=None,
        description="Run `shamash map export` of this kind (qgis, blender, inkscape, "
        "photoshop, png or netcdf) for body into <project>/exports/<body>-<kind>/ instead of "
        "a build; steps is ignored.",
    )
    body: str | None = Field(default=None, description="The body to export, snapshot or extend.")
    snapshot_at: int | None = Field(
        default=None,
        gt=0,
        description="Run `shamash map snapshot <dir> --at N --body body` instead of a "
        "build: a snapshot of body N whole Myr before the present, its crust simulated "
        "up to it; steps is ignored.",
    )
    remove_snapshot: str | None = Field(
        default=None,
        description="Run `shamash map snapshot <dir> --remove ID --body body` instead of "
        "a build: the snapshot and its builds removed (not the present); steps is ignored.",
    )
    extend: int | None = Field(
        default=None,
        description="Run `shamash map extend <dir> --duration N --body body` instead of a "
        "build: positive, a new phase of N Myr from the present; negative, the latest "
        "phase shortened by N Myr; steps is ignored.",
    )
    remove_snapshots: bool = Field(
        default=False,
        description="With a negative extend: remove the snapshots after the new present "
        "(`--remove-snapshots`); without it such a shortening is refused.",
    )
    template: str | None = Field(
        default=None,
        description="Run `shamash map init <template> <dir> --template <template>` "
        "instead of a build, in the open project's empty folder: the template "
        "copied from the cache, its relief drawn and, when another orogen built "
        "its snapshots, Tectonics run again from their inputs; steps is ignored.",
    )
    repaint_texture: bool = Field(
        default=False,
        description="Run `shamash map texture <dir> --overwrite` instead of a build: "
        "the texture painted again where one was imported (kept as texture.png.bak); "
        "steps is ignored.",
    )
    verbose: bool = Field(
        default=False,
        description="Log every sub-step: core at DEBUG and every line the "
        "algorithms print. Otherwise core logs at INFO and lines that are no log "
        "record are left out, unless they follow a warning or an error.",
    )
    snapshot: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9_]+-[0-9]+$",
        description="Build for this snapshot (<body>-<years>, the star's age at its "
        "end) with `--snapshot ID`; left out: the latest.",
    )


class Well(BaseModel):
    """An upwelling or downwelling the generated plates follow."""

    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    kind: str = Field(description="up or down.")


class Wells(BaseModel):
    """A body's convection wells, replacing the ones in its map.yml."""

    wells: List[Well]


class Painter(BaseModel):
    """What a body is painted in: its map.svg or its map.psd."""

    painter: str = Field(description="inkscape or photoshop.")


class View(BaseModel):
    """How φ draws a body's map, kept in its map.yml under view."""

    ocean: bool | None = Field(None, description="Draw the ocean under the map where no raster covers it.")
    merged: bool | None = Field(
        None, description="Draw the continents of each moment as one mass, closed by 50 km."
    )
    live: bool | None = Field(
        None, description="Live preview: preview the shown layer at the playhead between snapshots."
    )
    render: "RenderMarkers | None" = Field(
        None, description="The timeline render's markers and frame count."
    )


class RenderMarkers(BaseModel):
    """The range a timeline render covers, in whole Myr before the present; empty means the whole timeline."""

    start: int | None = Field(None, ge=0, description="The start marker.")
    end: int | None = Field(None, ge=0, description="The end marker.")
    frames: int | None = Field(None, ge=1, description="How many frames to render.")


class SettingValues(BaseModel):
    """Numbers to set in one section of a body's map.yml; the rest stays."""

    values: Dict[str, int | float] = Field(
        description='Key to number, as in {"seed": 7}.'
    )


class Job(BaseModel):
    """One run of `shamash map build` on the open project."""

    id: int
    steps: List[str] | None
    state: str = Field(description="running, succeeded, failed or cancelled.")
    exit_code: int | None
    started: float = Field(description="Unix time.")
    ended: float | None
    events: int = Field(description="How many events the job has produced so far.")


class TemplateStatus(BaseModel):
    """Whether a template is in the cache, and its download."""

    template: str
    cached: bool = Field(description="The template is downloaded (or SHAMASH_TEMPLATE names a folder).")
    state: str = Field(description="idle, running or failed: the download.")
    done_mb: int = Field(description="MB downloaded so far.")
    total_mb: int | None = Field(description="MB to download, once known.")
    error: str | None = Field(description="Why the last download failed.")


class JobList(BaseModel):
    """The jobs since this server started, newest first."""

    jobs: List[Job]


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
