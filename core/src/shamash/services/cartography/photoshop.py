from __future__ import annotations

import math
from pathlib import Path

import numpy
import orogen.grid

import shamash as sh

PAINTERS = ("inkscape", "photoshop")
OWNED = " (shamash)"
GUIDE = "guide"
GRID_STROKES = (("minor", "#bbbbbb", 1.0), ("major", "#555555", 3.0))


def painter(entry: dict) -> str:
    return entry.get("painter", "inkscape")


def psd_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / "photoshop" / "map.psd"


def channel_of(name: str) -> str | None:
    return next(
        (c for c in sh.services.svg.CHANNELS if name == c or name.startswith(c + " ")),
        None,
    )


def grey_rgba(grey: numpy.ndarray) -> numpy.ndarray:
    return numpy.dstack([grey, grey, grey, numpy.full_like(grey, 255)])


def fitted(pixels: numpy.ndarray, width: int, height: int) -> numpy.ndarray:
    if pixels.shape[:2] == (height, width):
        return pixels
    rows = numpy.arange(height) * pixels.shape[0] // height
    cols = numpy.arange(width) * pixels.shape[1] // width
    return pixels[rows][:, cols]


def grid_lines(entry: dict, width: int, height: int) -> numpy.ndarray:
    rgba = numpy.zeros((height, width, 4), numpy.uint8)
    scale = width / sh.services.svg.REFERENCE_WIDTH
    major, minor = entry["grid"]["major"], entry["grid"]["minor"]
    for kind, colour, stroke in GRID_STROKES:
        step, skip = (minor, major) if kind == "minor" else (major, None)
        half = max(stroke * scale, 1.0) / 2
        value = [int(colour[i : i + 2], 16) for i in (1, 3, 5)] + [255]
        for lon in sh.services.cartography.service._multiples(step, 180, skip):
            x = (lon + 180) / 360 * width
            rgba[:, max(0, math.floor(x - half)) : min(width, math.ceil(x + half))] = (
                value
            )
        for lat in sh.services.cartography.service._multiples(step, 90, skip):
            y = (90 - lat) / 180 * height
            rgba[max(0, math.floor(y - half)) : min(height, math.ceil(y + half))] = (
                value
            )
    return rgba


def sources(directory: Path, body_id: str, entry: dict) -> list:
    dem = sh.services.terrain.current_dem(directory, body_id, entry).with_name(
        "dem_8bit.png"
    )
    water = sh.services.hydrology.hydrology_directory(directory, body_id) / "water.png"
    night = sh.services.networks.networks_directory(directory, body_id) / "night.png"
    texture = sh.services.texture.output(directory, body_id)
    return [
        (
            "height dem" + OWNED,
            False,
            dem,
            lambda: grey_rgba(orogen.grid.read_png8(dem)),
        ),
        ("height", False, None, None),
        ("water hydrology" + OWNED, False, water, lambda: orogen.grid.read_rgba(water)),
        ("water", False, None, None),
        ("night lights" + OWNED, False, night, lambda: orogen.grid.read_rgba(night)),
        ("night", False, None, None),
        ("clouds", False, None, None),
        (
            "map texture" + OWNED,
            True,
            texture,
            lambda: orogen.grid.read_rgba(texture),
        ),
        ("map", True, None, None),
        (
            GUIDE + " grid" + OWNED,
            True,
            sh.services.cartography.manifest_path(directory, body_id),
            None,
        ),
    ]


def template(directory: Path, body_id: str, entry: dict) -> bool:
    path = psd_path(directory, body_id)
    width = entry["width"]
    height = width // 2
    psd = sh.services.psd
    document = psd.read(path) if path.is_file() else psd.Document(width, height)
    if (document.width, document.height) != (width, height):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "is {}x{}, the map is {}x{}".format(
                document.width, document.height, width, height
            ),
        )
    written = path.stat().st_mtime if path.is_file() else -math.inf
    previous = None
    for name, visible, source, load in sources(directory, body_id, entry):
        layer = document.layer(name)
        if layer is None and source is not None and not source.is_file():
            continue
        if layer is None:
            layer = psd.Layer(name, visible=visible)
            at = document.layers.index(previous) + 1 if previous else 0
            document.layers.insert(at, layer)
            layer.put(numpy.zeros((0, 0, 4), numpy.uint8))
        if (
            source is not None
            and source.is_file()
            and (layer.record is None or source.stat().st_mtime > written)
        ):
            pixels = (
                grid_lines(entry, width, height)
                if load is None
                else fitted(load(), width, height)
            )
            layer.put(pixels)
        previous = layer
    changed = psd.write(path, document)
    if changed:
        sh.logger.info("Wrote %s", path)
    return changed


def export(directory: Path, body_id: str, entry: dict) -> list:
    path = psd_path(directory, body_id)
    document = sh.services.psd.read(path)
    width, height = document.width, document.height
    composite = sh.services.psd.composite
    painted = [
        layer
        for layer in document.layers
        if layer.visible
        and channel_of(layer.name) is None
        and not layer.name.startswith(GUIDE)
    ]
    written = [directory / body_id / "map.png"]
    orogen.grid.write_rgba(written[0], composite(painted, width, height))
    grey = sh.services.cartography.snapped_elevation(body_id, entry["elevation"])[1]
    for name in sh.services.svg.CHANNELS:
        layers = [layer for layer in document.layers if channel_of(layer.name) == name]
        target = directory / body_id / "{}.png".format(name)
        if name == "height":
            base = grey_rgba(numpy.full((height, width), grey, numpy.uint8))
            rgb = composite(layers, width, height, base)[..., :3].astype(numpy.float32)
            luma = numpy.rint(
                rgb @ numpy.array([0.2126, 0.7152, 0.0722], numpy.float32)
            )
            sixteen = (luma.astype(numpy.uint16) * 257).astype(">u2")
            orogen.grid.write_png(
                target, sixteen.view(numpy.uint8).reshape(height, -1), width, 16, 0
            )
        else:
            orogen.grid.write_rgba(target, composite(layers, width, height))
        written.append(target)
    return written
