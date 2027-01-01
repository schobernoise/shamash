from __future__ import annotations

import json
from pathlib import Path

import numpy
import orogen.grid
import orogen.koppen
from scipy.io import netcdf_file

import shamash as sh

MONTHS_BEFORE_EQUINOX = 3


def write_maps(folder: Path) -> list:
    written = sh.services.cartography.draw(folder)
    source, target = folder / "koppen.asc", folder / "koppen.png"
    if sh.services.cartography.outdated(source, target):
        values, _ = orogen.grid.read_asc(source)
        orogen.grid.write_rgba(target, _classes(values, folder))
        written.append(target)
    return written


def write_netcdf(folder: Path, body_id: str) -> Path:
    source, target = folder / "monthly.npz", folder / "monthly.nc"
    if not source.is_file():
        raise sh.core.exceptions.MapProjectError(
            str(source), "is missing; build Climate again with `shamash map climate`"
        )
    with numpy.load(source) as months:
        celsius, rain = (
            numpy.roll(months[name], MONTHS_BEFORE_EQUINOX, axis=0)[:, ::-1]
            for name in ("temperature_c", "precipitation_mm_day")
        )
        height, year = months["height_m"][::-1], float(months["year_s"])
    lon, lat = orogen.grid.Grid(180 / height.shape[0]).centres()
    variables = (
        (
            "time",
            ("time",),
            30.0 * numpy.arange(12) + 15,
            "time",
            "days since 0001-01-01",
        ),
        ("lat", ("lat",), lat[::-1, 0], "latitude", "degrees_north"),
        ("lon", ("lon",), lon[0], "longitude", "degrees_east"),
        ("tas", ("time", "lat", "lon"), celsius + 273.15, "air_temperature", "K"),
        (
            "pr",
            ("time", "lat", "lon"),
            rain / 86400,
            "precipitation_flux",
            "kg m-2 s-1",
        ),
        ("orog", ("lat", "lon"), height, "surface_altitude", "m"),
    )
    with netcdf_file(target, "w") as out:
        out.Conventions, out.title = "CF-1.8", body_id.encode("utf-8")
        out.year_days = year / 86400
        for name, length in (("time", 12), ("lat", len(lat)), ("lon", len(lon[0]))):
            out.createDimension(name, length)
        for name, dimensions, values, standard_name, units in variables:
            variable = out.createVariable(
                name, "f8" if values.ndim == 1 else "f4", dimensions
            )
            variable[:] = values
            variable.standard_name, variable.units = standard_name, units
        out.variables["time"].calendar = "360_day"
    return target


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
