import dataclasses
import json
import re
from pathlib import Path

import shamash as sh

core = sh.services.pipeline
BLOCKED, READY, BUILT, STALE, OFF = core.BLOCKED, core.READY, core.BUILT, core.STALE, core.OFF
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
    "map build": "Generate World Map",
    "map qgis": "the automatic rebuild",
    "map blender": "the automatic rebuild",
    "create": "the Object Manager",
}


PAGES = {
    "tectonics": "tectonics",
    "terrain": "topography",
    "climate": "climate",
    "erosion": "rivers",
    "hydrology": "rivers",
    "deserts": "rivers",
    "networks": "networks",
    "texture": "worldmap",
    "export": "worldmap",
    "qgis": "worldmap",
    "blender": "worldmap",
}
OFF_WORDS = {"erosion": "erosion is off: set a duration in Myr and save"}
State = core.State
modified = core.modified


def page(state: State) -> str:
    return PAGES[state.step.name]


def summary(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return None


def body_states(project, body_id: str) -> dict | None:
    if not project.is_project or project.world_error:
        return None
    entry = project.manifest["bodies"][body_id]
    with sh.god.scope():
        sh.services.Worldloader().load(project.world or sh.services.BaseService.default_world_path())
        found = sh.services.pipeline.states(project.directory, body_id, entry)
    return {
        state.step.name: dataclasses.replace(state, reason=reason(state))
        for state in found
    }


def reason(state: State) -> str | None:
    if state.state == OFF and state.step.name in OFF_WORDS:
        return OFF_WORDS[state.step.name]
    return state.reason and worded(state.reason)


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
