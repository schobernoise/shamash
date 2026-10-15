"""Seafloor age and depth at the present of one tectonics phase.

Rigid plates leave the ocean they open as a gap; shamash-core's next/
shares each gap between the plates around it along a mid-ocean ridge. In
each plate's half of a gap the crust is youngest at the ridge and as old as
the phase at the plate's edge, where the gap began to open when the phase
started:

    age = duration * d / (d + e),  d: distance to the ridge, e: to the edge

which is exact for constant, symmetric spreading between plates that
started out adjacent -- every drawing that tiles the globe. Distances are
taken in the lon/lat plane, so a ratio near a pole is skewed. Ocean floor
that already existed when the phase began is `duration + initial_age` old;
continents have no seafloor age (NaN).

Depth is GDH1, Stein & Stein 1992, https://doi.org/10.1038/359123a0:
2600 + 365 sqrt(t) m below 20 Myr, 5651 - 2473 exp(-0.0278 t) m after.
"""

import numpy
import shapely
from shapely.ops import unary_union

from orogen import phase

#: Myr: how old the ocean floor that a phase starts with is assumed to be.
INITIAL_AGE = 60.0


def age(directory, grid, initial_age: float = INITIAL_AGE) -> numpy.ndarray:
    duration = float(phase.settings(directory)["duration"])
    present = phase.plates(phase.snapshot(directory, "plates", 0.0))
    shares = phase.plates(directory / "next" / "plates.geojson")
    land = phase.land(phase.snapshot(directory, "continents", 0.0))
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
    """The polygons of an overlay result, without the stray lines and points
    a GeometryCollection carries along shared edges."""
    return unary_union(
        [
            part
            for part in shapely.get_parts(geometry)
            if part.geom_type in ("Polygon", "MultiPolygon")
        ]
    )


def depth(ages: numpy.ndarray) -> numpy.ndarray:
    """Metres below sea level for a seafloor age in Myr (GDH1)."""
    young = 2600 + 365 * numpy.sqrt(numpy.minimum(ages, 20))
    old = 5651 - 2473 * numpy.exp(-0.0278 * ages)
    return numpy.where(ages < 20, young, old)
