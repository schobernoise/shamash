import numpy
import shapely
from shapely.ops import unary_union

from orogen import phase

INITIAL_AGE = 60.0


def age(directory, grid, initial_age: float = INITIAL_AGE, land=None) -> numpy.ndarray:
    duration = float(phase.settings(directory)["duration"])
    present = phase.plates(phase.snapshot(directory, "plates", 0.0))
    shares = phase.plates(directory / "next" / "plates.geojson")
    if land is None:
        land = phase.present_land(directory)
    gap = shapely.box(-180, -90, 180, 90).difference(
        unary_union(list(present.values()))
    )

    lon, lat = grid.centres()
    ages = numpy.full(lon.shape, duration + initial_age)
    for plate_id, share in shares.items():
        half = polygonal(share.intersection(gap))
        if half.is_empty:
            continue
        edge = half.boundary.intersection(present[plate_id].buffer(1e-9))
        ridge = half.boundary.difference(present[plate_id].buffer(1e-9))
        inside = grid.rasterise(half)
        if not inside.any() or edge.is_empty or ridge.is_empty:
            continue
        points = shapely.points(lon[inside], lat[inside])
        d = shapely.distance(points, ridge)
        e = shapely.distance(points, edge)
        ages[inside] = duration * d / numpy.maximum(d + e, 1e-12)
    ages[grid.rasterise(land)] = numpy.nan
    return ages


def polygonal(geometry):
    return unary_union(
        [
            part
            for part in shapely.get_parts(geometry)
            if part.geom_type in ("Polygon", "MultiPolygon")
        ]
    )


# GDH1, Stein & Stein 1992, https://doi.org/10.1038/359123a0
def depth(ages: numpy.ndarray) -> numpy.ndarray:
    young = 2600 + 365 * numpy.sqrt(numpy.minimum(ages, 20))
    old = 5651 - 2473 * numpy.exp(-0.0278 * ages)
    return numpy.where(ages < 20, young, old)
