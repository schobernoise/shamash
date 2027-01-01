from __future__ import annotations

import hashlib
import json
import os
import shutil
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import orogen
import shamash as sh

DEGREE_STEPS = ("tectonics", "terrain", "climate")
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
CACHE = "preview-cache"
FINGERPRINT = "fingerprint.json"

_previewing: ContextVar[frozenset] = ContextVar("previewing", default=frozenset())
_moments: ContextVar[dict] = ContextVar("moments", default={})


def resolution() -> float:
    return sh.settings.config.preview_resolution


def previewed(step: str) -> bool:
    return step in _previewing.get()


def folder(directory: Path, body_id: str, step: str) -> Path:
    moment = moment_of(body_id)
    if moment:
        return directory / CACHE / body_id / moment / step
    return directory / body_id / step / FOLDER


def moment_of(body_id: str) -> str | None:
    return _moments.get().get(body_id)


def moment_id(directory: Path, body_id: str, at: int) -> str:
    phases = sh.services.tectonics.snapshot_folders(directory, body_id)
    if not phases:
        raise sh.core.exceptions.MapProjectError(
            str(sh.services.tectonics.tectonics_directory(directory, body_id)),
            "holds no snapshot; build Tectonics first",
        )
    present = sh.services.snapshots.years_of(phases[-1].name)
    return sh.services.snapshots.snapshot_id(body_id, present - at * 10**6)


@contextmanager
def moment(directory: Path, at: int | None, bodies):
    moments = (
        {}
        if at is None
        else {
            body_id: moment_id(directory, body_id, at)
            for body_id in bodies
            if sh.services.tectonics.snapshot_folders(directory, body_id)
        }
    )
    token = _moments.set(moments)
    try:
        yield
    finally:
        _moments.reset(token)


def cache_size(directory: Path) -> int:
    cache = directory / CACHE
    return sum(path.stat().st_size for path in cache.rglob("*") if path.is_file())


def clear_cache(directory: Path) -> int:
    size = cache_size(directory)
    if (directory / CACHE).exists():
        shutil.rmtree(directory / CACHE)
    sh.logger.info("cleared the preview cache (%d bytes)", size)
    return size


def chain(step: str) -> list:
    needed, waiting = set(), [step]
    while waiting:
        current = waiting.pop()
        if current not in needed:
            needed.add(current)
            waiting.extend(NEEDS[current])
    return [name for name in STEPS if name in needed]


def preview(directory: Path, body_id: str, step: str, at: int | None = None) -> list:
    if step not in STEPS:
        raise ValueError(
            "no preview for {}; there are {}".format(step, ", ".join(STEPS))
        )
    if at is not None:
        return _preview_moment(directory, body_id, step, at)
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
                    "at {:g} deg".format(resolution())
                    if current in DEGREE_STEPS
                    else "{} px wide".format(PREVIEW_WIDTH)
                ),
            )
            RUNS[current](directory, body_id, entry)
            ran.append(current)
    finally:
        _previewing.reset(token)
    return ran


def render_moments(
    directory: Path, body_id: str, step: str, start: int, end: int, frames: int
) -> list:
    first, last = max(start, end), min(start, end)
    count = max(1, min(frames, first - last + 1))
    spacing = (first - last) / max(count - 1, 1)
    ats = sorted({round(first - spacing * i) for i in range(count)}, reverse=True)
    built = {
        snapshot["snapshot"]
        for snapshot in sh.services.snapshots.built(directory, body_id)
        if step in snapshot["steps"]
    }
    return [at for at in ats if moment_id(directory, body_id, at) not in built]


def rendered(directory: Path, body_id: str, step: str) -> list:
    if not sh.services.tectonics.snapshot_folders(directory, body_id):
        return []
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    present = sh.services.snapshots.years_of(moment_id(directory, body_id, 0))
    found = []
    for root in sorted((directory / CACHE / body_id).glob("*")):
        if not sh.services.snapshots.is_snapshot_id(root.name, body_id):
            continue
        at, rest = divmod(present - sh.services.snapshots.years_of(root.name), 10**6)
        phase = sh.services.snapshots.phase_at(directory, body_id, present - at * 10**6)
        if rest or at < 1 or _stored_fingerprint(root) != _fingerprint(directory, body_id, phase):
            continue
        with moment(directory, at, [body_id]):
            previewing = _previewing.set(frozenset(chain(step)))
            try:
                if _built(directory, body_id, entry, step):
                    found.append(at)
            finally:
                _previewing.reset(previewing)
    return sorted(found)


def render(
    directory: Path, body_id: str, step: str, start: int, end: int, frames: int
) -> list:
    if step not in STEPS:
        raise ValueError(
            "no preview for {}; there are {}".format(step, ", ".join(STEPS))
        )
    ats = render_moments(directory, body_id, step, start, end, frames)
    sh.logger.info(
        "%s: rendering %s at %d moments from %d to %d Myr before the present",
        body_id,
        step,
        len(ats),
        max(start, end),
        min(start, end),
    )
    report = sh.utils.reporter("frames rendered")
    workers = max(1, min((os.process_cpu_count() or 2) - 1, len(ats)))
    with ProcessPoolExecutor(workers) as pool:
        running = [
            pool.submit(_render_frame, directory, body_id, step, at) for at in ats
        ]
        for done, future in enumerate(as_completed(running), 1):
            future.result()
            report(done, len(ats))
    return ats


def _render_frame(directory: Path, body_id: str, step: str, at: int) -> list:
    world = sh.services.cartography.project_world(directory)
    with sh.god.scope():
        sh.services.Worldloader().load(world)
        return _preview_moment(directory, body_id, step, at)


def _preview_moment(directory: Path, body_id: str, step: str, at: int) -> list:
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    moment = moment_id(directory, body_id, at)
    years = sh.services.snapshots.years_of(moment)
    phase = sh.services.snapshots.phase_at(directory, body_id, years)
    root = directory / CACHE / body_id / moment
    fingerprint = _fingerprint(directory, body_id, phase)
    if root.exists() and _stored_fingerprint(root) != fingerprint:
        shutil.rmtree(root)
        sh.logger.info("%s: the cached preview at %s is stale", body_id, moment)
    root.mkdir(parents=True, exist_ok=True)
    (root / FINGERPRINT).write_text(json.dumps({"fingerprint": fingerprint}), encoding="utf-8")
    ran = []
    moments = _moments.set({**_moments.get(), body_id: moment})
    previewing = _previewing.set(frozenset(chain(step)))
    try:
        for current in chain(step):
            if _built(directory, body_id, entry, current):
                continue
            sh.logger.info("%s: previewing %s at %s, %d Myr before the present", body_id, current, moment, at)
            if current == "tectonics":
                target = folder(directory, body_id, "tectonics") / sh.services.tectonics.TEMP
                target.parent.mkdir(parents=True, exist_ok=True)
                sh.services.snapshots.moment_into(phase, years, target)
            else:
                RUNS[current](directory, body_id, entry)
            ran.append(current)
    finally:
        _previewing.reset(previewing)
        _moments.reset(moments)
    if not ran:
        sh.logger.info("%s: %s at %s is cached", body_id, step, moment)
    return ran


def _fingerprint(directory: Path, body_id: str, phase: Path) -> str:
    settings = {
        key: value
        for key, value in sh.services.cartography.read_manifest(directory)["bodies"][body_id].items()
        if key not in ("view", "refreshed")
    }
    parts = [
        sh.__version__,
        str(resolution()),
        phase.name,
        str((phase / "next" / "plates.geojson").stat().st_mtime_ns),
        json.dumps(settings, sort_keys=True, default=str),
        (directory / sh.services.cartography.WORLD_FILE).read_text(encoding="utf-8"),
    ]
    if sh.services.terrain.uses_drawing(settings):
        land = sh.services.terrain.continents_path(directory, body_id)
        parts.append(str(sh.services.pipeline.modified(land)))
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def _stored_fingerprint(root: Path) -> str | None:
    try:
        return json.loads((root / FINGERPRINT).read_text(encoding="utf-8"))["fingerprint"]
    except (OSError, ValueError, KeyError):
        return None


def _built(directory: Path, body_id: str, entry: dict, step: str) -> bool:
    if step == "tectonics":
        return sh.services.tectonics.reconstruction(directory, body_id) is not None
    if step == "terrain":
        return sh.services.terrain.current_dem(directory, body_id, entry).is_file()
    output = getattr(sh.services, step).output(directory, body_id)
    if step == "networks" and output.is_file():
        cities = sh.services.networks.fixed_cities_path(directory, body_id)
        modified = sh.services.pipeline.modified
        return modified(output) >= (
            modified(cities) or 0
        ) and not sh.services.networks.removed_cities(directory, body_id, entry)
    return output.is_file()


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
    working = sh.services.tectonics.working_folder(directory, body_id)
    orogen.reconstruction.build(working, overwrite=True)
    sh.services.cartography.draw(working / "crust")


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
