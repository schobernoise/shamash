from __future__ import annotations

import json
from pathlib import Path

import numpy
import orogen.grid
import orogen.koppen

import shamash as sh


def write_maps(folder: Path) -> list:
    written = sh.services.cartography.draw(folder)
    source, target = folder / "koppen.asc", folder / "koppen.png"
    if sh.services.cartography.outdated(source, target):
        values, _ = orogen.grid.read_asc(source)
        orogen.grid.write_rgba(target, _classes(values, folder))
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
