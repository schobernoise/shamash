from __future__ import annotations

import json
from pathlib import Path

import numpy
import orogen.grid
import orogen.koppen

TEMPERATURE_STOPS = (
    (-40, "#2c1a6b"),
    (-10, "#4f8fd0"),
    (0, "#e8f4ff"),
    (15, "#f7d26a"),
    (30, "#c0272d"),
)
PRECIPITATION_STOPS = (
    (0, "#f5e6c4"),
    (250, "#d9b26f"),
    (750, "#8cc56a"),
    (1500, "#2f9b5a"),
    (3000, "#1d4f91"),
)


def write_maps(folder: Path) -> list:
    written = []
    for grid, image, paint in (
        ("koppen.asc", "koppen.png", lambda values: _classes(values, folder)),
        (
            "temperature_mean_c.asc",
            "temperature_mean_c.png",
            lambda values: _ramp(values, TEMPERATURE_STOPS),
        ),
        (
            "precipitation_mm.asc",
            "precipitation_mm.png",
            lambda values: _ramp(values, PRECIPITATION_STOPS),
        ),
    ):
        source, target = folder / grid, folder / image
        if not source.is_file() or (
            target.is_file() and target.stat().st_mtime >= source.stat().st_mtime
        ):
            continue
        values, _ = orogen.grid.read_asc(source)
        orogen.grid.write_rgba(target, paint(values))
        written.append(target)
    return written


def koppen_legend(folder: Path) -> list:
    values, _ = orogen.grid.read_asc(folder / "koppen.asc")
    present = set(numpy.unique(values[~numpy.isnan(values)]).astype(int).tolist())
    classes = json.loads((folder / "koppen.json").read_text(encoding="utf-8"))
    return [
        {
            "description": orogen.koppen.DESCRIPTIONS[kind["name"]],
            **kind,
            "present": kind["code"] in present,
        }
        for kind in classes
    ]


def _classes(values: numpy.ndarray, folder: Path) -> numpy.ndarray:
    rgba = numpy.zeros(values.shape + (4,), numpy.uint8)
    for kind in json.loads((folder / "koppen.json").read_text(encoding="utf-8")):
        rgba[values == kind["code"]] = (*kind["rgb"], 255)
    return rgba


def _ramp(values: numpy.ndarray, stops: tuple) -> numpy.ndarray:
    at = [value for value, _ in stops]
    colours = numpy.array(
        [[int(hex_[i : i + 2], 16) for i in (1, 3, 5)] for _, hex_ in stops]
    )
    known = ~numpy.isnan(values)
    rgba = numpy.zeros(values.shape + (4,), numpy.uint8)
    for channel in range(3):
        rgba[..., channel][known] = numpy.interp(values[known], at, colours[:, channel])
    rgba[..., 3][known] = 255
    return rgba
