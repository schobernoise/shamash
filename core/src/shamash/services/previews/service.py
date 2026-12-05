from __future__ import annotations

from contextvars import ContextVar
from pathlib import Path

import orogen
import shamash as sh

PREVIEW_RESOLUTION = {"tectonics": 5.0, "terrain": 1.0, "climate": 5.0}
PREVIEW_WIDTH = 2000
NEEDS = {
    "tectonics": (),
    "terrain": ("tectonics",),
    "climate": ("terrain",),
    "hydrology": ("climate",),
    "deserts": ("climate",),
    "networks": ("climate", "hydrology"),
    "texture": ("climate", "hydrology"),
}
STEPS = tuple(NEEDS)
FOLDER = "preview"

_previewing: ContextVar[frozenset] = ContextVar("previewing", default=frozenset())


def previewed(step: str) -> bool:
    return step in _previewing.get()


def folder(directory: Path, body_id: str, step: str) -> Path:
    return directory / body_id / step / FOLDER


def chain(step: str) -> list:
    needed, waiting = set(), [step]
    while waiting:
        current = waiting.pop()
        if current not in needed:
            needed.add(current)
            waiting.extend(NEEDS[current])
    return [name for name in STEPS if name in needed]


def preview(directory: Path, body_id: str, step: str) -> list:
    if step not in STEPS:
        raise ValueError(
            "no preview for {}; there are {}".format(step, ", ".join(STEPS))
        )
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    ran = []
    token = _previewing.set(frozenset())
    try:
        for current in chain(step):
            if current != step and _built(directory, body_id, entry, current):
                continue
            _previewing.set(_previewing.get() | {current})
            if current != step and _built(directory, body_id, entry, current):
                continue
            sh.logger.info(
                "%s: previewing %s %s",
                body_id,
                current,
                (
                    "at {:g} deg".format(PREVIEW_RESOLUTION[current])
                    if current in PREVIEW_RESOLUTION
                    else "{} px wide".format(PREVIEW_WIDTH)
                ),
            )
            RUNS[current](directory, body_id, entry)
            ran.append(current)
    finally:
        _previewing.reset(token)
    return ran


def _built(directory: Path, body_id: str, entry: dict, step: str) -> bool:
    if step == "tectonics":
        return sh.services.tectonics.reconstruction(directory, body_id) is not None
    if step == "terrain":
        return sh.services.terrain.current_dem(directory, body_id, entry).is_file()
    return getattr(sh.services, step).output(directory, body_id).is_file()


def _tectonics(directory: Path, body_id: str, entry: dict) -> None:
    needs = sh.services.tectonics.generation_needs(body_id)
    if needs:
        raise sh.core.exceptions.MapProjectError(
            str(folder(directory, body_id, "tectonics")),
            "a tectonics preview generates plates and needs {}".format(needs),
        )
    tectonics = sh.services.TectonicsService()
    tectonics._generate_body(
        directory,
        body_id,
        entry,
        sh.god.summons_companion(body_id, sh.models.Tectonics),
        overwrite=True,
    )
    source, read = sh.services.tectonics.plate_source(directory, body_id)
    timeline = sh.services.cartography.placement(
        entry, "tectonics", sh.services.cartography.TECTONICS
    )
    tectonics._prepare_body(directory, body_id, source, read, timeline)
    orogen.reconstruction.build(
        sh.services.tectonics.working_folder(directory, body_id), overwrite=True
    )


def _terrain(directory: Path, body_id: str, entry: dict) -> None:
    tectonics = sh.services.tectonics.reconstruction(directory, body_id)
    if tectonics is None:
        raise sh.core.exceptions.MapProjectError(
            str(folder(directory, body_id, "terrain")),
            "a terrain preview needs a reconstruction or a tectonics preview",
        )
    sh.services.TerrainService()._build_body(directory, body_id, entry, tectonics)


def _climate(directory: Path, body_id: str, entry: dict) -> None:
    reason = sh.services.climate.missing(directory, body_id, entry)
    if reason:
        raise sh.core.exceptions.MapProjectError(
            str(folder(directory, body_id, "climate")), reason
        )
    dem = sh.services.terrain.current_dem(directory, body_id, entry)
    sh.services.ClimateService()._build_body(directory, body_id, entry, dem)


def _inputs(directory: Path, body_id: str, entry: dict, step: str) -> tuple:
    reason = sh.services.climate.climate_missing(directory, body_id, entry)
    if reason:
        raise sh.core.exceptions.MapProjectError(
            str(folder(directory, body_id, step)), reason
        )
    return (
        sh.services.terrain.current_dem(directory, body_id, entry),
        sh.services.climate.climate_directory(directory, body_id),
    )


def _hydrology(directory: Path, body_id: str, entry: dict) -> None:
    dem, climate = _inputs(directory, body_id, entry, "hydrology")
    sh.services.HydrologyService()._build_body(
        directory, body_id, dict(entry, width=PREVIEW_WIDTH), dem, climate
    )


def _deserts(directory: Path, body_id: str, entry: dict) -> None:
    dem, climate = _inputs(directory, body_id, entry, "deserts")
    sh.services.DesertService()._build_body(directory, body_id, dem, climate)


def _networks(directory: Path, body_id: str, entry: dict) -> None:
    dem, climate = _inputs(directory, body_id, entry, "networks")
    sh.services.NetworkService()._build_body(
        directory, body_id, dict(entry, width=PREVIEW_WIDTH), dem, climate
    )


def _texture(directory: Path, body_id: str, entry: dict) -> None:
    _inputs(directory, body_id, entry, "texture")
    sh.services.TextureService()._build_body(
        directory, body_id, dict(entry, width=PREVIEW_WIDTH)
    )


RUNS = {
    "tectonics": _tectonics,
    "terrain": _terrain,
    "climate": _climate,
    "hydrology": _hydrology,
    "deserts": _deserts,
    "networks": _networks,
    "texture": _texture,
}
