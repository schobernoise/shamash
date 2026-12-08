import numpy

from orogen import depressions, drainage
from orogen.erosion import receiver_distance

GROWTH = 20.0
STEP = 1.0
ERODIBILITY = 5.61e-7
REFERENCE_RESOLUTION = 0.5
RESOLUTION_EXPONENT = 0.25
AREA_EXPONENT = 0.5


# Relief grown from an uplift rate against the stream power law, Cordonnier et
# al. 2016, https://doi.org/10.1111/cgf.12820 (their k, m and n = 1), solved
# implicitly receiver-first as Braun & Willett 2013,
# https://doi.org/10.1016/j.geomorph.2012.10.008, under uniform rain. Where
# the crust has a root (m of crust beyond normal), the rock cut away from it is
# replaced by the share rebound rising from below (Airy isostasy). Closed
# basins are routed across but neither eroded nor filled, so lakes can stay.
def grown(
    base, uplift, grid, radius, seed, floor, root, rooting, rebound, progress=None
) -> numpy.ndarray:
    random = numpy.random.default_rng(seed)
    area = numpy.broadcast_to(grid.cell_areas(radius), base.shape).ravel()
    floor = floor.ravel()
    dt = STEP * 1e6
    steps = round(GROWTH / STEP)
    k = ERODIBILITY * (REFERENCE_RESOLUTION / grid.resolution) ** RESOLUTION_EXPONENT
    z = base.copy()
    root = root.ravel().copy()
    for done in range(1, steps + 1):
        z = z + uplift * dt
        root += rooting.ravel() * dt
        cut = z.ravel() - eroded(z, floor, area, grid, radius, k * dt, random).ravel()
        used = numpy.minimum(numpy.maximum(cut, 0.0), root)
        root -= used
        z = (z.ravel() - cut + rebound * used).reshape(z.shape)
        if progress:
            progress(done, steps)
    return z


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
