import json
import time
from pathlib import Path

import numpy
import shapely

from orogen import depressions, drainage, lakes, rivers, runoff
from orogen.grid import (
    Grid,
    area_shape,
    equal_area_km2,
    on_one_side,
    previous_features,
    read_asc,
    read_rgba,
    write_rgba,
)

WATER_RGB = (46, 92, 160)
RIVER_RADIUS = 1.0
WIDEST_RIVER = 4.0
REFERENCE_WIDTH = 10000


def water_balance(heights, climate_dir, planet: dict, grid: Grid) -> dict:
    on_land = (heights > 0).ravel()
    found = runoff.downscaled(climate_dir, heights, grid, planet)
    potential = numpy.zeros(on_land.size)
    potential[on_land] = runoff.potential_evaporation(
        *(
            found[name][on_land]
            for name in (
                "temperature_mean_c",
                "temperature_warmest_c",
                "temperature_coldest_c",
            )
        )
    )
    precipitation = found["precipitation_mm"]
    area = numpy.broadcast_to(grid.cell_areas(planet["radius"]), heights.shape).ravel()
    runoff_mm = numpy.where(
        on_land, precipitation - runoff.evaporation(precipitation, potential), 0
    )
    return {
        "runoff_mm": runoff_mm,
        "land_runoff": runoff_mm / 1000 * area,
        "open_water": numpy.where(
            on_land, (precipitation - potential) / 1000 * area, 0
        ),
        "evaporating": numpy.maximum(potential - precipitation, 0) / 1000 * area,
    }


STAGES = {
    "flood": "depressions filled",
    "drainage": "drainage found",
    "runoff": "runoff balanced",
    "lakes": "lakes filled",
    "rivers": "rivers traced",
    "write": "files written",
}


def build(
    heights,
    climate_dir: Path,
    planet: dict,
    grid: Grid,
    out: Path,
    map_width: int,
    river_discharge: float,
    crs=None,
    area=None,
    progress=None,
) -> dict:
    timings, started = {}, time.perf_counter()

    def lap(name):
        nonlocal started
        timings[name] = round(time.perf_counter() - started, 1)
        started = time.perf_counter()
        if progress and name in STAGES:
            progress(list(STAGES).index(name) + 1, len(STAGES), STAGES[name])

    land = heights > 0
    filled, label, spill = depressions.flood(heights, land, grid)
    lap("flood")
    receiver = drainage.receivers(filled, land, grid)
    found = drainage.levels(receiver)
    lap("drainage")
    water = water_balance(heights, climate_dir, planet, grid)
    lap("runoff")
    balanced = lakes.balance(
        heights.ravel(),
        filled.ravel(),
        label.ravel(),
        spill,
        receiver,
        found,
        water["land_runoff"],
        water["open_water"],
        water["evaporating"],
    )
    closed_share = endorheic_share(
        label.ravel(),
        balanced["terminal"],
        receiver,
        found,
        land,
        grid,
        planet["radius"],
    )
    lap("lakes")
    kind = balanced["kind"]
    threshold = river_discharge * rivers.SECONDS_PER_YEAR
    channel = land.ravel() & (balanced["flow"] >= threshold) & (kind == lakes.NONE)
    order = rivers.strahler(channel, receiver, found)
    lines = rivers.segments(channel, receiver, order, balanced["flow"], grid)
    lap("rivers")
    found = {
        "rivers": rivers.geojson(lines),
        "lakes": lake_features(
            kind, label.ravel(), balanced["level"], grid, planet["radius"]
        ),
        "image": water_image(kind, lines, grid, map_width, threshold),
        "runoff": coarse_runoff(water["runoff_mm"], land, climate_dir, grid),
    }
    if area is not None:
        found = kept_outside(out, area, planet["radius"], found)
        lap("area")
    out.mkdir(parents=True, exist_ok=True)
    (out / "rivers.geojson").write_text(
        json.dumps(found["rivers"]) + "\n", encoding="utf-8"
    )
    print("wrote", out / "rivers.geojson")
    lake_shapes = found["lakes"]
    (out / "lakes.geojson").write_text(json.dumps(lake_shapes) + "\n", encoding="utf-8")
    print("wrote", out / "lakes.geojson")
    coarse, mean = found["runoff"]
    coarse.write(out / "runoff_mm.asc", mean, crs)
    write_rgba(out / "water.png", found["image"])
    lap("write")
    orders = [f["properties"]["order"] for f in found["rivers"]["features"]]
    summary = {
        "rivers": len(lines) if area is None else len(orders),
        "highest_order": int(order.max()) if area is None else max(orders, default=0),
        "largest_discharge": round(
            float(balanced["flow"][~land.ravel()].max()) / rivers.SECONDS_PER_YEAR, 1
        ),
        "lakes": sum(
            1 for f in lake_shapes["features"] if f["properties"]["kind"] == "lake"
        ),
        "terminal_lakes": sum(
            1
            for f in lake_shapes["features"]
            if f["properties"]["kind"] == "terminal lake"
        ),
        "salt_flats": sum(
            1 for f in lake_shapes["features"] if f["properties"]["kind"] == "salt flat"
        ),
        "endorheic_share": closed_share,
        "seconds": timings,
    }
    (out / "hydrology.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", out / "hydrology.json")
    return summary


def endorheic_share(
    label, terminal, receiver, found, land, grid: Grid, radius: float
) -> float:
    closed = (label >= 0) & terminal[label.clip(min=0)]
    for cells in found[1:]:
        closed[cells] |= closed[receiver[cells]]
    area = numpy.broadcast_to(grid.cell_areas(radius), land.shape).ravel()[land.ravel()]
    return round(float(area[closed[land.ravel()]].sum() / area.sum()), 3)


def lake_features(kind, label, level, grid: Grid, radius: float) -> dict:
    area = numpy.broadcast_to(
        grid.cell_areas(radius), (grid.height, grid.width)
    ).ravel()
    wet = numpy.flatnonzero(kind != lakes.NONE)
    keys = label[wet] * 4 + kind[wet]
    order = numpy.argsort(keys, kind="stable")
    wet, keys = wet[order], keys[order]
    bounds = numpy.flatnonzero(numpy.diff(keys)) + 1
    features = []
    for cells in numpy.split(wet, bounds) if wet.size else []:
        shape = shapely.coverage_union_all(grid.cell_boxes(cells))
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "kind": lakes.KINDS[int(kind[cells[0]])],
                    "level": round(float(level[label[cells[0]]]), 1),
                    "area_km2": round(float(area[cells].sum()) / 1e6),
                },
                "geometry": shapely.geometry.mapping(shape),
            }
        )
    return {"type": "FeatureCollection", "features": features}


def coarse_runoff(runoff_mm, land, climate_dir, grid: Grid) -> tuple:
    coarse = Grid(read_asc(climate_dir / "precipitation_mm.asc")[1])
    index = runoff.coarse_index(grid, coarse)
    weight = numpy.broadcast_to(grid.cell_areas(1.0), land.shape).ravel() * land.ravel()
    total = numpy.bincount(index, weight * runoff_mm, coarse.width * coarse.height)
    covered = numpy.bincount(index, weight, coarse.width * coarse.height)
    with numpy.errstate(invalid="ignore", divide="ignore"):
        mean = numpy.where(covered > 0, total / covered, numpy.nan)
    return coarse, mean.reshape(coarse.height, coarse.width)


def kept_outside(out: Path, area: list, radius: float, found: dict) -> dict:
    shape = area_shape(area)
    if not (out / "rivers.geojson").is_file():
        print("no earlier hydrology in", out, "so nothing outside the area")
    merged = {}
    for name in ("rivers", "lakes"):
        features = []
        for feature, clipped in on_one_side(
            previous_features(out / "{}.geojson".format(name)), shape, False
        ) + on_one_side(found[name]["features"], shape, True):
            if clipped and "area_km2" in feature["properties"]:
                km2 = equal_area_km2(
                    shapely.geometry.shape(feature["geometry"]), radius
                )
                feature["properties"] = {
                    **feature["properties"],
                    "area_km2": round(km2),
                }
            features.append(feature)
        merged[name] = {"type": "FeatureCollection", "features": features}
    image = found["image"]
    pixels = Grid(360 / image.shape[1]).rasterise(shape)
    before = (
        read_rgba(out / "water.png")
        if (out / "water.png").is_file()
        else numpy.zeros_like(image)
    )
    merged["image"] = numpy.where(pixels[..., None], image, before)
    coarse, mean = found["runoff"]
    earlier = (
        read_asc(out / "runoff_mm.asc")[0]
        if (out / "runoff_mm.asc").is_file()
        else numpy.full_like(mean, numpy.nan)
    )
    merged["runoff"] = (coarse, numpy.where(coarse.rasterise(shape), mean, earlier))
    return merged


def water_image(kind, lines, grid: Grid, width: int, threshold: float) -> numpy.ndarray:
    height = width // 2
    rows = numpy.arange(height) * grid.height // height
    cols = numpy.arange(width) * grid.width // width
    lake = numpy.isin(
        kind.reshape(grid.height, grid.width), (lakes.LAKE, lakes.TERMINAL)
    )
    wet = lake[rows][:, cols]
    scale = width / REFERENCE_WIDTH
    for lon, lat, _, discharge in lines:
        radius = scale * min(
            WIDEST_RIVER, RIVER_RADIUS * (discharge / threshold) ** 0.25
        )
        for piece in rivers.parts(lon, lat):
            x, y = (numpy.array(axis) for axis in zip(*piece))
            stamp(
                wet, (x + 180) / 360 * width, (90 - y) / 180 * height, max(radius, 0.5)
            )
    rgba = numpy.zeros((height, width, 4), numpy.uint8)
    rgba[wet] = (*WATER_RGB, 255)
    return rgba


def stamp(
    wet: numpy.ndarray, x: numpy.ndarray, y: numpy.ndarray, radius: float
) -> None:
    length = numpy.concatenate(
        [[0], numpy.cumsum(numpy.hypot(numpy.diff(x), numpy.diff(y)))]
    )
    steps = numpy.linspace(0, length[-1], max(2, int(length[-1] / 0.5) + 1))
    px, py = numpy.interp(steps, length, x), numpy.interp(steps, length, y)
    reach = int(numpy.ceil(radius))
    dx, dy = numpy.meshgrid(
        numpy.arange(-reach, reach + 1), numpy.arange(-reach, reach + 1)
    )
    inside = dx**2 + dy**2 <= radius**2
    columns = (numpy.round(px)[:, None] + dx[inside][None, :]).astype(int) % wet.shape[
        1
    ]
    rows_ = numpy.clip(
        (numpy.round(py)[:, None] + dy[inside][None, :]).astype(int),
        0,
        wet.shape[0] - 1,
    )
    wet[rows_, columns] = True
