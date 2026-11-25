from __future__ import annotations

import re
import shutil
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import yaml

import shamash as sh

STEPS = ("terrain", "climate", "erosion", "hydrology", "deserts", "networks", "texture")
PREFIX = "snapshot-"
DRAWINGS = {"networks": "cities.gpkg", "erosion": "aoi.gpkg"}
VARIANT = re.compile(r"v[1-9]\d*")

_chosen: ContextVar[int | None] = ContextVar("snapshot", default=None)


@contextmanager
def chosen(number: int | None):
    token = _chosen.set(number)
    try:
        yield
    finally:
        _chosen.reset(token)


def chosen_number() -> int | None:
    return _chosen.get()


def number_of(phase: Path) -> int:
    return int(phase.name[len(sh.services.tectonics.PHASE) :])


def latest(directory: Path, body_id: str) -> int:
    reconstructed = sh.services.tectonics.latest_reconstruction(directory, body_id)
    phase = reconstructed or sh.services.tectonics.phases(directory, body_id)[-1]
    return number_of(phase)


def current(directory: Path, body_id: str) -> int:
    number = _chosen.get()
    return latest(directory, body_id) if number is None else number


def folder(directory: Path, body_id: str, step: str) -> Path:
    if sh.services.previews.previewed(step):
        return sh.services.previews.folder(directory, body_id, step)
    return (
        directory / body_id / step / "{}{}".format(PREFIX, current(directory, body_id))
    )


def numbers(directory: Path, body_id: str, step: str) -> list:
    root = directory / body_id / step
    if not root.is_dir():
        return []
    return sorted(
        int(path.name[len(PREFIX) :])
        for path in root.iterdir()
        if path.is_dir() and re.fullmatch(PREFIX + r"[1-9]\d*", path.name)
    )


def built(directory: Path, body_id: str) -> list:
    return [
        {
            "snapshot": number_of(phase),
            "phase": phase.name,
            "steps": [
                step
                for step in STEPS
                if number_of(phase) in numbers(directory, body_id, step)
                and any(
                    (
                        directory
                        / body_id
                        / step
                        / "{}{}".format(PREFIX, number_of(phase))
                    ).iterdir()
                )
            ],
        }
        for phase in sh.services.tectonics.phases(directory, body_id)
    ]


def remove_latest(directory: Path, body_id: str) -> int:
    number = number_of(sh.services.tectonics.phases(directory, body_id)[-1])
    removed = sh.services.tectonics.remove_latest_phase(directory, body_id)
    keep = bool(sh.settings.config.keep_removed_snapshots)
    if not keep:
        shutil.rmtree(removed)
    for step in STEPS:
        target = directory / body_id / step / "{}{}".format(PREFIX, number)
        if not target.exists():
            continue
        if keep:
            kept = target.with_name(target.name + ".removed")
            if kept.exists():
                shutil.rmtree(kept)
            target.rename(kept)
        else:
            shutil.rmtree(target)
    sh.logger.info(
        "%s: removed snapshot %d and its builds%s",
        body_id,
        number,
        ", kept as .removed" if keep else "",
    )
    return number


def href(directory: Path, body_id: str, path: Path) -> str:
    return "../" + path.relative_to(directory / body_id).as_posix()


def relink(directory: Path, body_id: str) -> None:
    template = sh.services.cartography.template_path(directory, body_id)
    if not template.is_file():
        return
    entry = sh.services.cartography.read_body(
        sh.services.cartography.manifest_path(directory, body_id), body_id
    )
    dem = sh.services.terrain.current_dem(directory, body_id, entry)
    targets = (
        ("height", sh.services.terrain.IMAGE_ID, dem.with_name("dem_8bit.png")),
        (
            "water",
            sh.services.hydrology.IMAGE_ID,
            sh.services.hydrology.hydrology_directory(directory, body_id) / "water.png",
        ),
        (
            "night",
            sh.services.networks.NIGHT_IMAGE_ID,
            sh.services.networks.networks_directory(directory, body_id) / "night.png",
        ),
    )
    document = sh.services.svg.read(template)
    texture = sh.services.texture.output(directory, body_id)
    base = next(
        (
            g
            for g in document.getroot()
            if g.get("id") == sh.services.cartography.service.TEXTURE_LAYER
        ),
        None,
    )
    if base is not None and texture.is_file():
        sh.services.svg.put_image(
            base,
            sh.services.cartography.service.TEXTURE_IMAGE,
            href(directory, body_id, texture),
            entry["width"],
        )
    for name, image_id, path in targets:
        channel = sh.services.svg.channel(document, name)
        if channel is not None and path.is_file():
            sh.services.svg.put_image(
                channel, image_id, href(directory, body_id, path), entry["width"]
            )
    if sh.services.svg.write(
        document, template, backup=template.with_name("map.svg.bak")
    ):
        sh.logger.info(
            "Linked the channels of %s to snapshot %d",
            template,
            current(directory, body_id),
        )


def move_into_snapshots(directory: Path, body_id: str) -> bool:
    manifest = sh.services.cartography.manifest_path(directory, body_id)
    raw = (
        yaml.safe_load(manifest.read_text(encoding="utf-8"))
        if manifest.is_file()
        else {}
    )
    variants = (raw or {}).get("variants") or {}
    target = "{}{}".format(PREFIX, latest(directory, body_id))
    moved = []
    for step in STEPS:
        root = directory / body_id / step
        if not root.is_dir() or numbers(directory, body_id, step):
            continue
        kept = [p for p in root.iterdir() if p.is_dir() and VARIANT.fullmatch(p.name)]
        if kept:
            chosen_variant = root / "v{}".format(variants.get(step, 1))
            if not chosen_variant.is_dir():
                chosen_variant = sorted(kept, key=lambda p: int(p.name[1:]))[-1]
            (chosen_variant / "variant.yml").unlink(missing_ok=True)
            chosen_variant.rename(root / target)
            for other in kept:
                if other.exists():
                    shutil.rmtree(other)
            moved.append(step)
            continue
        drawing = DRAWINGS.get(step)
        outputs = [
            path
            for path in root.iterdir()
            if not (drawing and path.name.startswith(drawing))
            and path.name != sh.services.previews.FOLDER
        ]
        if not outputs:
            continue
        (root / target).mkdir()
        for path in outputs:
            path.rename(root / target / path.name)
        moved.append(step)
    if "variants" in (raw or {}):
        sh.services.cartography.remove_body_key(directory, body_id, "variants")
    if not moved:
        return False
    for path in _templates(directory, body_id):
        document = sh.services.svg.read(path)
        _link_into(document, moved, target)
        sh.services.svg.write(document, path)
    sh.logger.warning(
        "Moved %s's %s into %s/ each: builds belong to snapshots now, and the variants "
        "that were not chosen are deleted",
        body_id,
        ", ".join(moved),
        target,
    )
    return True


def _templates(directory: Path, body_id: str) -> list:
    template = sh.services.cartography.template_path(directory, body_id)
    return [
        path for path in (template, template.with_name("map.svg.bak")) if path.is_file()
    ]


def _link_into(document, steps: list, target: str) -> None:
    name = "{%s}href" % sh.services.svg.XLINK
    for element in document.iter():
        link = element.get(name) or ""
        for step in steps:
            prefix = "../{}/".format(step)
            if not link.startswith(prefix):
                continue
            rest = link[len(prefix) :]
            head, _, tail = rest.partition("/")
            inner = tail if VARIANT.fullmatch(head) else rest
            element.set(name, "{}{}/{}".format(prefix, target, inner))
