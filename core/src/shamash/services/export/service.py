from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import shamash as sh

KINDS = ("qgis", "blender", "inkscape", "photoshop", "png", "netcdf")
SIDECARS = (".pgw", ".png.aux.xml")
HREF = re.compile(r'href="([^"#][^"]*)"')


def export(
    directory: Path, body_id: str, kind: str, target: Path, overwrite: bool = False
) -> list:
    if kind not in KINDS:
        raise ValueError(
            "export takes one of {} (got {!r})".format(", ".join(KINDS), kind)
        )
    _prepare(target, overwrite)
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    files = _collect(directory, body_id, entry, kind)
    for path in files:
        destination = target / path.relative_to(directory)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    sh.logger.info(
        "Exported %s's %s for %s to %s: %d files",
        body_id,
        kind,
        sh.services.snapshots.current(directory, body_id),
        target,
        len(files),
    )
    return files


def _prepare(target: Path, overwrite: bool) -> None:
    if target.exists() and any(target.iterdir()):
        if not overwrite:
            raise sh.core.exceptions.MapProjectError(
                str(target), "is not empty; pass --overwrite to replace what it holds"
            )
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)


def _collect(directory: Path, body_id: str, entry: dict, kind: str) -> list:
    build = sh.services.BuildService()
    if kind == "qgis":
        build.build(directory, ["qgis-inputs", "qgis"])
        folder = sh.services.cartography.qgis_folder(directory, body_id)
        return _with_references(
            directory, [folder / "{}.qgz".format(body_id)], folder / "project.json"
        )
    if kind == "blender":
        build.build(directory, ["blender-inputs", "blender"])
        folder = directory / "blender"
        return _with_references(
            directory, [folder / "scene.blend"], folder / "scene.json"
        )
    if kind == "inkscape":
        sh.services.snapshots.relink(directory, body_id)
        template = sh.services.cartography.template_path(directory, body_id)
        linked = [
            (template.parent / href).resolve()
            for href in HREF.findall(template.read_text(encoding="utf-8"))
            if "://" not in href and not href.startswith("data:")
        ]
        return _inside(directory, [template, *linked])
    if kind == "photoshop":
        sh.services.photoshop.template(directory, body_id, entry)
        return [sh.services.photoshop.psd_path(directory, body_id)]
    if kind == "netcdf":
        folder = sh.services.climate.climate_directory(directory, body_id)
        return [sh.services.climate.write_netcdf(folder, body_id)]
    rasters = [
        layer.path
        for layer in sh.services.cartography.map_layers(directory, body_id, entry)
        if layer.kind == "raster" and not layer.preview
    ]
    return _inside(directory, rasters)


def _with_references(directory: Path, products: list, record: Path) -> list:
    data = json.loads(record.read_text(encoding="utf-8"))
    referenced = [(record.parent / value).resolve() for value in _strings(data)]
    return _inside(directory, [*products, record, *referenced])


def _strings(value) -> list:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _inside(directory: Path, paths: list) -> list:
    root = directory.resolve()
    found = []
    for path in paths:
        resolved = Path(path).resolve()
        if not resolved.is_relative_to(root):
            continue
        files = (
            sorted(f for f in resolved.rglob("*") if f.is_file())
            if resolved.is_dir()
            else [resolved]
        )
        sidecars = [
            f.with_name(f.name.removesuffix(".png") + s)
            for f in files
            if f.suffix == ".png"
            for s in SIDECARS
        ]
        found += [f for f in [*files, *sidecars] if f.is_file() and f not in found]
    return [directory / path.relative_to(root) for path in found]
