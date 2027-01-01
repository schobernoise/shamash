from __future__ import annotations

import dataclasses
import io
import json
import os
import re
import tempfile
import threading
import unicodedata
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List

import yaml

import shamash as sh
import shamash_server as srv

NO_FILE_ETAG = '"none"'
TIME_FILE = "time.yml"
RESULTS = {
    "climate": ("climate.json", ("change_k", "converged")),
    "erosion": ("erosion.json", ("eroded_km3", "deposited_km3")),
    "networks": ("settlements.json", ("unplaced",)),
}
_writes = threading.Lock()


def root() -> Path:
    if srv.settings.project:
        return open_project().parent
    if not srv.settings.project_root:
        raise srv.errors.ProjectsDisabledError()
    return Path(srv.settings.project_root).resolve()


def open_project() -> Path:
    if not srv.settings.project:
        raise srv.errors.ProjectNotOpenError()
    return Path(srv.settings.project).resolve()


def list_projects() -> List[Dict[str, Any]]:
    shown = [open_project()] if srv.settings.project else sorted(root().iterdir())
    return [
        {
            "name": path.name,
            "bodies": list(sh.services.cartography.read_manifest(path)["bodies"]),
        }
        for path in shown
        if _is_map_project(path)
    ]


def _is_map_project(directory: Path) -> bool:
    return (directory / sh.services.cartography.MANIFEST).is_file() or bool(
        sh.services.cartography.mapped_bodies(directory)
    )


def describe_open() -> Dict[str, Any]:
    directory = open_project()
    return {
        "name": directory.name,
        "path": str(directory),
        "has_world": _world_file(directory).is_file(),
        "has_map": _is_map_project(directory),
    }


def open_world() -> tuple:
    directory = open_project()
    world = _world_file(directory)
    if not world.is_file():
        raise srv.errors.ProjectHasNoWorldError(directory.name)
    return world, etag(world)


def read_time() -> Dict[str, Any]:
    path = open_project() / TIME_FILE
    if not path.is_file():
        return srv.schemas.ProjectTime().model_dump()
    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return srv.schemas.ProjectTime.model_validate(loaded).model_dump()


def save_time(time: srv.schemas.ProjectTime) -> Dict[str, Any]:
    path = open_project() / TIME_FILE
    data = time.model_dump(exclude_none=True)
    with _writes:
        partial = path.with_name(path.name + ".tmp")
        partial.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        os.replace(partial, path)
    return time.model_dump()


def check_import(
    body_id: str, name: str, data: bytes, given: Dict[str, Any]
) -> Dict[str, Any]:
    directory = _open_body(body_id)
    with _uploaded(name, data) as path, _project_world(
        directory
    ), _import_refusals(name, path), sh.services.snapshots.chosen(given["snapshot"]):
        found = {
            "layers": sh.services.imports.layers(path, body_id),
            "report": None,
            "lines": [],
            "repairs": [],
        }
        if given["intent"]:
            report = sh.services.imports.report(
                *_import_arguments(directory, body_id, path, given)
            )
            found.update(_described(report))
        return found


def place_import(
    body_id: str,
    name: str,
    data: bytes,
    given: Dict[str, Any],
    build: bool,
    duration: float | None = None,
    give_motion: bool = False,
) -> Dict[str, Any]:
    directory = _open_body(body_id)
    active = srv.jobs.running()
    if active:
        raise srv.errors.JobRunningError(active.id)
    with _writes, _uploaded(name, data) as path, _project_world(
        directory
    ), _import_refusals(name, path), sh.services.snapshots.chosen(given["snapshot"]):
        report = sh.services.imports.place(
            *_import_arguments(directory, body_id, path, given),
            build=build,
            duration=duration,
            give_motion=give_motion,
        )
        return _described(report)


def _described(report: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "report": report,
        "lines": sh.services.imports.describe(report),
        "repairs": sh.services.imports.repairs(report),
    }


def import_skeleton(body_id: str) -> bytes:
    directory = _open_body(body_id)
    with tempfile.TemporaryDirectory() as folder, _project_world(directory):
        target = Path(folder) / "skeleton.gpkg"
        sh.services.imports.skeleton(body_id, target)
        return target.read_bytes()


def _open_body(body_id: str) -> Path:
    directory = open_project()
    if body_id not in sh.services.cartography.read_manifest(directory)["bodies"]:
        raise srv.errors.LayerNotFoundError(directory.name, body_id, "", "body")
    return directory


def _import_arguments(
    directory: Path, body_id: str, path: Path, given: Dict[str, Any]
) -> tuple:
    layer = given["layer"] or sh.services.imports.default_layer(path, given["intent"])
    return (
        directory,
        body_id,
        given["intent"],
        path,
        layer,
        given["continents_layer"],
        given["fields"],
    )


@contextmanager
def _uploaded(name: str, data: bytes):
    file_name = Path(name).name
    imports = sh.services.imports
    if Path(file_name).suffix.lower() not in (
        (imports.GEOPACKAGE,) + imports.GEOJSON + imports.IMAGES
    ):
        raise srv.errors.ImportRejectedError(
            file_name,
            "takes a GeoPackage (.gpkg), GeoJSON (.geojson, .json) or an image "
            "(.png, .tif, .tiff, .jpg, .jpeg)",
        )
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / file_name
        path.write_bytes(data)
        yield path


@contextmanager
def _import_refusals(name: str, path: Path):
    try:
        yield
    except (
        sh.core.exceptions.MapProjectError,
        sh.core.exceptions.PlateDrawingError,
        ValueError,
    ) as error:
        reason = getattr(error, "message", None) or str(error)
        raise srv.errors.ImportRejectedError(
            name, _relative(reason.replace(str(path), Path(name).name))
        ) from error


def save_world(if_match: str | None, text: str) -> str:
    world = _world_file(open_project())
    if if_match is None:
        raise srv.errors.PreconditionRequiredError(sh.services.cartography.WORLD_FILE)
    with _writes:
        current = etag(world)
        if if_match != current:
            raise srv.errors.WorldChangedError(current)
        partial = world.with_name(world.name + ".tmp")
        partial.write_text(text, encoding="utf-8")
        os.replace(partial, world)
        return etag(world)


SEED_IDS = {"galaxy": "milky_way", "star": "sol", "planet": "earth", "moon": "earth_moon_1"}


def id_from_name(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", folded.lower()).strip("_")


def renamed_ids(names: Dict[str, str]) -> Dict[str, str]:
    ids = {role: id_from_name(names[role]) for role in SEED_IDS}
    unnamed = [role for role, new_id in ids.items() if not new_id]
    if unnamed:
        raise srv.errors.NamesRejectedError(
            "the {} needs a name with a letter or digit".format(" and the ".join(unnamed))
        )
    star, planet = ids["star"], ids["planet"]
    renames = {
        **{SEED_IDS[role]: new_id for role, new_id in ids.items()},
        "solar_stable_habitable_orbit": star + "_stable_habitable_orbit",
        "earth_stable_orbit_1": planet + "_stable_orbit_1",
        **{"earth_" + part: planet + "_" + part for part in ("atmosphere", "biosphere", "magnetosphere", "tectonics")},
    }
    taken = [new_id for new_id in set(renames.values()) if list(renames.values()).count(new_id) > 1]
    if taken:
        raise srv.errors.NamesRejectedError(
            "two names give the same id: {}".format(", ".join(sorted(taken)))
        )
    return renames


def create_world(width: int | None, names: Dict[str, str] | None = None, preset: str | None = None) -> str:
    directory = open_project()
    world = _world_file(directory)
    renames = renamed_ids(names) if names else {}
    with _writes:
        if directory.exists() and any(directory.iterdir()):
            raise srv.errors.ProjectNotEmptyError(directory.name)
        if width is None and names is None and preset is None:
            directory.mkdir(parents=True, exist_ok=True)
            sh.services.BaseService.new_world(world)
            return etag(world)
        with sh.god.scope(), redirect_stdout(io.StringIO()), tempfile.TemporaryDirectory() as scratch:
            seed = sh.services.BaseService.default_world_path()
            if preset:
                seed = Path(scratch) / sh.services.cartography.WORLD_FILE
                sh.services.presets.write_world(preset, seed)
            loader = sh.services.Worldloader()
            loader.load(seed)
            if names:
                _name_world(loader, directory.name, names, renames)
            if names or preset:
                directory.mkdir(parents=True, exist_ok=True)
                loader.export(world)
            if width is not None:
                planet = sh.god.summons_all_of_type(sh.models.Planet)[0]
                sh.services.CartographyService().init_project(
                    planet._id,
                    directory,
                    world_path=world if names or preset else None,
                    width=width,
                    settings=sh.services.presets.map_settings(preset) if preset else None,
                )
        return etag(world)


def _name_world(loader, world_name: str, names: Dict[str, str], renames: Dict[str, str]) -> None:
    edit = sh.services.EditService()
    sh.services.neighbourhood.add_local_group()
    for galaxy in sh.god.summons_all_of_type(sh.models.Galaxy):
        if galaxy._id != SEED_IDS["galaxy"]:
            edit.delete(galaxy._id)
    for number, old_id in enumerate(renames):
        edit.rename(old_id, "renaming_{}".format(number))
    for number, new_id in enumerate(renames.values()):
        edit.rename("renaming_{}".format(number), new_id)
    for role, name in names.items():
        sh.god.summons(renames[SEED_IDS[role]]).name = name
    loader.world_name = world_name


def start_maps(width: int) -> List[str]:
    directory = open_project()
    world = _world_file(directory)
    with _writes, sh.god.scope(), redirect_stdout(io.StringIO()):
        sh.services.Worldloader().load(world)
        planet = sh.god.summons_all_of_type(sh.models.Planet)[0]
        sh.services.CartographyService().init_project(planet._id, directory, world_path=world, width=width)
    return sh.services.cartography.mapped_bodies(directory)


def fingerprint() -> Dict[str, Any]:
    directory = open_project()
    bodies = {}
    if _is_map_project(directory):
        cartography = sh.services.cartography
        manifest = cartography.read_manifest(directory)
        with _project_world(directory):
            bodies = {
                body_id: {
                    "map": etag(cartography.manifest_path(directory, body_id)),
                    "phases": [
                        folder.name
                        for folder in sh.services.tectonics.snapshot_folders(directory, body_id)
                    ],
                    "snapshots": [
                        folder.name for folder in sh.services.snapshots.marks(directory, body_id)
                    ],
                    "layers": {
                        layer.name: etag(layer.path)
                        for layer in cartography.map_layers(directory, body_id, entry)
                    },
                }
                for body_id, entry in manifest["bodies"].items()
            }
    return {"world": etag(_world_file(directory)), "bodies": bodies}


def _world_file(directory: Path) -> Path:
    return directory / sh.services.cartography.WORLD_FILE


def describe(name: str, snapshot: str | None = None, at: int | None = None) -> Dict[str, Any]:
    directory, manifest = _project(name)
    with _project_world(directory), sh.services.snapshots.chosen(
        snapshot
    ), sh.services.previews.moment(directory, at, manifest["bodies"]):
        bodies = [
            {
                "id": body_id,
                "name": sh.god.summons(body_id).name or body_id,
                "radius_m": sh.god.summons(body_id).radius,
                "grid": entry["grid"],
                "painter": sh.services.photoshop.painter(entry),
                "ocean": sh.services.cartography.has_ocean(body_id, entry),
                "boiled": (
                    sh.services.cartography.boiled_off(body_id)
                    if sh.services.cartography.stored_ocean(body_id, entry)
                    else None
                ),
                "view": sh.services.cartography.view_of(entry),
                "drawn_land": sh.services.terrain.holds_continents(directory, body_id),
                "layers": [
                    _layer_summary(directory, layer)
                    for layer in sh.services.cartography.map_layers(
                        directory, body_id, entry
                    )
                ],
            }
            for body_id, entry in manifest["bodies"].items()
        ]
        planet = _shown_planet(manifest)
    return {"name": name, "planet": planet, "bodies": bodies}


def _shown_planet(manifest: dict) -> str:
    try:
        return sh.services.cartography.mapped_planet(manifest)
    except sh.core.exceptions.MapProjectError:
        return next(iter(manifest["bodies"]))


def raster(
    name: str, body_id: str, layer_name: str, snapshot: str | None = None, at: int | None = None
) -> Path:
    with sh.services.snapshots.chosen(snapshot):
        layer = _layer(name, body_id, layer_name, at)
    if layer.kind != "raster":
        raise srv.errors.LayerNotFoundError(name, body_id, layer_name, "raster")
    return layer.path


def koppen(name: str, body_id: str, snapshot: str | None = None, at: int | None = None) -> list:
    return sh.services.climate.koppen_legend(raster(name, body_id, "koppen", snapshot, at).parent)


def point(
    name: str,
    body_id: str,
    lon: float,
    lat: float,
    snapshot: str | None = None,
    at: int | None = None,
) -> Dict[str, Any]:
    directory, entry = _body(name, body_id)
    with _project_world(directory), sh.services.snapshots.chosen(
        snapshot
    ), sh.services.previews.moment(directory, at, [body_id]):
        return sh.services.cartography.values_at(directory, body_id, entry, lon, lat)


def vector(
    name: str, body_id: str, layer_name: str, snapshot: str | None = None, at: int | None = None
) -> tuple:
    with sh.services.snapshots.chosen(snapshot):
        layer = _layer(name, body_id, layer_name, at)
    if layer.kind != "vector":
        raise srv.errors.LayerNotFoundError(name, body_id, layer_name, "vector")
    if not layer.editable:
        return layer.path, None, None
    features = sh.services.cartography.read_features(layer)
    return None, _collection(features), etag(layer.path)


def insert(
    name: str, body_id: str, layer_name: str, if_match: str | None, feature: dict
) -> dict:
    with _editing(name, body_id, layer_name, if_match) as layer:
        fid = sh.services.tectonics.gpkg.insert(
            layer.path,
            layer.table,
            feature["geometry"],
            feature.get("properties") or {},
        )
    return {"fid": fid, "etag": etag(layer.path)}


def update(
    name: str,
    body_id: str,
    layer_name: str,
    if_match: str | None,
    fid: int,
    feature: dict,
) -> dict:
    with _editing(name, body_id, layer_name, if_match) as layer:
        sh.services.tectonics.gpkg.update(
            layer.path,
            layer.table,
            fid,
            feature["geometry"],
            feature.get("properties") or {},
        )
    return {"fid": fid, "etag": etag(layer.path)}


def delete(
    name: str, body_id: str, layer_name: str, if_match: str | None, fid: int
) -> dict:
    with _editing(name, body_id, layer_name, if_match) as layer:
        sh.services.tectonics.gpkg.delete(layer.path, layer.table, fid)
    return {"fid": fid, "etag": etag(layer.path)}


def checked_feature(data: Any) -> dict:
    geometry = data.get("geometry") if isinstance(data, dict) else None
    properties = data.get("properties") if isinstance(data, dict) else None
    if (
        not isinstance(geometry, dict)
        or not isinstance(geometry.get("type"), str)
        or not isinstance(geometry.get("coordinates"), list)
        or not isinstance(properties or {}, dict)
    ):
        raise srv.errors.FeatureRejectedError(
            "feature",
            "Send a GeoJSON Feature: a geometry with a type and coordinates, and "
            "properties as an object.",
        )
    return {"geometry": geometry, "properties": properties or {}}


def etag(path: Path) -> str:
    if not path.is_file():
        return NO_FILE_ETAG
    stamps = [path.stat()]
    wal = path.with_name(path.name + "-wal")
    if wal.is_file():
        stamps.append(wal.stat())
    return '"{}"'.format(
        "-".join("{}.{}".format(s.st_mtime_ns, s.st_size) for s in stamps)
    )


@contextmanager
def _editing(name: str, body_id: str, layer_name: str, if_match: str | None):
    layer = _layer(name, body_id, layer_name)
    if not layer.editable:
        raise srv.errors.LayerNotFoundError(name, body_id, layer_name, "editable")
    if if_match is None:
        raise srv.errors.PreconditionRequiredError(layer_name)
    with _writes:
        current = etag(layer.path)
        if if_match != current:
            raise srv.errors.LayerChangedError(layer_name, current)
        if not layer.path.is_file():
            directory, _ = _project(name)
            with _project_world(directory):
                wkt = sh.services.CartographyService().crs(body_id, "geographic")
            sh.services.cartography.create_file(layer, wkt)
        try:
            yield layer
        except sh.core.exceptions.MapProjectError as error:
            raise srv.errors.FeatureRejectedError(
                layer_name, _relative(error.message)
            ) from error


def states(name: str, body_id: str, snapshot: str | None = None) -> Dict[str, Any]:
    directory, entry = _body(name, body_id)
    with _project_world(directory), sh.services.snapshots.chosen(snapshot):
        found = sh.services.pipeline.states(directory, body_id, entry)
    return {
        "states": [
            {
                "step": state.step.name,
                "state": state.state,
                "reason": state.reason,
                "imported": state.imported,
                "results": _results(state),
            }
            for state in found
        ]
    }


def _results(state) -> Dict[str, Any] | None:
    if state.step.name not in RESULTS or state.built is None:
        return None
    file, names = RESULTS[state.step.name]
    path = state.built.with_name(file)
    if not path.is_file():
        return None
    found = json.loads(path.read_text(encoding="utf-8"))
    return {name: found[name] for name in names if name in found}


def snapshots(name: str, body_id: str) -> Dict[str, Any]:
    directory, _ = _body(name, body_id)
    with _project_world(directory):
        latest = sh.services.snapshots.latest(directory, body_id)
        return {
            "latest": latest,
            "snapshots": [
                {
                    **entry,
                    "phase": _phase_of(directory, body_id, entry["snapshot"]),
                    "present": entry["snapshot"] == latest,
                    "folder": str(_snapshot_folder(directory, body_id, entry)),
                }
                for entry in sh.services.snapshots.built(directory, body_id)
            ],
        }


def _phase_of(directory: Path, body_id: str, snapshot: str) -> str | None:
    record = sh.services.snapshots.marks_directory(directory, body_id) / snapshot / "gplates" / "tectonics.json"
    return json.loads(record.read_text(encoding="utf-8")).get("phase") if record.is_file() else None


def _snapshot_folder(directory: Path, body_id: str, entry: dict) -> Path:
    body = Path(body_id)
    candidates = [body / sh.services.snapshots.MARKS / entry["snapshot"]] + [
        body / step / entry["snapshot"] for step in entry["steps"]
    ]
    return next((c for c in candidates if (directory / c).is_dir()), body)


def settings(name: str, body_id: str) -> Dict[str, Dict[str, Any]]:
    _, entry = _body(name, body_id)
    return {
        section: sh.services.cartography.placement(entry, section, defaults)
        for section, defaults in sh.services.cartography.PLACEMENTS.items()
    }


def set_settings(
    name: str, body_id: str, section: str, values: Dict[str, Any]
) -> Dict[str, Dict[str, Any]]:
    directory, _ = _body(name, body_id)
    with _writes:
        try:
            sh.services.cartography.set_body_settings(
                directory, body_id, section, values
            )
        except sh.core.exceptions.MapProjectError as error:
            raise srv.errors.SettingRejectedError(
                section, _relative(error.message)
            ) from error
        except ValueError as error:
            raise srv.errors.SettingRejectedError(section, str(error)) from error
    return settings(name, body_id)


def wells(name: str, body_id: str) -> List[Dict[str, Any]]:
    _, entry = _body(name, body_id)
    return list(entry.get("wells", []))


def set_wells(name: str, body_id: str, given: list) -> List[Dict[str, Any]]:
    directory, _ = _body(name, body_id)
    with _writes:
        try:
            sh.services.cartography.set_body_wells(directory, body_id, given)
        except sh.core.exceptions.MapProjectError as error:
            raise srv.errors.SettingRejectedError(
                "wells", _relative(error.message)
            ) from error
    return wells(name, body_id)


def set_painter(name: str, body_id: str, painter: str) -> str:
    directory, _ = _body(name, body_id)
    with _writes:
        try:
            sh.services.cartography.set_body_painter(directory, body_id, painter)
        except sh.core.exceptions.MapProjectError as error:
            raise srv.errors.SettingRejectedError(
                "painter", _relative(error.message)
            ) from error
    return painter


def set_view(name: str, body_id: str, view: dict) -> dict:
    directory, _ = _body(name, body_id)
    with _writes:
        sh.services.cartography.set_body_view(directory, body_id, view)
    return view


def frames(name: str, body_id: str) -> Dict[str, Any]:
    directory, _ = _body(name, body_id)
    with _project_world(directory):
        start = sh.services.snapshots.start_of(directory, body_id)
    return {**sh.services.tectonics.frames(directory, body_id), "start": start}


def frame(
    name: str, body_id: str, time: int, layer: str, phase: str | None = None
) -> Path:
    directory, _ = _body(name, body_id)
    latest = sh.services.tectonics.frames_folder(directory, body_id)
    known = {p.name: p for p in sh.services.tectonics.tectonic_folders(directory, body_id)}
    known[latest.name] = latest
    folder = known.get(phase or latest.name)
    missing = srv.errors.LayerNotFoundError(
        name, body_id, "{} at {} Ma of {}".format(layer, time, phase or latest.name), "frame"
    )
    if layer not in ("plates", "continents") or folder is None:
        raise missing
    times = sh.services.tectonics.frame_times(folder)
    if not times or not 0 <= time <= max(times):
        raise missing
    with _writes:
        return sh.services.tectonics.frame_at(folder, time, layer)


def merged_frame(
    name: str, body_id: str, time: int, layer: str, phase: str | None = None
) -> str:
    path = frame(name, body_id, time, layer, phase)
    if layer != "continents":
        raise srv.errors.LayerNotFoundError(name, body_id, "merged " + layer, "frame")
    directory, _ = _body(name, body_id)
    with _project_world(directory):
        radius = sh.god.summons(body_id).radius
    return sh.services.tectonics.merged_continents(path, radius)


def _body(name: str, body_id: str) -> tuple:
    directory, manifest = _project(name)
    if body_id not in manifest["bodies"]:
        raise srv.errors.LayerNotFoundError(name, body_id, "", "body")
    return directory, manifest["bodies"][body_id]


def _relative(message: str) -> str:
    return re.sub(re.escape(str(root())) + r"[\\/]", "", message)


def _project(name: str) -> tuple:
    base = root()
    directory = (base / name).resolve()
    if directory.parent != base or not _is_map_project(directory):
        raise srv.errors.ProjectNotFoundError(name)
    return directory, sh.services.cartography.read_manifest(directory)


def _layer(name: str, body_id: str, layer_name: str, at: int | None = None):
    directory, manifest = _project(name)
    if body_id not in manifest["bodies"]:
        raise srv.errors.LayerNotFoundError(name, body_id, layer_name, "body")
    with _project_world(directory), sh.services.previews.moment(directory, at, [body_id]):
        layers = sh.services.cartography.map_layers(
            directory, body_id, manifest["bodies"][body_id]
        )
    for layer in layers:
        if layer.name == layer_name and layer.path.resolve().is_relative_to(directory):
            return layer
    raise srv.errors.LayerNotFoundError(name, body_id, layer_name, "layer")


@contextmanager
def _project_world(directory: Path):
    with sh.god.scope():
        sh.services.Worldloader().load(sh.services.cartography.project_world(directory))
        yield


def _layer_summary(directory: Path, layer) -> Dict[str, Any]:
    return {
        "name": layer.name,
        "kind": layer.kind,
        "editable": layer.editable,
        "geometry": layer.geometry,
        "columns": [{"name": n, "type": t} for n, t in layer.columns],
        "file": layer.path.relative_to(directory).as_posix(),
        "etag": etag(layer.path),
        "step": layer.step,
        "preview": layer.preview,
    }


def _collection(features: list) -> Dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": f["fid"],
                "geometry": f["geometry"],
                "properties": f["properties"],
            }
            for f in features
        ],
    }


def layer_sources() -> dict:
    return {
        section: list(sources)
        for section, sources in sh.services.cartography.SECTION_SOURCES.items()
    }


def layer_ramps() -> dict:
    return {
        layer: {"unit": unit, "stops": [list(stop) for stop in stops]}
        for layer, (unit, stops) in sh.services.cartography.RAMPS.items()
    }


def setting_specs() -> dict:
    return {
        section: {
            field.name: _setting_spec(field) for field in dataclasses.fields(placement)
        }
        for section, placement in sh.services.cartography.SECTIONS.items()
    }


def _setting_spec(field: dataclasses.Field) -> dict:
    span = sh.utils.field_span(field)
    choices = sh.utils.field_choices(field)
    return {
        "description": sh.utils.field_description(field),
        "unit": sh.utils.field_stored_unit(field),
        "span": (
            None
            if span is None
            else dict(zip(("low", "high", "scale", "plausible"), span))
        ),
        "choices": None if choices is None else [list(choice) for choice in choices],
        "presets": sh.utils.field_presets(field),
    }
