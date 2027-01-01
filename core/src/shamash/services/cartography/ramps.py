from __future__ import annotations

import json
from pathlib import Path

import numpy
import orogen.grid
import orogen.relief

import shamash as sh

TEMPERATURE = (
    "°C",
    (
        (-80, "#120833"),
        (-40, "#2c1a6b"),
        (-10, "#4f8fd0"),
        (0, "#e8f4ff"),
        (15, "#f7d26a"),
        (30, "#c0272d"),
        (60, "#560a1a"),
    ),
)
HEIGHT = ("m", orogen.relief.RAMP)
RAMPS = {
    "dem": HEIGHT,
    "terrain-dem": HEIGHT,
    "erosion-change": (
        "m",
        (
            (-1000, "#b2182b"),
            (-100, "#ef8a62"),
            (0, "#f7f7f7"),
            (100, "#67a9cf"),
            (1000, "#2166ac"),
        ),
    ),
    "temperature": TEMPERATURE,
    "warmest-month": TEMPERATURE,
    "coldest-month": TEMPERATURE,
    "precipitation": (
        "mm",
        (
            (0, "#f5e6c4"),
            (250, "#d9b26f"),
            (750, "#8cc56a"),
            (1500, "#2f9b5a"),
            (3000, "#1d4f91"),
        ),
    ),
    "sea-ice": ("months", ((0, "#5a95c8"), (12, "#ffffff"))),
    "runoff": (
        "mm",
        (
            (0, "#f5e6c4"),
            (50, "#d9b26f"),
            (200, "#8cc56a"),
            (600, "#2f9b5a"),
            (1500, "#1d4f91"),
        ),
    ),
    "seafloor-age": (
        "Myr",
        (
            (0, "#b2182b"),
            (20, "#ef8a62"),
            (60, "#f7d26a"),
            (120, "#8cc5a0"),
            (180, "#3f78b5"),
            (260, "#1b3f7a"),
        ),
    ),
    "crust-thickness": (
        "km",
        ((35, "#f5e6c4"), (40, "#e2c27f"), (50, "#bf8f55"), (70, "#5a2a1a")),
    ),
}
GRIDS = {
    "temperature_mean_c.asc": "temperature",
    "temperature_warmest_c.asc": "warmest-month",
    "temperature_coldest_c.asc": "coldest-month",
    "precipitation_mm.asc": "precipitation",
    "sea_ice_months.asc": "sea-ice",
    "runoff_mm.asc": "runoff",
    "ocean_age_myr.asc": "seafloor-age",
    "thickness_km.asc": "crust-thickness",
}
LAND = (214, 209, 199, 255)
ABSENT = {"sea-ice": LAND, "seafloor-age": LAND}
CHANGE_IMAGE = "change_map.png"


def draw(folder: Path) -> list:
    written = []
    for grid, layer in GRIDS.items():
        source = folder / grid
        target = source.with_suffix(".png")
        if not outdated(source, target):
            continue
        values, _ = orogen.grid.read_asc(source)
        if numpy.isnan(values).all():
            target.unlink(missing_ok=True)
            continue
        orogen.grid.write_rgba(target, coloured(values, layer))
        written.append(target)
    source, target = folder / "change.png", folder / CHANGE_IMAGE
    if outdated(source, target):
        record = json.loads((folder / "erosion.json").read_text(encoding="utf-8"))
        change = orogen.grid.read_png16(source, *record["change_range"])
        orogen.grid.write_rgba(target, coloured(change, "erosion-change"))
        written.append(target)
    return written


def draw_built(directory: Path, body_id: str) -> list:
    snapshots = sh.services.snapshots
    folders = [
        directory / body_id / step / snapshot
        for step in ("climate", "hydrology", "erosion")
        for snapshot in snapshots.ids(directory, body_id, step)
    ]
    crusts = [mark / "crust" for mark in snapshots.marks(directory, body_id)]
    return [
        image
        for folder in [*folders, *crusts]
        for image in sh.services.climate.write_maps(folder)
    ]


def outdated(source: Path, target: Path) -> bool:
    return source.is_file() and not (
        target.is_file() and target.stat().st_mtime >= source.stat().st_mtime
    )


def coloured(values: numpy.ndarray, layer: str) -> numpy.ndarray:
    stops = RAMPS[layer][1]
    at = [value for value, _ in stops]
    colours = numpy.array(
        [[int(hex_[i : i + 2], 16) for i in (1, 3, 5)] for _, hex_ in stops]
    )
    known = ~numpy.isnan(values)
    rgba = numpy.full(values.shape + (4,), ABSENT.get(layer, (0, 0, 0, 0)), numpy.uint8)
    for channel in range(3):
        rgba[..., channel][known] = numpy.interp(values[known], at, colours[:, channel])
    rgba[..., 3][known] = 255
    return rgba
