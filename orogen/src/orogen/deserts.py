import json
import math
import time
from pathlib import Path

import numpy
import shapely

from orogen import plates, runoff, tiling
from orogen.grid import (
    Grid,
    area_shape,
    box_mean,
    equal_area_km2,
    on_one_side,
    previous_features,
    read_asc,
)

ARID_CLASSES = ("BWh", "BWk")
ERG_SLOPE = 1.5
SLOPE_REACH = 55.0
BASIN_REACH = 220.0
MAJORITY_REACH = 30.0
MIN_ERG_KM2 = 10000.0
TRANSVERSE_SHARE = 0.8
LINEAR_SHARE = 0.3
SEASONS = ("northern_summer", "northern_winter")
CREST_SPACING = 0.5
STAR_SIZE = 0.15


def arid(heights, climate_dir: Path, grid: Grid) -> numpy.ndarray:
    classes, resolution = read_asc(climate_dir / "koppen.asc")
    legend = json.loads((climate_dir / "koppen.json").read_text(encoding="utf-8"))
    codes = [entry["code"] for entry in legend if entry["name"] in ARID_CLASSES]
    found = classes.ravel()[runoff.coarse_index(grid, Grid(resolution))]
    return numpy.isin(found, codes).reshape(heights.shape) & (heights > 0)


def cells(km: float, grid: Grid, radius: float) -> int:
    return max(1, round(km / (radius / 1000 * math.radians(grid.resolution))))


def sandy(heights, desert, grid: Grid, radius: float) -> numpy.ndarray:
    half = {
        km: cells(km, grid, radius) for km in (SLOPE_REACH, BASIN_REACH, MAJORITY_REACH)
    }
    east, north = plates.gradient(heights, grid)
    slope = box_mean(1000 * numpy.hypot(east, north) / radius, half[SLOPE_REACH])
    ground = numpy.maximum(heights, 0)
    basin = box_mean(ground, half[SLOPE_REACH]) < box_mean(ground, half[BASIN_REACH])
    sand = desert & (slope < ERG_SLOPE) & basin
    return desert & (box_mean(sand.astype(float), half[MAJORITY_REACH]) > 0.5)


def outlines(mask, grid: Grid, radius: float) -> list:
    union = shapely.coverage_union_all(grid.cell_boxes(numpy.flatnonzero(mask)))
    sphere_km2 = 4 * math.pi * (radius / 1000) ** 2
    found = [
        (part, tiling.surface_fraction(part) * sphere_km2)
        for part in shapely.get_parts(union)
    ]
    return [(part, km2) for part, km2 in found if km2 >= MIN_ERG_KM2]


def drift(climate_dir: Path) -> tuple:
    starts, vectors = [], []
    for season in SEASONS:
        path = climate_dir / "winds_{}.geojson".format(season)
        for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
            (lon0, lat0), (lon1, lat1) = feature["geometry"]["coordinates"]
            azimuth = math.atan2(lon1 - lon0, lat1 - lat0)
            potential = feature["properties"]["speed"] ** 3
            starts.append((lon0, lat0))
            vectors.append(
                (potential * math.sin(azimuth), potential * math.cos(azimuth))
            )
    return numpy.array(starts), numpy.array(vectors)


def winds_over(shape, starts, vectors) -> numpy.ndarray:
    inside = shapely.contains_xy(shape, starts[:, 0], starts[:, 1])
    if inside.any():
        return vectors[inside]
    point = shape.representative_point()
    east = ((starts[:, 0] - point.x + 180) % 360 - 180) * math.cos(
        math.radians(point.y)
    )
    distance = numpy.hypot(east, starts[:, 1] - point.y)
    return vectors[distance <= distance.min() + 1e-9]


# Drift potential and its resultant after Fryberger & Dean 1979, "Dune forms
# and wind regime", USGS Professional Paper 1052, 137-169,
# https://pubs.usgs.gov/pp/1052/report.pdf, with DP proportional to U^3 and no
# threshold velocity. The RDP/DP cut-offs 0.8 and 0.3 are the commonly quoted
# ones, not checked against the paper. The crest trend maximises the gross
# bedform-normal transport, Rubin & Hunter 1987,
# https://doi.org/10.1126/science.237.4812.276.
def regime(vectors) -> tuple:
    potential = numpy.hypot(vectors[:, 0], vectors[:, 1])
    if potential.sum() == 0:
        raise ValueError("no wind blows over this erg")
    ratio = float(numpy.hypot(*vectors.sum(axis=0)) / potential.sum())
    azimuth = numpy.arctan2(vectors[:, 0], vectors[:, 1])
    trends = numpy.radians(numpy.arange(180))
    normal = potential @ numpy.abs(numpy.sin(azimuth[:, None] - trends[None, :]))
    kind = (
        "transverse"
        if ratio > TRANSVERSE_SHARE
        else "linear" if ratio >= LINEAR_SHARE else "star"
    )
    return ratio, int(numpy.argmax(normal)), kind


def crests(shape, trend: int, kind: str):
    centre = shape.centroid
    stretch = 1 / max(math.cos(math.radians(centre.y)), 0.05)
    along = numpy.array(
        [math.sin(math.radians(trend)) * stretch, math.cos(math.radians(trend))]
    )
    along /= numpy.hypot(*along)
    across = numpy.array([-along[1], along[0]])
    low_lon, low_lat, high_lon, high_lat = shape.bounds
    reach = math.hypot(high_lon - low_lon, high_lat - low_lat) / 2
    offsets = numpy.arange(-reach, reach + CREST_SPACING, CREST_SPACING)
    origin = numpy.array([centre.x, centre.y])
    if kind == "star":
        middles = [origin + a * along + b * across for a in offsets for b in offsets]
        middles = [m for m in middles if shape.contains(shapely.Point(m))]
        segments = [
            (m - STAR_SIZE * arm, m + STAR_SIZE * arm)
            for m in middles
            for arm in (along, across)
        ]
    else:
        segments = [
            (origin + b * across - reach * along, origin + b * across + reach * along)
            for b in offsets
        ]
    clipped = shapely.intersection(shapely.MultiLineString(segments), shape)
    return shapely.MultiLineString(
        [part for part in shapely.get_parts(clipped) if part.geom_type == "LineString"]
    )


def features(ergs, starts, vectors) -> tuple:
    outlined, hatched = [], []
    for number, (shape, km2) in enumerate(ergs, 1):
        ratio, trend, kind = regime(winds_over(shape, starts, vectors))
        properties = {
            "erg": number,
            "dune_type": kind,
            "crest_azimuth": trend,
            "rdp_dp": round(ratio, 2),
            "area_km2": round(km2),
        }
        outlined.append(
            {
                "type": "Feature",
                "properties": properties,
                "geometry": shapely.geometry.mapping(shape),
            }
        )
        hatched.append(
            {
                "type": "Feature",
                "properties": {"erg": number, "dune_type": kind},
                "geometry": shapely.geometry.mapping(crests(shape, trend, kind)),
            }
        )
    return (
        {"type": "FeatureCollection", "features": outlined},
        {"type": "FeatureCollection", "features": hatched},
    )


def kept_outside(out: Path, area: list, radius: float, outlined, hatched) -> tuple:
    shape = area_shape(area)
    if not (out / "ergs.geojson").is_file():
        print("no earlier sand seas in", out, "so nothing outside the area")
    old_ergs = on_one_side(previous_features(out / "ergs.geojson"), shape, False)
    old_crests = on_one_side(previous_features(out / "crests.geojson"), shape, False)
    after = max((f["properties"]["erg"] for f, _ in old_ergs), default=0)
    new_ergs = on_one_side(outlined["features"], shape, True)
    new_crests = on_one_side(hatched["features"], shape, True)
    for feature, _ in new_ergs + new_crests:
        feature["properties"] = {
            **feature["properties"],
            "erg": feature["properties"]["erg"] + after,
        }
    for feature, clipped in old_ergs + new_ergs:
        if clipped:
            km2 = equal_area_km2(shapely.geometry.shape(feature["geometry"]), radius)
            feature["properties"] = {
                **feature["properties"],
                "area_km2": round(km2),
            }
    return (
        {"type": "FeatureCollection", "features": [f for f, _ in old_ergs + new_ergs]},
        {
            "type": "FeatureCollection",
            "features": [f for f, _ in old_crests + new_crests],
        },
    )


def build(
    heights,
    climate_dir: Path,
    planet: dict,
    grid: Grid,
    out: Path,
    area=None,
    progress=None,
) -> dict:
    started = time.perf_counter()
    radius = planet["radius"]
    report = progress or (lambda done, total, label: None)
    desert = arid(heights, climate_dir, grid)
    report(1, 4, "arid land found")
    ergs = outlines(sandy(heights, desert, grid, radius), grid, radius)
    report(2, 4, "sand seas outlined")
    starts, vectors = drift(climate_dir)
    report(3, 4, "sand drift read")
    outlined, hatched = features(ergs, starts, vectors)
    report(4, 4, "dune crests drawn")
    if area is not None:
        outlined, hatched = kept_outside(out, area, radius, outlined, hatched)
    out.mkdir(parents=True, exist_ok=True)
    (out / "ergs.geojson").write_text(json.dumps(outlined), encoding="utf-8")
    (out / "crests.geojson").write_text(json.dumps(hatched), encoding="utf-8")
    area_km2 = numpy.broadcast_to(grid.cell_areas(radius / 1000), heights.shape)
    arid_km2 = float(area_km2[desert].sum())
    erg_km2 = (
        sum(km2 for _, km2 in ergs)
        if area is None
        else sum(f["properties"]["area_km2"] for f in outlined["features"])
    )
    kinds = [feature["properties"]["dune_type"] for feature in outlined["features"]]
    summary = {
        "ergs": len(outlined["features"]),
        "arid_km2": round(arid_km2),
        "erg_km2": round(erg_km2),
        "erg_share_of_arid": round(erg_km2 / arid_km2, 3) if arid_km2 else 0.0,
        "dune_types": {
            kind: kinds.count(kind) for kind in ("transverse", "linear", "star")
        },
        "seconds": round(time.perf_counter() - started, 1),
    }
    (out / "deserts.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", out / "deserts.json")
    return summary
