from __future__ import annotations

import json
from pathlib import Path

import numpy
import orogen.climate
import orogen.grid
import shapely
import shapely.geometry

import shamash as sh

NEAR_KM = 500


def values_at(
    directory: Path, body_id: str, entry: dict, lon: float, lat: float
) -> dict:
    paths = {
        layer.name: layer.path
        for layer in sh.services.cartography.map_layers(directory, body_id, entry)
    }
    crust, _ = sh.services.tectonics.crust_folder(directory, body_id)
    radius_km = sh.god.summons(body_id).radius / 1000
    height = _height_at(paths.get("dem"), lon, lat)
    ocean = sh.services.cartography.has_ocean(body_id, entry)
    return {
        "lon": lon,
        "lat": lat,
        "height_m": height,
        "climate": _climate_at(paths.get("koppen"), lon, lat, height, ocean),
        "plate": _plate_at(crust.parent / "next" / "plates.geojson", lon, lat),
        "crust": _crust_at(crust, lon, lat),
        "river": _nearest(paths.get("rivers"), lon, lat, radius_km),
        "city": _nearest(paths.get("cities"), lon, lat, radius_km),
    }


def _height_at(relief: Path | None, lon: float, lat: float) -> float | None:
    if relief is None:
        return None
    dem = relief.with_name("dem.png")
    return float(orogen.grid.read_png16_at(dem, *_elevation(dem), lon, lat))


def _elevation(dem: Path) -> list:
    return json.loads(dem.with_name("dem.json").read_text(encoding="utf-8"))[
        "elevation"
    ]


def _climate_at(
    koppen: Path | None, lon: float, lat: float, height: float | None, ocean: bool
) -> dict | None:
    if koppen is None or height is None:
        return None
    months = koppen.with_name("monthly.npz")
    if not months.is_file():
        return None
    land = height > 0 or not ocean
    found = orogen.climate.months_at(months, lon, lat, height if land else 0.0)
    return {**found, "koppen": found["koppen"] if land else None}


def _plate_at(path: Path, lon: float, lat: float) -> dict | None:
    if not path.is_file():
        return None
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        if shapely.geometry.shape(feature["geometry"]).covers(shapely.Point(lon, lat)):
            return {
                "id": feature["properties"]["PLATEID1"],
                "name": feature["properties"]["NAME"],
            }
    return None


def _crust_at(folder: Path, lon: float, lat: float) -> dict | None:
    if not (folder / "crust.asc").is_file():
        return None
    thickness, age = (
        _asc_at(folder / file, lon, lat)
        for file in ("thickness_km.asc", "ocean_age_myr.asc")
    )
    return {"thickness_km": thickness, "age_myr": age}


def _asc_at(path: Path, lon: float, lat: float) -> float | None:
    values, resolution = orogen.grid.read_asc(path)
    value = float(orogen.grid.Grid(resolution).at(values, lon, lat))
    return None if numpy.isnan(value) else value


def _nearest(
    path: Path | None, lon: float, lat: float, radius_km: float
) -> dict | None:
    if path is None:
        return None
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    if not features:
        return None
    shapes = [shapely.geometry.shape(feature["geometry"]) for feature in features]
    at, owner = shapely.get_coordinates(shapes, return_index=True)
    km = orogen.grid.great_circle(lon, lat, at[:, 0], at[:, 1], radius_km)
    nearest = int(km.argmin())
    if km[nearest] > NEAR_KM:
        return None
    return {**features[owner[nearest]]["properties"], "km": float(km[nearest])}
