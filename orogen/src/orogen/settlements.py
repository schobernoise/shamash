import json
import math
import time
import zlib
from pathlib import Path

import numpy
import shapely

from orogen import suitability
from orogen.grid import (
    Grid,
    area_shape,
    great_circle,
    on_one_side,
    previous_features,
    write_png,
)

NETWORK_RESOLUTION = 0.25
CITY_RECIPE = {"fertile": 3.0, "coast": 0.5, "river": 0.5, "flat": 0.5, "lake": 0.25}
MARKET_EXPONENT = 0.5
CONCENTRATION = 4.0
PORT_PROXIMITY = 0.5


# Zipf's rank-size rule, P(r) = P1 / r^a; why it holds: Gabaix 1999,
# https://doi.org/10.1162/003355399556133
def zipf(count: int, largest: float, exponent: float) -> numpy.ndarray:
    return largest / numpy.arange(1, count + 1) ** exponent


def ranked(sizes, fixed: list) -> tuple:
    remaining = list(sizes)
    pinned = []
    for city in [c for c in fixed if c.get("population")]:
        remaining.remove(min(remaining, key=lambda s: abs(s - city["population"])))
        pinned.append((city, float(city["population"])))
    pinned += [(city, remaining.pop(0)) for city in fixed if not city.get("population")]
    return pinned, remaining


def market_radius(population: float, largest: float, spacing: float) -> float:
    return spacing * (population / largest) ** MARKET_EXPONENT


def exclude(available, grid: Grid, lon, lat, radius_km: float, km: float) -> None:
    c_lon, c_lat = grid.centres()
    rows = numpy.flatnonzero(abs(c_lat[:, 0] - lat) <= math.degrees(km / radius_km))
    c_lon, c_lat = c_lon[rows], c_lat[rows]
    inside = great_circle(c_lon, c_lat, lon, lat, radius_km) < km
    band = available[rows]
    band[inside] = 0.0
    available[rows] = band


def drawn(available, lon, lat, rng) -> tuple | None:
    weight = available.ravel() ** CONCENTRATION
    if weight.sum() <= 0:
        return None
    best = int(rng.choice(weight.size, p=weight / weight.sum()))
    return float(lon.flat[best]), float(lat.flat[best])


def place(
    score, grid: Grid, radius: float, settings: dict, fixed: list, around=()
) -> tuple:
    radius_km = radius / 1000
    rng = numpy.random.default_rng(int(settings["seed"]))
    lon, lat = grid.centres()
    sizes = zipf(int(settings["cities"]), settings["largest"], settings["zipf"])
    if len(fixed) > len(sizes):
        raise ValueError(
            "{} fixed cities, but networks.cities is {}".format(len(fixed), len(sizes))
        )
    available = score.reshape(grid.height, grid.width).copy()
    for city in around:
        km = market_radius(city["population"], sizes[0], settings["spacing"])
        exclude(available, grid, city["lon"], city["lat"], radius_km, km)
    pinned, remaining = ranked(sizes, fixed)
    cities = []
    for city, population in pinned + [(None, p) for p in remaining]:
        is_fixed = city is not None
        if not is_fixed:
            point = drawn(available, lon, lat, rng)
            if point is None:
                break
            city = {"lon": point[0], "lat": point[1], "name": None}
        cities.append({**city, "population": float(population), "fixed": is_fixed})
        km = market_radius(population, sizes[0], settings["spacing"])
        exclude(available, grid, city["lon"], city["lat"], radius_km, km)
    cities.sort(key=lambda city: -city["population"])
    return cities, len(sizes) - len(cities)


def place_objects(
    found: dict,
    grid: Grid,
    radius: float,
    recipes: dict,
    seed: int,
    cities: list,
    inside=None,
    around=(),
) -> list:
    near = suitability.proximity(
        numpy.array([city["lon"] for city in cities]),
        numpy.array([city["lat"] for city in cities]),
        grid,
        radius,
        suitability.CITY_REACH,
    )
    lon, lat = grid.centres()
    placed = []
    for kind, recipe in sorted(recipes.items()):
        rng = numpy.random.default_rng([seed, zlib.crc32(kind.encode())])
        available = suitability.score({**found, "city": near}, recipe["weights"])
        if inside is not None:
            available = numpy.where(inside, available, 0.0)
        available = available.reshape(grid.height, grid.width)
        for item in around:
            if item["kind"] == kind:
                exclude(
                    available,
                    grid,
                    item["lon"],
                    item["lat"],
                    radius / 1000,
                    recipe["spacing"],
                )
        for _ in range(int(recipe["count"])):
            point = drawn(available, lon, lat, rng)
            if point is None:
                break
            placed.append({"kind": kind, "lon": point[0], "lat": point[1]})
            exclude(available, grid, *point, radius / 1000, recipe["spacing"])
    return placed


def outside(out: Path, area, fixed: list) -> dict:
    if area is None:
        return {"inside": None, "fixed": fixed, "cities": [], "objects": []}
    shape = area_shape(area)
    if not (out / "cities.geojson").is_file():
        print("no earlier cities in", out, "so nothing outside the area")
    cities = [
        {
            "lon": feature["geometry"]["coordinates"][0],
            "lat": feature["geometry"]["coordinates"][1],
            "name": feature["properties"]["name"],
            "population": float(feature["properties"]["population"]),
            "fixed": feature["properties"]["fixed"],
        }
        for feature, _ in on_one_side(
            previous_features(out / "cities.geojson"), shape, False
        )
    ]
    shapely.prepare(shape)
    there = {(c["lon"], c["lat"]) for c in cities if c["fixed"]}
    placed = [
        c
        for c in fixed
        if shape.covers(shapely.Point(c["lon"], c["lat"]))
        or (c["lon"], c["lat"]) not in there
    ]
    objects = [
        {
            "kind": feature["properties"]["kind"],
            "lon": feature["geometry"]["coordinates"][0],
            "lat": feature["geometry"]["coordinates"][1],
        }
        for feature, _ in on_one_side(
            previous_features(out / "objects.geojson"), shape, False
        )
    ]
    inside = Grid(NETWORK_RESOLUTION).rasterise(shape).ravel()
    return {"inside": inside, "fixed": placed, "cities": cities, "objects": objects}


def objects_geojson(placed: list) -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"kind": item["kind"]},
                "geometry": {
                    "type": "Point",
                    "coordinates": [item["lon"], item["lat"]],
                },
            }
            for item in placed
        ],
    }


def geojson(cities: list, found: dict, grid: Grid) -> dict:
    features = []
    water = numpy.maximum(found["coast"], found["lake"]).reshape(
        grid.height, grid.width
    )
    for rank, city in enumerate(cities, 1):
        port = grid.at(water, city["lon"], city["lat"]) >= PORT_PROXIMITY
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "name": city["name"],
                    "population": round(city["population"]),
                    "rank": rank,
                    "port": bool(port),
                    "fixed": city["fixed"],
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [city["lon"], city["lat"]],
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def build(
    heights,
    climate_dir: Path,
    planet: dict,
    out: Path,
    settings: dict,
    fixed=(),
    rivers: Path | None = None,
    lakes: Path | None = None,
    objects: dict | None = None,
    area=None,
    progress=None,
) -> dict:
    started = time.perf_counter()
    report = progress or (lambda done, total, label: None)
    grid = Grid(NETWORK_RESOLUTION)
    found = suitability.factors(
        suitability.coarsened(heights, grid), climate_dir, planet, grid, rivers, lakes
    )
    score = suitability.score(found, CITY_RECIPE)
    report(1, 2, "suitability scored")
    kept = outside(out, area, list(fixed))
    cities, unplaced = place(
        score if area is None else numpy.where(kept["inside"], score, 0.0),
        grid,
        planet["radius"],
        settings,
        kept["fixed"],
        kept["cities"],
    )
    cities = sorted(kept["cities"] + cities, key=lambda city: -city["population"])
    report(2, 2, "cities placed")
    collection = geojson(cities, found, grid)
    out.mkdir(parents=True, exist_ok=True)
    (out / "cities.geojson").write_text(json.dumps(collection), encoding="utf-8")
    placed = kept["objects"] + place_objects(
        found,
        grid,
        planet["radius"],
        objects or {},
        int(settings["seed"]),
        cities,
        kept["inside"],
        kept["objects"],
    )
    (out / "objects.geojson").write_text(
        json.dumps(objects_geojson(placed)), encoding="utf-8"
    )
    top = max(float(score.max()), 1e-12)
    write_png(
        out / "suitability.png",
        numpy.round(255 * score / top)
        .astype(numpy.uint8)
        .reshape(grid.height, grid.width),
        grid.width,
        8,
        0,
    )
    properties = [feature["properties"] for feature in collection["features"]]
    summary = {
        "cities": len(cities),
        "unplaced": unplaced,
        "fixed": sum(p["fixed"] for p in properties),
        "ports": sum(p["port"] for p in properties),
        "largest": properties[0]["population"] if properties else 0,
        "population": sum(p["population"] for p in properties),
        "objects": {
            kind: sum(item["kind"] == kind for item in placed) for kind in objects or {}
        },
        "resolution": NETWORK_RESOLUTION,
        "settings": settings,
        "seconds": round(time.perf_counter() - started, 1),
    }
    (out / "settlements.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", out / "settlements.json")
    return summary
