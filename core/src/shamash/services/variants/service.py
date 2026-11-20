from __future__ import annotations

import re
import shutil
from pathlib import Path

import yaml

import shamash as sh

STEPS = ("terrain", "climate", "erosion", "hydrology", "deserts", "networks", "texture")
UPSTREAM = {
    "terrain": (),
    "climate": ("terrain", "erosion"),
    "erosion": ("terrain", "climate"),
    "hydrology": ("terrain", "erosion", "climate"),
    "deserts": ("terrain", "erosion", "climate"),
    "networks": ("terrain", "erosion", "climate", "hydrology"),
    "texture": ("terrain", "erosion", "climate", "hydrology"),
}
DRAWINGS = {"networks": "cities.gpkg", "erosion": "aoi.gpkg"}
RECORD = "variant.yml"


def chosen(directory: Path, body_id: str, step: str) -> int:
    path = sh.services.cartography.manifest_path(directory, body_id)
    if not path.is_file():
        return 1
    body = sh.services.cartography.read_body(path, body_id)
    return body.get("variants", {}).get(step, 1)


def folder(directory: Path, body_id: str, step: str) -> Path:
    if sh.services.previews.previewed(step):
        return sh.services.previews.folder(directory, body_id, step)
    return directory / body_id / step / "v{}".format(chosen(directory, body_id, step))


def numbers(directory: Path, body_id: str, step: str) -> list:
    root = directory / body_id / step
    if not root.is_dir():
        return []
    return sorted(
        int(path.name[1:])
        for path in root.iterdir()
        if path.is_dir() and re.fullmatch(r"v[1-9]\d*", path.name)
    )


def choose(directory: Path, body_id: str, step: str, number: int) -> None:
    existing = numbers(directory, body_id, step)
    if number not in existing:
        raise sh.core.exceptions.MapProjectError(
            str(directory / body_id / step),
            "has no v{}; its variants are {}".format(
                number, ", ".join("v{}".format(n) for n in existing) or "none yet"
            ),
        )
    sh.services.cartography.set_body_variant(directory, body_id, step, number)
    relink(directory, body_id)


def branch(directory: Path, body_id: str, step: str) -> int:
    source = folder(directory, body_id, step)
    number = max(numbers(directory, body_id, step), default=0) + 1
    target = directory / body_id / step / "v{}".format(number)
    if source.is_dir():
        shutil.copytree(source, target, ignore=shutil.ignore_patterns(RECORD))
    else:
        target.mkdir(parents=True)
    sh.services.cartography.set_body_variant(directory, body_id, step, number)
    relink(directory, body_id)
    sh.logger.info(
        "Started %s v%d of %s as a copy of %s", step, number, body_id, source.name
    )
    return number


def record(directory: Path, body_ids: list, step: str) -> None:
    for body_id in body_ids:
        made = {
            upstream: chosen(directory, body_id, upstream)
            for upstream in UPSTREAM[step]
            if folder(directory, body_id, upstream).is_dir()
        }
        (folder(directory, body_id, step) / RECORD).write_text(
            yaml.safe_dump({"made_from": made}, sort_keys=False), encoding="utf-8"
        )


def made_from(directory: Path, body_id: str, step: str) -> dict | None:
    path = folder(directory, body_id, step) / RECORD
    if not path.is_file():
        return None
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("made_from", {})


def mismatches(directory: Path, body_id: str) -> list:
    found = []
    for step in STEPS:
        for upstream, number in (made_from(directory, body_id, step) or {}).items():
            now = chosen(directory, body_id, upstream)
            if number != now:
                found.append(
                    "{} v{} of {} was made from {} v{}; {} v{} is chosen".format(
                        step,
                        chosen(directory, body_id, step),
                        body_id,
                        upstream,
                        number,
                        upstream,
                        now,
                    )
                )
    return found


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
        (g for g in document.getroot() if g.get("id") == sh.services.cartography.service.TEXTURE_LAYER),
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
        sh.logger.info("Linked the channels of %s to its chosen variants", template)


def move_into_variants(directory: Path, body_id: str) -> bool:
    moved = []
    for step in STEPS:
        root = directory / body_id / step
        if not root.is_dir() or numbers(directory, body_id, step):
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
        (root / "v1").mkdir()
        for path in outputs:
            path.rename(root / "v1" / path.name)
        moved.append(step)
    if not moved:
        return False
    template = sh.services.cartography.template_path(directory, body_id)
    for path in (template, template.with_name("map.svg.bak")):
        if path.is_file():
            document = sh.services.svg.read(path)
            _link_into_v1(document, moved)
            sh.services.svg.write(document, path)
    sh.logger.warning(
        "Moved the outputs of %s's %s into v1/ each, the first variant",
        body_id,
        ", ".join(moved),
    )
    return True


def _link_into_v1(document, steps: list) -> None:
    name = "{%s}href" % sh.services.svg.XLINK
    for element in document.iter():
        target = element.get(name) or ""
        for step in steps:
            if target.startswith("../{}/".format(step)):
                element.set(name, "../{}/v1/{}".format(step, target[len(step) + 4 :]))
