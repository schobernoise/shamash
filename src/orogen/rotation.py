"""Plates turned rigidly about their Euler poles, as lon/lat polygons.

A finite rotation about a pole carries every point of a plate along a small
circle around it (Cox & Hart, *Plate Tectonics: How It Works*, 1986, ch. 4);
the rotation matrix is Rodrigues'. Turning the vertices is the easy part;
the result has to come back as lon/lat polygons within [-180, 180], cut at
the antimeridian and closed through a pole a plate now covers. So a polygon
is first cut into `CELL`-degree pieces, each far smaller than a hemisphere:
each ring of a turned piece then runs the short way between its vertices
and winds around a pole either not at all or once. When it does, it is
closed through the pole on its inside, which its orientation tells: a
rotation keeps it, and the lon/lat plane it was drawn in shows it.

An edge turned within its own great circle's plane -- a meridian edge
turned about an axis on the equator 90 deg from it, as an arrow drawn along
a meridian does -- passes exactly over a pole, where longitude is
undefined. Every rotation is therefore composed with `NUDGE`, a turn too
small to see, so that no edge does; one passing close by is split until
its way around the pole is followed.
"""

import math

import numpy
import shapely
from shapely.affinity import translate
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from orogen import tiling

WORLD = box(-180, -90, 180, 90)

#: Size, degrees, of the pieces a polygon is cut into before it is turned.
CELL = 30.0

#: Longest edge, degrees, of a piece: as long as the drawn edges are.
DENSIFY_DEGREES = 1.0

#: An edge turned to span more longitude than this is split along its great
#: circle, so its path around a pole is followed, not cut short.
WIDEST_STEP = 2.0

#: How often such an edge is halved before it counts as passing over a pole.
SPLITS = 40

CELLS = [
    box(lon, lat, lon + CELL, lat + CELL)
    for lon in numpy.arange(-180, 180, CELL)
    for lat in numpy.arange(-90, 90, CELL)
]


def matrix(pole_lat, pole_lon, angle) -> numpy.ndarray:
    """The rotation by `angle` degrees, right-handed about the pole at
    (pole_lat, pole_lon) degrees, as a 3x3 matrix (Rodrigues' formula)."""
    x, y, z = unit(numpy.array([pole_lon]), numpy.array([pole_lat]))[0]
    cross = numpy.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    a = math.radians(angle)
    return numpy.eye(3) + math.sin(a) * cross + (1 - math.cos(a)) * cross @ cross


#: Grid, degrees, the turned pieces are joined on (snap rounding): pieces
#: next to each other share an edge only to the last few bits, and joined
#: exactly they would leave cracks through the plate.
JOIN_GRID = 1e-9

#: Generic axis and angle, degrees, of the turn every rotation is composed
#: with; 1e-6 deg is about 11 cm on Earth.
NUDGE_POLE = (37.1, 23.9)
NUDGE_ANGLE = 1e-6


def unit(lon, lat) -> numpy.ndarray:
    """(n, 3) unit vectors of lon/lat arrays in degrees."""
    lon, lat = numpy.radians(lon), numpy.radians(lat)
    return numpy.column_stack(
        [
            numpy.cos(lat) * numpy.cos(lon),
            numpy.cos(lat) * numpy.sin(lon),
            numpy.sin(lat),
        ]
    )


def lonlat(vectors) -> tuple:
    """(lon, lat) arrays in degrees of (n, 3) vectors."""
    x, y, z = vectors.T
    return numpy.degrees(numpy.arctan2(y, x)), numpy.degrees(
        numpy.arctan2(z, numpy.hypot(x, y))
    )


def folded(geometry):
    """A lon/lat shape folded into [-180, 180]: what lies beyond the
    antimeridian, as a ring unwrapped across it does, moves 360 deg back."""
    return unary_union(
        [translate(geometry, 360 * k).intersection(WORLD) for k in (-1, 0, 1)]
    )


def pieces(geometry) -> list:
    """A lon/lat geometry within [-180, 180] cut along the `CELL` grid, every
    edge split to `DENSIFY_DEGREES` in the plane it was drawn in. Pieces next
    to each other share their vertices, so they join up again once turned."""
    cut = shapely.intersection(geometry, CELLS)
    return [
        shapely.segmentize(piece, DENSIFY_DEGREES)
        for part in cut
        for piece in tiling.parts(part)
    ]


def rotated(drawn_pieces, rotation, what="a plate") -> list:
    """The pieces turned by a rotation matrix, as polygons within
    [-180, 180] x [-90, 90]. `what` names them when an edge cannot be
    followed."""
    rotation = rotation @ matrix(*NUDGE_POLE, NUDGE_ANGLE)
    polygons = []
    for piece in drawn_pieces:
        outline = _ring(piece.exterior, rotation, what)
        holes = [_ring(ring, rotation, what) for ring in piece.interiors]
        polygons.append(outline.difference(unary_union(holes)) if holes else outline)
    return tiling.parts(folded(shapely.union_all(polygons, grid_size=JOIN_GRID)))


def _ring(ring, rotation, what):
    """One drawn ring turned, as a polygon in one continuous run of
    longitude, closed through the pole it winds around if it does."""
    drawn = numpy.asarray(ring.coords)
    turned = _followed(unit(drawn[:, 0], drawn[:, 1]) @ rotation.T, what)
    lon, lat = lonlat(turned)
    steps = (numpy.diff(lon) + 180) % 360 - 180
    run = lon[0] + numpy.concatenate([[0.0], numpy.cumsum(steps)])
    winding = run[-1] - run[0]
    outline = numpy.column_stack([run, lat])
    if abs(abs(winding) - 360) < 1:
        pole = 90.0 if winding * _signed_area(drawn) > 0 else -90.0
        outline = numpy.vstack([outline, [[run[-1], pole], [run[0], pole]]])
    elif abs(winding) > 1:
        raise ValueError(
            "{}: a piece winds {:.0f} deg around a pole".format(what, winding)
        )
    return Polygon(outline).buffer(0)


def _signed_area(coords) -> float:
    """Shoelace area of a closed ring: positive when anticlockwise."""
    x, y = coords[:, 0], coords[:, 1]
    return float(numpy.dot(x[:-1], y[1:]) - numpy.dot(x[1:], y[:-1])) / 2


def _followed(vectors, what):
    """Turned ring vertices with every edge spanning more than WIDEST_STEP
    of longitude split along its great circle until none does."""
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
