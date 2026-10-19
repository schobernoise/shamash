import json
import math
from pathlib import Path

import numpy
import shapely

from orogen import hydrology, rivers
from orogen.grid import write_rgba

LIGHT_RGB = (255, 196, 110)
GLOW_KM = (20.0, 120.0)
DIMMEST = 0.5
HIGHWAY_ALPHA = 0.25
HIGHWAY_RADIUS = 0.6
REFERENCE_WIDTH = 10000


def glow(
    alpha, x: float, y: float, reach_x: float, reach_y: float, peak: float
) -> None:
    height, width = alpha.shape
    half_x, half_y = math.ceil(3 * reach_x), math.ceil(3 * reach_y)
    rows = numpy.arange(max(int(y) - half_y, 0), min(int(y) + half_y + 1, height))
    columns = numpy.arange(int(x) - half_x, int(x) + half_x + 1)
    falloff = peak * numpy.exp(
        -(((columns[None, :] - x) / reach_x) ** 2)
        - ((rows[:, None] - y) / reach_y) ** 2
    )
    wrapped = columns % width
    alpha[numpy.ix_(rows, wrapped)] = numpy.maximum(
        alpha[numpy.ix_(rows, wrapped)], falloff
    )


def image(cities: list, highways: list, width: int, radius: float) -> numpy.ndarray:
    height = width // 2
    alpha = numpy.zeros((height, width), numpy.float32)
    px_per_km = width / (2 * math.pi * radius / 1000)
    largest = max((c["properties"]["population"] for c in cities), default=1)
    for city in cities:
        lon, lat = city["geometry"]["coordinates"]
        share = math.sqrt(city["properties"]["population"] / largest)
        reach = max((GLOW_KM[0] + (GLOW_KM[1] - GLOW_KM[0]) * share) * px_per_km, 1.0)
        stretch = 1 / max(math.cos(math.radians(lat)), 0.05)
        glow(
            alpha,
            (lon + 180) / 360 * width,
            (90 - lat) / 180 * height,
            reach * stretch,
            reach,
            DIMMEST + (1 - DIMMEST) * share,
        )
    lit_roads = numpy.zeros((height, width), bool)
    for line in highways:
        coordinates = shapely.get_coordinates(line)
        for piece in rivers.parts(coordinates[:, 0], coordinates[:, 1]):
            x, y = (numpy.array(axis) for axis in zip(*piece))
            hydrology.stamp(
                lit_roads,
                (x + 180) / 360 * width,
                (90 - y) / 180 * height,
                max(HIGHWAY_RADIUS * width / REFERENCE_WIDTH, 0.5),
            )
    alpha = numpy.maximum(alpha, lit_roads * numpy.float32(HIGHWAY_ALPHA))
    rgba = numpy.zeros((height, width, 4), numpy.uint8)
    rgba[..., :3] = LIGHT_RGB
    rgba[..., 3] = numpy.round(255 * alpha).astype(numpy.uint8)
    return rgba


def build(out: Path, width: int, radius: float) -> dict:
    cities = json.loads((out / "cities.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    roads = out / "roads.geojson"
    highways = (
        [
            shapely.geometry.shape(feature["geometry"])
            for feature in json.loads(roads.read_text(encoding="utf-8"))["features"]
            if feature["properties"]["class"] == "highway"
        ]
        if roads.is_file()
        else []
    )
    rgba = image(cities, highways, width, radius)
    write_rgba(out / "night.png", rgba)
    return {
        "lit_share": round(float((rgba[..., 3] > 0).mean()), 4),
        "highways": len(highways),
    }
