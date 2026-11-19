import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import shamash as sh

BLOCKED, READY, BUILT, STALE, OFF = "blocked", "ready", "built", "stale", "off"
COMMAND = re.compile(r"`shamash (map [a-z-]+|create)[^`]*`")
COMMANDS = {
    "map plates": "generate plate layout on Simulate Tectonics",
    "map tectonics": "Simulate Tectonics",
    "map terrain": "Shape Topography",
    "map climate": "Simulate Climate Zones",
    "map erosion": "Erosion, Rivers & Deserts",
    "map hydrology": "Erosion, Rivers & Deserts",
    "map deserts": "Erosion, Rivers & Deserts",
    "map networks": "Draw Networks",
    "map init": "map this body on the home page",
    "map refresh": "the automatic rebuild",
    "map qgis": "the automatic rebuild",
    "map blender": "the automatic rebuild",
    "create": "the Object Manager",
}


@dataclass(frozen=True)
class Step:
    name: str
    page: str
    missing: Callable
    output: Callable
    inputs: tuple
    off: Callable | None = None


@dataclass(frozen=True)
class State:
    step: Step
    state: str
    reason: str | None
    built: Path | None


def drawing(directory: Path, body_id: str) -> Path:
    found = sh.services.tectonics.plate_source(directory, body_id)
    if found is None:
        return sh.services.tectonics.phases(directory, body_id)[-1] / "plates.gpkg"
    source = found[0]
    return source / "plates.geojson" if source.is_dir() else source


def svg(directory: Path, body_id: str) -> Path:
    return sh.services.cartography.template_path(directory, body_id)


def png(directory: Path, body_id: str) -> Path:
    return directory / body_id / "map.png"


def needs_export(directory: Path, body_id: str, entry: dict) -> str | None:
    return None if png(directory, body_id).is_file() else "nothing exported yet: Generate World Map exports the SVGs"


def erosion_off(entry: dict) -> str | None:
    settings = sh.services.cartography.placement(entry, "erosion", sh.services.cartography.EROSION)
    return "erosion is off: set a duration in Myr and save" if settings["duration"] <= 0 else None


def nothing_missing(directory: Path, body_id: str, entry: dict) -> None:
    return None


def qgz(directory: Path, body_id: str) -> Path:
    return sh.services.cartography.qgis_folder(directory, body_id) / "{}.qgz".format(body_id)


def blend(directory: Path, body_id: str) -> Path:
    return directory / "blender" / "scene.blend"


tectonics, terrain, climate = sh.services.tectonics, sh.services.terrain, sh.services.climate
STEPS = (
    Step("tectonics", "tectonics", tectonics.missing, tectonics.output, (drawing,)),
    Step("terrain", "topography", terrain.missing, terrain.output, (tectonics.output,)),
    Step("climate", "climate", climate.missing, climate.output, (terrain.output,)),
    Step("erosion", "rivers", sh.services.erosion.missing, sh.services.erosion.output, (terrain.output,), erosion_off),
    Step("hydrology", "rivers", climate.climate_missing, sh.services.hydrology.output, (climate.output,)),
    Step("deserts", "rivers", climate.climate_missing, sh.services.deserts.output, (climate.output,)),
    Step("networks", "networks", climate.climate_missing, sh.services.networks.output, (climate.output,)),
    Step("export", "worldmap", nothing_missing, png, (svg,)),
    Step("qgis", "worldmap", needs_export, qgz, (png,)),
    Step("blender", "worldmap", nothing_missing, blend, (png,)),
)


def modified(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except FileNotFoundError:
        return None


def summary(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return None


def state(directory: Path, body_id: str, entry: dict, step: Step) -> State:
    reason = step.off(entry) if step.off else None
    if reason:
        return State(step, OFF, reason, None)
    reason = step.missing(directory, body_id, entry)
    if reason:
        return State(step, BLOCKED, worded(reason), None)
    built = step.output(directory, body_id)
    built_at = modified(built)
    if built_at is None:
        return State(step, READY, None, None)
    inputs = (source(directory, body_id) for source in step.inputs)
    newer = [path for path in inputs if (modified(path) or 0) > built_at]
    if newer:
        return State(step, STALE, "{} is newer".format(newer[0].relative_to(directory).as_posix()), built)
    return State(step, BUILT, None, built)


def body_states(project, body_id: str) -> dict | None:
    if not project.is_project or project.world_error:
        return None
    entry = project.manifest["bodies"][body_id]
    states = {}
    with sh.god.scope():
        sh.services.Worldloader().load(project.world or sh.services.BaseService.default_world_path())
        for step in STEPS:
            current = state(project.directory, body_id, entry, step)
            stale = [s.step.name for s in states.values() if s.step.output in step.inputs and s.state == STALE]
            if current.state == BUILT and stale:
                current = State(step, STALE, "{} is stale".format(stale[0]), current.built)
            states[step.name] = current
    return states


def worded(text: str) -> str:
    return COMMAND.sub(lambda found: COMMANDS.get(found[1], found[0]), text)


def first_open(states: dict) -> State | None:
    return next((s for s in states.values() if s.state in (BLOCKED, READY, STALE)), None)


def waiting(state: State | None, not_yet: str) -> str | None:
    if state is None:
        return "unknown while the world file does not load"
    if state.state in (BLOCKED, OFF):
        return state.reason
    return not_yet if state.state == READY else None


def stale_note(state: State) -> str:
    return "; stale: {}".format(state.reason) if state.state == STALE else ""
