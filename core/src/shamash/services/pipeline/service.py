from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import shamash as sh

BLOCKED, READY, BUILT, STALE, OFF = "blocked", "ready", "built", "stale", "off"


@dataclass(frozen=True)
class Step:
    name: str
    missing: Callable
    output: Callable
    inputs: tuple
    off: Callable | None = None
    imported: Callable | None = None
    changed: Callable | None = None


@dataclass(frozen=True)
class State:
    step: Step
    state: str
    reason: str | None
    built: Path | None
    imported: str | None = None


def drawing(directory: Path, body_id: str) -> Path:
    folder = sh.services.tectonics.chosen_folder(directory, body_id)
    found = sh.services.tectonics.plate_source(directory, body_id, folder)
    if found is None:
        return folder / "plates.gpkg"
    source = found[0]
    return source / "plates.geojson" if source.is_dir() else source


def svg(directory: Path, body_id: str) -> Path:
    return sh.services.cartography.painting_path(directory, body_id)


def png(directory: Path, body_id: str) -> Path:
    return directory / body_id / "map.png"


def qgz(directory: Path, body_id: str) -> Path:
    return sh.services.cartography.qgis_folder(directory, body_id) / "{}.qgz".format(
        body_id
    )


def blend(directory: Path, body_id: str) -> Path:
    return directory / "blender" / "scene.blend"


def needs_export(directory: Path, body_id: str, entry: dict) -> str | None:
    if png(directory, body_id).is_file():
        return None
    return "nothing exported yet: run `shamash map build` to export the SVGs"


def nothing_missing(directory: Path, body_id: str, entry: dict) -> None:
    return None


def erosion_off(entry: dict) -> str | None:
    settings = sh.services.cartography.placement(
        entry, "erosion", sh.services.cartography.EROSION
    )
    if settings["duration"] <= 0:
        return "erosion is off: set erosion.duration in Myr"
    return None


def _steps() -> tuple:
    services = sh.services
    tectonics, terrain, climate = services.tectonics, services.terrain, services.climate
    return (
        Step(
            "tectonics",
            tectonics.missing,
            tectonics.output,
            (drawing,),
            changed=tectonics.changed_land,
        ),
        Step(
            "terrain",
            terrain.missing,
            terrain.output,
            (tectonics.moment_output,),
            imported=terrain.imported_from,
            changed=terrain.changed_land,
        ),
        Step("climate", climate.missing, climate.output, (terrain.output,)),
        Step(
            "erosion",
            services.erosion.missing,
            services.erosion.output,
            (terrain.output,),
            erosion_off,
        ),
        Step(
            "hydrology",
            climate.climate_missing,
            services.hydrology.output,
            (climate.output,),
        ),
        Step(
            "deserts",
            climate.climate_missing,
            services.deserts.output,
            (climate.output,),
        ),
        Step(
            "networks",
            climate.climate_missing,
            services.networks.output,
            (
                climate.output,
                services.hydrology.output,
                services.networks.fixed_cities_path,
            ),
            changed=services.networks.removed_cities,
        ),
        Step(
            "texture",
            services.texture.missing,
            services.texture.output,
            (climate.output, services.hydrology.output),
            imported=services.texture.imported_from,
        ),
        Step("export", nothing_missing, png, (svg,)),
        Step("qgis", needs_export, qgz, (png,)),
        Step("blender", nothing_missing, blend, (png,)),
    )


def modified(path: Path) -> float | None:
    try:
        written = path.stat().st_mtime
    except FileNotFoundError:
        return None
    wal = path.with_name(path.name + "-wal")
    try:
        unmerged = wal.stat()
    except FileNotFoundError:
        return written
    return max(written, unmerged.st_mtime) if unmerged.st_size else written


def _state(directory: Path, body_id: str, entry: dict, step: Step) -> State:
    reason = step.off(entry) if step.off else None
    if reason:
        return State(step, OFF, reason, None)
    source = step.imported(directory, body_id) if step.imported else None
    if source:
        built = step.output(directory, body_id)
        return State(step, BUILT, "imported from {}".format(source), built, source)
    reason = step.missing(directory, body_id, entry)
    if reason:
        return State(step, BLOCKED, reason, None)
    built = step.output(directory, body_id)
    built_at = modified(built)
    if built_at is None:
        return State(step, READY, None, None)
    inputs = (source(directory, body_id) for source in step.inputs)
    newer = [path for path in inputs if (modified(path) or 0) > built_at]
    if newer:
        return State(
            step,
            STALE,
            "{} is newer".format(newer[0].relative_to(directory).as_posix()),
            built,
        )
    reason = step.changed(directory, body_id, entry) if step.changed else None
    return State(step, STALE if reason else BUILT, reason, built)


def states(directory: Path, body_id: str, entry: dict) -> list:
    found = []
    for step in _steps():
        current = _state(directory, body_id, entry, step)
        stale = [
            earlier.step.name
            for earlier in found
            if earlier.step.output in step.inputs and earlier.state == STALE
        ]
        if current.state == BUILT and stale and not current.imported:
            current = State(step, STALE, "{} is stale".format(stale[0]), current.built)
        found.append(current)
    return found


STEPS = (
    "tectonics",
    "terrain",
    "climate",
    "erosion",
    "hydrology",
    "deserts",
    "networks",
    "texture",
    "export",
    "qgis",
    "blender",
)
