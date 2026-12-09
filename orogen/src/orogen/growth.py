import numpy

from orogen import depressions, drainage, noise
from orogen.erosion import receiver_distance
from orogen.grid import box_mean

GROWTH = 20.0
STEP = 1.0
ERODIBILITY = 5.61e-7
REFERENCE_RESOLUTION = 0.5
RESOLUTION_EXPONENT = 0.25
AREA_EXPONENT = 0.5
PLATEAU_HEIGHT = 5000.0
PLATEAU_RAMP = 1000.0
PLATEAU_SMOOTHING = 50.0
PLATEAU_SPREAD = 150.0
PLATEAU_RELIEF = 0.6
ROCK_SPREAD = 0.7
ROCK_FREQUENCY = 24.0
PLATEAU_LOWEST = 0.6
PLATEAU_FREQUENCY = 6.0


# Relief grown from an uplift rate against the stream power law, Cordonnier et
# al. 2016, https://doi.org/10.1111/cgf.12820 (their k, m and n = 1), solved
# implicitly receiver-first as Braun & Willett 2013,
# https://doi.org/10.1016/j.geomorph.2012.10.008, under uniform rain. Where
# the crust has a root (m of crust beyond normal), the rock cut away from it is
# replaced by the share rebound rising from below (Airy isostasy). Closed
# basins are routed across but neither eroded nor filled, so lakes can stay.
def grown(
    base,
    uplift,
    grid,
    radius,
    seed,
    floor,
    root,
    rooting,
    rebound,
    plateau,
    progress=None,
) -> numpy.ndarray:
    random = numpy.random.default_rng(seed)
    area = numpy.broadcast_to(grid.cell_areas(radius), base.shape).ravel()
    floor = floor.ravel()
    dt = STEP * 1e6
    steps = round(GROWTH / STEP)
    k = (
        ERODIBILITY
        * (REFERENCE_RESOLUTION / grid.resolution) ** RESOLUTION_EXPONENT
        * strength(grid, seed).ravel()
    )
    levels = plateau_levels(grid, seed)
    cell_km = radius / 1000 * numpy.radians(grid.resolution)
    z = base.copy()
    root = root.ravel().copy()
    for done in range(1, steps + 1):
        z = z + levelled(z, uplift, plateau * levels, cell_km) * dt
        root += rooting.ravel() * dt
        cut = z.ravel() - eroded(z, floor, area, grid, radius, k * dt, random).ravel()
        used = numpy.minimum(numpy.maximum(cut, 0.0), root)
        root -= used
        z = (z.ravel() - cut + rebound * used).reshape(z.shape)
        if progress:
            progress(done, steps)
    return z


def strength(grid, seed) -> numpy.ndarray:
    return numpy.exp(
        ROCK_SPREAD
        * noise.on_sphere(grid, seed + 8000, octaves=4, frequency=ROCK_FREQUENCY)
    )


# A thickened crust cannot stand higher than its strength allows; it spreads
# into a plateau instead (Braun & Yamato 2010,
# https://doi.org/10.1016/j.tecto.2009.08.032: with basal creep the wedge
# widens into a flat plateau). The regional uplift is held back where the
# ground, smoothed, nears the plateau height, and spread outwards; its folds
# and segments stay, so ranges still rise on the plateau.
def plateau_levels(grid, seed) -> numpy.ndarray:
    field = noise.on_sphere(grid, seed + 8500, octaves=2, frequency=PLATEAU_FREQUENCY)
    share = numpy.clip(0.5 + 0.5 * field, 0, 1)
    return PLATEAU_LOWEST + (1 - PLATEAU_LOWEST) * share


def levelled(z, uplift, plateau, cell_km) -> numpy.ndarray:
    smooth = max(1, round(PLATEAU_SMOOTHING / cell_km / 2))
    mean = box_mean(box_mean(z, smooth), smooth)
    room = numpy.clip((plateau - mean) / PLATEAU_RAMP, 0, 1)
    spread = max(1, round(PLATEAU_SPREAD / cell_km / 2))
    regional = box_mean(box_mean(uplift, smooth), smooth)
    kept = regional * room + (uplift - regional) * (room + PLATEAU_RELIEF * (1 - room))
    moved = box_mean(box_mean(regional * (1 - room), spread), spread)
    return kept + moved * (mean < plateau)


def eroded(z, floor, area, grid, radius, k_dt, random) -> numpy.ndarray:
    land = z > 0
    filled, _, _ = depressions.flood(z, land, grid)
    receiver = drainage.receivers(filled, land, grid, random)
    found = drainage.levels(receiver)
    water = drainage.accumulate(area, receiver, found)
    length = receiver_distance(receiver, grid, radius)
    level = filled.ravel()
    basin = level > z.ravel()
    erodes = land.ravel() & (receiver != numpy.arange(receiver.size)) & ~basin
    with numpy.errstate(divide="ignore", invalid="ignore"):
        factor = numpy.where(erodes, k_dt * water**AREA_EXPONENT / length, 0.0)
    new = numpy.where(land.ravel(), z.ravel(), 0.0)
    for cells in found[1:]:
        cells = cells[erodes[cells]]
        below = receiver[cells]
        base = numpy.where(basin[below], level[below], new[below])
        solved = (new[cells] + factor[cells] * base) / (1 + factor[cells])
        new[cells] = numpy.maximum(solved, floor[cells])
    return numpy.where(land.ravel(), new, z.ravel()).reshape(z.shape)
