"""One global DEM of a phase's present, composed from the other algorithms:

    base     continents rise from lowlands at the coast to an interior
             plateau; the sea floor falls from the coast over a shelf and a
             slope to its age-depth (seafloor.py)
    relief   the boundaries' mountains, trenches and rifts (orogeny.py)
    detail   fractal noise on the sphere (noise.py): gentle everywhere,
             ridged and stronger where the boundaries raised the ground

Relief and detail scale with Earth's gravity over the body's: the same
crust stands higher where it weighs less. That is a first-order guess, not
isostasy; the base and the sea floor are left as on Earth. The result is
clipped to the elevation range the map project uses.
"""

import json

import numpy

from orogen import boundaries, noise, orogeny, phase, seafloor

EARTH_GRAVITY = 9.80665

#: m: continental lowland at the coast, and the interior it rises to.
COAST_HEIGHT = 50.0
INTERIOR_HEIGHT = 450.0
#: km over which the land rises (e-folding).
INTERIOR_SCALE = 400.0

#: m and km: the shelf break, and the slope from it down to the ocean floor.
SHELF_DEPTH = 130.0
SHELF_WIDTH = 100.0
SLOPE_WIDTH = 200.0

#: km beyond which the coast no longer shapes the ground: the rise inland has
#: e-folded five times over, shelf and slope end at 300 km.
COAST_REACH = 2500.0

#: Standard deviation of the detail: m everywhere, and as a share of the
#: relief the boundaries raised, in ridged noise.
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
    """km from each cell to the nearest coast, points every 0.1 deg along it;
    infinite beyond COAST_REACH."""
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
    """Every exterior and interior ring of a (multi)polygon."""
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
    """compose() written into out: dem.png (16-bit, `elevation` (low, high)
    spanning black to white), dem_8bit.png, dem.json and, with asc, the float
    grid dem.asc. Returns the heights."""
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
