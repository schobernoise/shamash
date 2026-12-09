import numpy
import shapely

from orogen import boundaries, climate, noise
from orogen.grid import read_asc

FRONTS = {"subduction": 180.0, "arc": 150.0}
ARC_SHARE = 0.3
ARC_HEIGHT = 1500.0
HOTSPOTS = 40
HOTSPOT_SPACING = 500.0
HOTSPOT_SHARE = 0.1
HOTSPOT_HEIGHT = 2500.0
SEAMOUNT_HEIGHT = 6000.0
RADIUS = 20.0
RADIUS_CELLS = 1.5
SMALLEST = 0.5


# Arc volcanoes stand where the slab is about 100 km deep, a front some
# 100-200 km behind the trench (England, Engdahl & Thatcher 2004,
# https://doi.org/10.1111/j.1365-246x.2003.02132.x).
def arc_vents(samples, rng) -> list:
    vents = []
    for s in samples:
        if s.kind not in FRONTS or rng.random() > ARC_SHARE:
            continue
        p = boundaries.offset(
            shapely.Point(s.lon, s.lat), s.normal, FRONTS[s.kind] / 111.2
        )
        vents.append(
            (p.x, p.y, ARC_HEIGHT * (SMALLEST + (1 - SMALLEST) * rng.random()))
        )
    return vents


# Hotspots over the strongest upwellings, after Morgan 1971's plumes
# (https://doi.org/10.1038/230042a0).
def hotspot_vents(directory, grid, radius_km, seed, rng) -> list:
    lon, lat = grid.centres()
    path = directory.parent / "convection" / "convection.asc"
    if path.exists():
        potential, _ = read_asc(path)
        field = climate.sample(numpy.nan_to_num(potential), lon, lat)
    else:
        field = noise.on_sphere(grid, seed + 11000, octaves=3, frequency=4.0)
    weight = numpy.cos(numpy.radians(lat)).ravel()
    candidates = numpy.flatnonzero(
        field.ravel() >= numpy.quantile(field, 1 - HOTSPOT_SHARE)
    )
    order = rng.permutation(candidates)
    chosen = []
    for cell in order:
        if len(chosen) == HOTSPOTS:
            break
        if rng.random() > weight[cell]:
            continue
        x, y = lon.ravel()[cell], lat.ravel()[cell]
        if (
            chosen
            and numpy.min(
                great_circle_km(
                    x,
                    y,
                    numpy.array(chosen)[:, 0],
                    numpy.array(chosen)[:, 1],
                    radius_km,
                )
            )
            < HOTSPOT_SPACING
        ):
            continue
        chosen.append((x, y, SMALLEST + (1 - SMALLEST) * rng.random()))
    return chosen


def great_circle_km(lon, lat, lons, lats, radius_km):
    a, b = numpy.radians(lat), numpy.radians(lats)
    d = (
        numpy.sin((b - a) / 2) ** 2
        + numpy.cos(a) * numpy.cos(b) * numpy.sin(numpy.radians(lons - lon) / 2) ** 2
    )
    return 2 * radius_km * numpy.arcsin(numpy.sqrt(numpy.clip(d, 0, 1)))


def cones(samples, directory, grid, radius_km, seed) -> tuple:
    rng = numpy.random.default_rng(seed + 10000)
    arcs = profile(arc_vents(samples, rng), grid, radius_km)
    hotspots = profile(
        hotspot_vents(directory, grid, radius_km, seed, rng), grid, radius_km
    )
    return arcs, hotspots


def profile(vents, grid, radius_km) -> numpy.ndarray:
    lon, _ = grid.centres()
    out = numpy.zeros(lon.size)
    if not vents:
        return out.reshape(lon.shape)
    cell_km = radius_km * numpy.radians(grid.resolution)
    radius = max(RADIUS, RADIUS_CELLS * cell_km)
    v = numpy.array(vents)
    cell, index, distance = grid.nearest(v[:, 0], v[:, 1], radius_km, radius)
    out[cell] = v[index, 2] * (1 - distance / radius) ** 1.5
    return out.reshape(lon.shape)


def raised(surface, arcs, hotspots, lighter) -> numpy.ndarray:
    hot = numpy.where(surface > 0, HOTSPOT_HEIGHT, SEAMOUNT_HEIGHT) * hotspots
    return lighter * (arcs + hot)
