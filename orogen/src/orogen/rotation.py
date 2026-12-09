import math

import numpy
import shapely
from shapely.affinity import translate
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from orogen import tiling

WORLD = box(-180, -90, 180, 90)

CELL = 30.0

DENSIFY_DEGREES = 1.0

WIDEST_STEP = 2.0

SPLITS = 40

CELLS = [
    box(lon, lat, lon + CELL, lat + CELL)
    for lon in numpy.arange(-180, 180, CELL)
    for lat in numpy.arange(-90, 90, CELL)
]


# Rodrigues' rotation formula; finite rotations after Cox & Hart, Plate
# Tectonics: How It Works, 1986, ch. 4
def matrix(pole_lat, pole_lon, angle) -> numpy.ndarray:
    x, y, z = unit(numpy.array([pole_lon]), numpy.array([pole_lat]))[0]
    cross = numpy.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    a = math.radians(angle)
    return numpy.eye(3) + math.sin(a) * cross + (1 - math.cos(a)) * cross @ cross


JOIN_GRID = 1e-9

NUDGE_POLE = (37.1, 23.9)
NUDGE_ANGLE = 1e-6


def unit(lon, lat) -> numpy.ndarray:
    lon, lat = numpy.radians(lon), numpy.radians(lat)
    return numpy.column_stack(
        [
            numpy.cos(lat) * numpy.cos(lon),
            numpy.cos(lat) * numpy.sin(lon),
            numpy.sin(lat),
        ]
    )


def lonlat(vectors) -> tuple:
    x, y, z = vectors.T
    return numpy.degrees(numpy.arctan2(y, x)), numpy.degrees(
        numpy.arctan2(z, numpy.hypot(x, y))
    )


def folded(geometry):
    return unary_union(
        [translate(geometry, 360 * k).intersection(WORLD) for k in (-1, 0, 1)]
    )


def pieces(geometry) -> list:
    cut = shapely.intersection(geometry, CELLS)
    return [
        shapely.segmentize(piece, DENSIFY_DEGREES)
        for part in cut
        for piece in tiling.parts(part)
    ]


def rotated(drawn_pieces, rotation, what="a plate") -> list:
    rotation = rotation @ matrix(*NUDGE_POLE, NUDGE_ANGLE)
    polygons = []
    for piece in drawn_pieces:
        outline = _ring(piece.exterior, rotation, what)
        holes = [_ring(ring, rotation, what) for ring in piece.interiors]
        polygons.append(outline.difference(unary_union(holes)) if holes else outline)
    return tiling.parts(folded(shapely.union_all(polygons, grid_size=JOIN_GRID)))


def _ring(ring, rotation, what):
    drawn = numpy.asarray(ring.coords)
    turned = _followed(unit(drawn[:, 0], drawn[:, 1]) @ rotation.T, what)
    run, lat = _unwrapped(turned)
    winding = run[-1] - run[0]
    outline = numpy.column_stack([run, lat])
    if abs(abs(winding) - 360) < 1:
        pole = 90.0 if winding * _signed_area(drawn) > 0 else -90.0
        nearest = int(numpy.argmax(lat[:-1] * pole))
        turned = numpy.roll(turned[:-1], -nearest, axis=0)
        run, lat = _unwrapped(numpy.vstack([turned, turned[:1]]))
        outline = numpy.column_stack([run, lat])
        outline = numpy.vstack([outline, [[run[-1], pole], [run[0], pole]]])
    elif abs(winding) > 1:
        raise ValueError(
            "{}: a piece winds {:.0f} deg around a pole".format(what, winding)
        )
    return Polygon(outline).buffer(0)


def _unwrapped(vectors) -> tuple:
    lon, lat = lonlat(vectors)
    steps = (numpy.diff(lon) + 180) % 360 - 180
    return lon[0] + numpy.concatenate([[0.0], numpy.cumsum(steps)]), lat


def _signed_area(coords) -> float:
    x, y = coords[:, 0], coords[:, 1]
    return float(numpy.dot(x[:-1], y[1:]) - numpy.dot(x[1:], y[:-1])) / 2


def _followed(vectors, what):
    for _ in range(SPLITS):
        lon, _ = lonlat(vectors)
        wide = numpy.flatnonzero(
            numpy.abs((numpy.diff(lon) + 180) % 360 - 180) > WIDEST_STEP
        )
        if wide.size == 0:
            return vectors
        middles = vectors[wide] + vectors[wide + 1]
        middles /= numpy.linalg.norm(middles, axis=1, keepdims=True)
        vectors = numpy.insert(vectors, wide + 1, middles, axis=0)
    raise ValueError("{}: an edge turned exactly over a pole".format(what))
