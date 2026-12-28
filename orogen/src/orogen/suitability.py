import json
import math
from pathlib import Path

import numpy
import shapely

from orogen import climate, depressions, plates, runoff
from orogen.grid import Grid, box_mean, read_asc

FACTORS = (
    "fertile",
    "flat",
    "steep",
    "high",
    "low",
    "river",
    "coast",
    "lake",
    "arid",
    "city",
)
FLOOR = 0.3
GROWING_BASE = 5.0
GROWING_DAYS = (500.0, 2000.0)
MOISTURE = (0.1, 0.6)
DAYS_PER_MONTH = 365.25 / 12
STEEP_SLOPE = 20.0
SLOPE_REACH = 30.0
WATER_REACH = 40.0
CITY_REACH = 100.0
GREAT_RIVER = 10000.0
SMALL_RIVER = 50.0
LAKE_KINDS = ("lake", "terminal lake")


def coarsened(heights, grid: Grid) -> numpy.ndarray:
    land_share, land_height = climate.regrid(heights, grid)
    return numpy.where(land_share >= 0.5, numpy.maximum(land_height, 1.0), -1.0)


# Cultivable climate after the form of Ramankutty, Foley, Norman & McSweeney
# 2002, https://doi.org/10.1046/j.1466-822x.2002.00294.x: growing degree days
# over GROWING_BASE and the moisture index AET/PET, each limiting. Their fitted
# constants were not read (paywalled); GROWING_DAYS and MOISTURE are ours.
def cultivable(found: dict) -> numpy.ndarray:
    months = runoff.monthly_temperatures(
        found["temperature_mean_c"],
        found["temperature_warmest_c"],
        found["temperature_coldest_c"],
    )
    degree_days = (numpy.maximum(months - GROWING_BASE, 0) * DAYS_PER_MONTH).sum(axis=0)
    potential = runoff.potential_evaporation(
        found["temperature_mean_c"],
        found["temperature_warmest_c"],
        found["temperature_coldest_c"],
    )
    actual = runoff.evaporation(found["precipitation_mm"], potential)
    with numpy.errstate(divide="ignore", invalid="ignore"):
        moisture = numpy.where(potential > 0, actual / potential, 1.0)
    return ramp(degree_days, *GROWING_DAYS) * ramp(moisture, *MOISTURE)


def ramp(values, low: float, high: float) -> numpy.ndarray:
    return numpy.clip((values - low) / (high - low), 0, 1)


def proximity(lon, lat, grid: Grid, radius: float, reach_km: float, weight=None):
    near = numpy.zeros(grid.width * grid.height)
    if len(lon) == 0:
        return near
    cells, point, km = grid.nearest(lon, lat, radius / 1000, 3 * reach_km)
    strength = 1.0 if weight is None else numpy.asarray(weight)[point]
    near[cells] = strength * numpy.exp(-km / reach_km)
    return near


def river_points(path: Path | None, spacing: float) -> tuple:
    if path is None or not path.is_file():
        return numpy.empty(0), numpy.empty(0), numpy.empty(0)
    points, discharge = [], []
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        line = shapely.segmentize(shapely.geometry.shape(feature["geometry"]), spacing)
        found = shapely.get_coordinates(line)
        points.append(found)
        discharge.append(numpy.full(len(found), feature["properties"]["discharge"]))
    if not points:
        return numpy.empty(0), numpy.empty(0), numpy.empty(0)
    points = numpy.concatenate(points)
    return points[:, 0], points[:, 1], numpy.concatenate(discharge)


def lake_shapes(path: Path | None) -> list:
    if path is None or not path.is_file():
        return []
    return [
        shapely.geometry.shape(feature["geometry"])
        for feature in json.loads(path.read_text(encoding="utf-8"))["features"]
        if feature["properties"]["kind"] in LAKE_KINDS
    ]


def lake_mask(shapes: list, grid: Grid) -> numpy.ndarray:
    water = numpy.zeros(grid.width * grid.height, bool)
    if shapes:
        lon, lat = (axis.ravel() for axis in grid.centres())
        inside, _ = shapely.STRtree(shapes).query(
            shapely.points(lon, lat), predicate="intersects"
        )
        water[inside] = True
    return water


def river_discharge(path: Path | None, grid: Grid) -> numpy.ndarray:
    lon, lat, discharge = river_points(path, grid.resolution)
    found = numpy.zeros(grid.width * grid.height)
    rows = numpy.minimum(((90 - lat) / grid.resolution).astype(int), grid.height - 1)
    cols = numpy.minimum(((lon + 180) / grid.resolution).astype(int), grid.width - 1)
    numpy.maximum.at(found, rows * grid.width + cols, discharge)
    return found


def river_size(discharge) -> numpy.ndarray:
    span = math.log(GREAT_RIVER / SMALL_RIVER)
    return numpy.clip(numpy.log(discharge / SMALL_RIVER) / span, 0.25, 1.0)


def factors(heights, climate_dir, planet, grid: Grid, rivers=None, lakes=None):
    radius = planet["radius"]
    found = runoff.downscaled(climate_dir, heights, grid, planet)
    lon, lat = (axis.ravel() for axis in grid.centres())
    land = heights.ravel() > 0
    shapes = lake_shapes(lakes)
    lake_water = lake_mask(shapes, grid)
    shores = shapely.get_coordinates(shapely.boundary(shapes)).reshape(-1, 2)
    coast = depressions.coast(land, grid)
    cell_km = radius / 1000 * math.radians(grid.resolution)
    east, north = plates.gradient(numpy.maximum(heights, 0), grid)
    slope = box_mean(
        1000 * numpy.hypot(east, north) / radius,
        max(1, round(SLOPE_REACH / cell_km)),
    ).ravel()
    top = max(float(heights.max()), 1.0)
    river_lon, river_lat, discharge = river_points(rivers, grid.resolution)
    legend = json.loads((climate_dir / "koppen.json").read_text(encoding="utf-8"))
    classes, resolution = read_asc(climate_dir / "koppen.asc")
    dry = [entry["code"] for entry in legend if entry["name"].startswith("B")]
    koppen = classes.ravel()[runoff.coarse_index(grid, Grid(resolution))]
    steep = numpy.clip(slope / STEEP_SLOPE, 0, 1)
    high = numpy.clip(heights.ravel() / top, 0, 1)
    return {
        "fertile": cultivable(found),
        "flat": 1 - steep,
        "steep": steep,
        "high": high,
        "low": 1 - high,
        "river": proximity(
            river_lon,
            river_lat,
            grid,
            radius,
            WATER_REACH,
            river_size(discharge),
        ),
        "coast": proximity(lon[coast], lat[coast], grid, radius, WATER_REACH),
        "lake": proximity(shores[:, 0], shores[:, 1], grid, radius, WATER_REACH),
        "arid": numpy.isin(koppen, dry).astype(float),
        "city": numpy.zeros(land.size),
        "habitable": land & ~lake_water & (found["temperature_warmest_c"] > 0),
        "lake_water": lake_water,
    }


def score(found: dict, weights: dict) -> numpy.ndarray:
    unknown = set(weights) - set(FACTORS)
    if unknown:
        raise ValueError(
            "unknown suitability factors {}; known: {}".format(
                ", ".join(sorted(unknown)), ", ".join(FACTORS)
            )
        )
    total = numpy.ones(found["habitable"].size)
    for name, weight in weights.items():
        total *= (FLOOR + found[name]) ** weight
    return numpy.where(found["habitable"], total, 0.0)
