import heapq
from array import array

import numpy

from orogen.depressions import OFFSETS
from orogen.grid import Grid, box_mean

RESOLUTION = 1.0
SHADOW_SCALE = 3000.0
DRIEST = 0.05
DRY_FROM = 0.4
BASIN_KEPT = 150.0


def coarsening(grid) -> int:
    factor = max(1, round(RESOLUTION / grid.resolution))
    while grid.width % factor or grid.height % factor:
        factor -= 1
    return factor


def blocks(values, factor, reduce) -> numpy.ndarray:
    rows, cols = values.shape
    return reduce(values.reshape(rows // factor, factor, cols // factor, factor), axis=(1, 3))


# The climb moist air needs on its easiest way in from the sea: every rise on
# the way counts, descents give nothing back. Orographic rain falls on the
# climb and leaves the air drier beyond it (Roe 2005,
# https://doi.org/10.1146/annurev.earth.33.092203.122541), so high ground far
# inland, and ground behind rims, is dry. Found as a shortest path from every sea cell (Dijkstra),
# each step costing its rise, on a grid of about RESOLUTION degrees that takes
# each block's highest ground, so a narrow rim still counts.
def shadow(z, grid) -> numpy.ndarray:
    factor = coarsening(grid)
    coarse = Grid(grid.resolution * factor)
    high = numpy.maximum(blocks(z, factor, numpy.max), 0.0)
    width, height, half = coarse.width, coarse.height, coarse.width // 2
    level = array("d", high.ravel().tolist())
    climb = array("d", [numpy.inf]) * len(level)
    heap = []
    for cell in numpy.flatnonzero(high.ravel() <= 0).tolist():
        climb[cell] = 0.0
        heap.append((0.0, cell))
    heapq.heapify(heap)
    while heap:
        reached, cell = heapq.heappop(heap)
        if reached > climb[cell]:
            continue
        row, col = divmod(cell, width)
        for dr, dc in OFFSETS:
            r, c = row + dr, col + dc
            if r < 0:
                r, c = 0, c + half
            elif r == height:
                r, c = height - 1, c + half
            j = r * width + c % width
            step = reached + max(0.0, level[j] - level[cell])
            if step < climb[j]:
                climb[j] = step
                heapq.heappush(heap, (step, j))
    climbed = numpy.frombuffer(climb, float).reshape(high.shape)
    if not numpy.isfinite(climbed).all():
        climbed = numpy.where(numpy.isfinite(climbed), climbed, high)
    fine = numpy.repeat(numpy.repeat(climbed, factor, axis=0), factor, axis=1)
    return box_mean(box_mean(fine, max(1, factor // 2)), max(1, factor // 2))


def wetness(z, grid) -> numpy.ndarray:
    return DRIEST + (1 - DRIEST) * numpy.exp(-shadow(z, grid) / SHADOW_SCALE)


def dryness(wet) -> numpy.ndarray:
    return numpy.clip((DRY_FROM - wet) / (DRY_FROM - DRIEST), 0.0, 1.0)
