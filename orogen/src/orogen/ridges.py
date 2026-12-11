import math

import shapely
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

from orogen import rotation, tiling

RIDGE_SAMPLING = 0.5


def next_state(plates: dict, continents: dict, polar_limit) -> tuple:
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
    joined = {key: unary_union(polygons) for key, polygons in continents.items()}
    landmasses = [
        (
            (
                None,
                max(
                    joined,
                    key=lambda key: tiling.surface_fraction(
                        joined[key].intersection(piece)
                    ),
                )[1],
            ),
            [piece],
        )
        for piece in tiling.parts(land)
    ]
    return grown, landmasses, seafloor


def ridged(plates: dict, polar_limit) -> tuple:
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
            shapes[key] = polygonal(shapes[key]).union(
                polygonal(share), grid_size=rotation.JOIN_GRID
            )
        seafloor += tiling.surface_fraction(gap)
    shapes = {
        key: tiling.cleaned(polygonal(shape), rotation.JOIN_GRID)
        for key, shape in shapes.items()
    }
    return {
        key: tiling.parts(shape) for key, shape in shapes.items() if tiling.parts(shape)
    }, seafloor


def polygonal(geometry):
    return unary_union(
        [g for g in getattr(geometry, "geoms", [geometry]) if g.geom_type == "Polygon"]
    )
