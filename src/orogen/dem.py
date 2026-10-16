import json

import numpy

from orogen import boundaries, noise, orogeny, phase, seafloor

EARTH_GRAVITY = 9.80665

COAST_HEIGHT = 50.0
INTERIOR_HEIGHT = 450.0
INTERIOR_SCALE = 400.0

SHELF_DEPTH = 130.0
SHELF_WIDTH = 100.0
SLOPE_WIDTH = 200.0

COAST_REACH = 2500.0

ROUGHNESS = 150.0
MOUNTAIN_ROUGHNESS = 0.25


def compose(directory, grid, gravity, elevation_range, seed, initial_age):
    radius_km = phase.settings(directory)["radius"] / 1000
    ages = seafloor.age(directory, grid, initial_age)
    floor = -seafloor.depth(ages)
    land = phase.land(phase.snapshot(directory, "continents", 0.0))
    on_land = grid.rasterise(land)

    coast = coast_distance(land, grid, radius_km)
    rise = INTERIOR_HEIGHT - (INTERIOR_HEIGHT - COAST_HEIGHT) * numpy.exp(
        -coast / INTERIOR_SCALE
    )
    shelf = -SHELF_DEPTH * numpy.minimum(coast / SHELF_WIDTH, 1)
    slope = numpy.clip((coast - SHELF_WIDTH) / SLOPE_WIDTH, 0, 1)
    sea = shelf + slope * (floor - shelf)
    base = numpy.where(on_land, rise, sea)

    samples = boundaries.classify(directory, lambda p: grid.at(ages, p.x, p.y))
    relief = orogeny.relief(samples, grid, radius_km)
    plain = noise.on_sphere(grid, seed)
    ridged = noise.on_sphere(grid, seed + 1000, ridged=True)
    detail = ROUGHNESS * plain + MOUNTAIN_ROUGHNESS * numpy.maximum(relief, 0) * ridged
    low, high = elevation_range
    return numpy.clip(base + EARTH_GRAVITY / gravity * (relief + detail), low, high)


def coast_distance(land, grid, radius_km) -> numpy.ndarray:
    points = []
    for ring in rings(land):
        count = max(2, int(ring.length / 0.1))
        points += [ring.interpolate(k / count, normalized=True) for k in range(count)]
    cells, _, km = grid.nearest(
        numpy.array([p.x for p in points]),
        numpy.array([p.y for p in points]),
        radius_km,
        reach_km=COAST_REACH,
    )
    distance = numpy.full(grid.width * grid.height, numpy.inf)
    distance[cells] = km
    return distance.reshape(grid.height, grid.width)


def rings(geometry):
    for polygon in getattr(geometry, "geoms", [geometry]):
        yield polygon.exterior
        yield from polygon.interiors


def build(
    directory,
    out,
    grid,
    gravity,
    elevation,
    seed,
    initial_age=seafloor.INITIAL_AGE,
    asc=False,
    crs=None,
):
    heights = compose(directory, grid, gravity, elevation, seed, initial_age)
    out.mkdir(parents=True, exist_ok=True)
    if asc:
        grid.write(out / "dem.asc", heights, crs)
    grid.write_png16(out / "dem.png", heights, *elevation)
    grid.write_png8(out / "dem_8bit.png", heights, *elevation)
    (out / "dem.json").write_text(
        json.dumps({"resolution": grid.resolution, "elevation": list(elevation)})
        + "\n",
        encoding="utf-8",
    )
    return heights
