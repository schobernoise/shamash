from __future__ import annotations

from contextvars import ContextVar
from pathlib import Path

import orogen
import shamash as sh

PREVIEW_RESOLUTION = {"tectonics": 5.0, "terrain": 1.0, "climate": 5.0}
STEPS = tuple(PREVIEW_RESOLUTION)
FOLDER = "preview"

_previewing: ContextVar[frozenset] = ContextVar("previewing", default=frozenset())


def previewed(step: str) -> bool:
    return step in _previewing.get()


def folder(directory: Path, body_id: str, step: str) -> Path:
    return directory / body_id / step / FOLDER


def preview(directory: Path, body_id: str, step: str) -> list:
    if step not in STEPS:
        raise ValueError(
            "no preview for {}; there are {}".format(step, ", ".join(STEPS))
        )
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    ran = []
    token = _previewing.set(frozenset())
    try:
        for current in STEPS[: STEPS.index(step) + 1]:
            if current != step and _built(directory, body_id, entry, current):
                continue
            _previewing.set(_previewing.get() | {current})
            if current != step and _built(directory, body_id, entry, current):
                continue
            sh.logger.info(
                "%s: previewing %s at %g deg",
                body_id,
                current,
                PREVIEW_RESOLUTION[current],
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
    return sh.services.climate.output(directory, body_id).is_file()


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
        sh.services.tectonics.phases(directory, body_id)[-1], overwrite=True
    )


def _terrain(directory: Path, body_id: str, entry: dict) -> None:
    phase = sh.services.tectonics.reconstruction(directory, body_id)
    if phase is None:
        raise sh.core.exceptions.MapProjectError(
            str(folder(directory, body_id, "terrain")),
            "a terrain preview needs a reconstruction or a tectonics preview",
        )
    sh.services.TerrainService()._build_body(directory, body_id, entry, phase)


def _climate(directory: Path, body_id: str, entry: dict) -> None:
    reason = sh.services.climate.missing(directory, body_id, entry)
    if reason:
        raise sh.core.exceptions.MapProjectError(
            str(folder(directory, body_id, "climate")), reason
        )
    dem = sh.services.terrain.current_dem(directory, body_id, entry)
    sh.services.ClimateService()._build_body(directory, body_id, entry, dem)


RUNS = {"tectonics": _tectonics, "terrain": _terrain, "climate": _climate}
