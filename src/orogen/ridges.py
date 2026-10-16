"""A phase's present as the drawing of the next one: rigid plates made to
tile the globe again. Where they overlap, the plate carrying more continent
keeps the ground, as oceanic crust is what subducts; where they pulled
apart, the gap is new seafloor, shared between the plates around it along
the line equidistant from them -- the mid-ocean ridge.
"""

import math

import shapely
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

from orogen import tiling

#: Spacing, degrees, of the points along a gap's edge from which its new
#: seafloor is shared out between the plates around it.
RIDGE_SAMPLING = 0.5


def next_state(plates: dict, continents: dict, polar_limit) -> tuple:
    """The present as the drawing of a next phase: (plates, continents,
    seafloor). Plates are made disjoint, the one carrying more continent
    keeping an overlap, and grown over the gaps between them (`ridged`);
    continents that touch are merged into one landmass each, under the name
    of their largest part. seafloor is the share of the surface the gaps
    covered."""
    land = unary_union([p for polygons in continents.values() for p in polygons])
    whole = {key: unary_union(polygons) for key, polygons in plates.items()}
    order = sorted(
        whole,
        key=lambda key: (
            -tiling.surface_fraction(whole[key].intersection(land)),
            key[0],
        ),
    )
    disjoint, taken = {}, Polygon()
    for key in order:
        own = whole[key].difference(taken)
        if tiling.parts(own):
            disjoint[key] = own
        taken = taken.union(whole[key])
    grown, seafloor = ridged(disjoint, polar_limit)
    landmasses = [
        (
            (
                None,
                max(
                    continents,
                    key=lambda key: tiling.surface_fraction(
                        unary_union(continents[key]).intersection(piece)
                    ),
                )[1],
            ),
            [piece],
        )
        for piece in tiling.parts(land)
    ]
    return grown, landmasses, seafloor


def ridged(plates: dict, polar_limit) -> tuple:
    """Plates grown over the gaps between them, each gap shared out along
    its ridge. Returns ({key: polygons}, the share of the surface the gaps
    covered). Distances are taken in the lon/lat plane, so a ridge near a
    pole is skewed towards it, and a gap cut by the antimeridian is shared
    out on each side separately."""
    shapes = dict(plates)
    edges = {key: shape.buffer(1e-9) for key, shape in shapes.items()}
    uncovered = tiling.drawn_world(polar_limit).difference(
        unary_union(list(shapes.values()))
    )
    seafloor = 0.0
    for gap in tiling.parts(uncovered):
        seeds = {}
        for key, edge in edges.items():
            border = gap.boundary.intersection(edge)
            for line in getattr(border, "geoms", [border]):
                if line.geom_type != "LineString" or line.length == 0:
                    continue
                count = max(2, math.ceil(line.length / RIDGE_SAMPLING) + 1)
                for i in range(count):
                    point = line.interpolate(i / (count - 1), normalized=True)
                    seeds.setdefault((round(point.x, 6), round(point.y, 6)), key)
        owners = set(seeds.values())
        if not owners:
            continue
        if len(owners) == 1:
            shares = {owners.pop(): gap}
        else:
            cells = shapely.voronoi_polygons(
                MultiPoint(list(seeds)), extend_to=gap, ordered=True
            ).geoms
            shares = {}
            for cell, key in zip(cells, seeds.values()):
                shares.setdefault(key, []).append(cell)
            shares = {
                key: unary_union(cells).intersection(gap)
                for key, cells in shares.items()
            }
        for key, share in shares.items():
            shapes[key] = shapes[key].union(share)
        seafloor += tiling.surface_fraction(gap)
    return {
        key: tiling.parts(shape) for key, shape in shapes.items() if tiling.parts(shape)
    }, seafloor
