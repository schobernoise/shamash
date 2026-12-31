import heapq
from collections import deque

import numpy
from scipy.sparse import csr_array
from scipy.sparse.csgraph import breadth_first_order, minimum_spanning_tree

EPSILON = 1e-3
OFFSETS = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]


def coast(land: numpy.ndarray, grid) -> numpy.ndarray:
    flat = land.ravel()
    touching = numpy.zeros(flat.size, bool)
    for dr, dc in OFFSETS:
        touching |= flat[grid.neighbour(dr, dc)]
    return numpy.flatnonzero(~flat & touching)


def steepest_descent(heights, near) -> numpy.ndarray:
    lowest = heights.copy()
    receiver = numpy.arange(heights.size, dtype=numpy.int32)
    for j in near:
        beside = heights[j]
        lower = numpy.flatnonzero(beside < lowest[:-1])
        lowest[lower], receiver[lower] = beside[lower], j[lower]
    return receiver


def basins(receiver) -> tuple:
    pits = numpy.flatnonzero(receiver == numpy.arange(receiver.size))
    number = numpy.zeros(receiver.size, numpy.int32)
    number[pits] = numpy.arange(pits.size)
    further = receiver[receiver]
    while not numpy.array_equal(further, receiver):
        receiver, further = further, further[further]
    return number[receiver], pits.size


def basin_passes(heights, near, basin, count) -> csr_array:
    rows, cols, passes = [], [], []
    for j in near:
        other = basin[j]
        apart = numpy.flatnonzero(basin[:-1] < other)
        rows.append(basin[apart])
        cols.append(other[apart])
        passes.append(numpy.maximum(heights[apart], heights[j[apart]]))
    rows, cols, passes = map(numpy.concatenate, (rows, cols, passes))
    order = numpy.argsort(rows, kind="stable")
    starts = numpy.append(0, numpy.bincount(rows, minlength=count).cumsum())
    starts = starts.astype(numpy.int32)
    return csr_array((passes[order], cols[order], starts), shape=(count, count))


def lowest_passes(passes) -> numpy.ndarray:
    sea = passes.shape[0] - 1
    tree = minimum_spanning_tree(passes)
    parent = breadth_first_order(tree, sea, directed=False)[1]
    parent[sea] = sea
    tree = tree.tocoo()
    highest = numpy.full(sea + 1, -numpy.inf)
    for a, b in ((tree.row, tree.col), (tree.col, tree.row)):
        up = parent[a] == b
        highest[a[up]] = tree.data[up]
    while (parent != sea).any():
        highest = numpy.maximum(highest, highest[parent])
        parent = parent[parent]
    return highest


# The land at or below the lowest pass on its way from the sea, found over the
# graph of the basins and the passes between them (Cordonnier, Bovy & Braun
# 2019, https://doi.org/10.5194/esurf-7-549-2019).
def below_passes(heights, near) -> numpy.ndarray:
    basin, count = basins(steepest_descent(heights, near))
    level = lowest_passes(basin_passes(heights, near, basin, count))[basin]
    low = heights < level
    flat = numpy.flatnonzero(heights[:-1] == level[:-1])
    around = near[:, flat]
    first = numpy.maximum(heights[around], level[around]).min(axis=0)
    low[flat] = first >= heights[flat]
    return low


# Priority-Flood+epsilon with a plain queue for the cells it raises: Barnes,
# Lehman & Mulla 2014, https://doi.org/10.1016/j.cageo.2013.04.024. Only cells
# below their pass and the rims around them are visited.
def flood(heights: numpy.ndarray, land: numpy.ndarray, grid) -> tuple:
    if not numpy.array_equal(land, heights > 0):
        raise ValueError(
            "the flood needs all land above 0 m and all sea at or below it"
        )
    ground = numpy.asarray(heights, float).ravel()
    cells = numpy.flatnonzero(land)
    number = numpy.full(ground.size, cells.size, numpy.int32)
    number[cells] = numpy.arange(cells.size)
    near = numpy.stack([number[grid.neighbour(dr, dc, cells)] for dr, dc in OFFSETS])
    sea = cells.size
    z = numpy.append(ground[cells], -numpy.inf)
    low = numpy.zeros(z.size, bool) if land.all() else below_passes(z, near)
    rims = ~low[:-1] & low[near].any(axis=0)
    heap = [(z[i], i) for i in numpy.flatnonzero(rims).tolist()]
    heapq.heapify(heap)
    filled, label, spill = z.copy(), numpy.full(z.size, -1), []
    z, level, name, waiting, around = map(
        memoryview, (z, filled, label, low, near.ravel())
    )
    raised, passed = deque(), bytearray(z.nbytes // 8)

    def beside(cell):
        return around[cell::sea].tolist()

    def reached(cell, now):
        return cell == sea or any(
            passed[c] if name[c] >= 0 else not waiting[c] and (z[c], c) <= now
            for c in beside(cell)
        )

    while heap:
        now = heapq.heappop(heap)
        if name[now[1]] >= 0:
            continue
        raised.append(now[1])
        while raised:
            cell = raised.popleft()
            top, own = level[cell], name[cell]
            for j in beside(cell):
                if waiting[j]:
                    waiting[j] = False
                    if z[j] > top:
                        heapq.heappush(heap, (z[j], j))
                        continue
                elif own < 0 or name[j] >= 0 or z[j] > top or reached(j, now):
                    continue
                level[j] = top + EPSILON
                name[j] = len(spill) if own < 0 else own
                if own < 0:
                    spill.append(cell)
                raised.append(j)
            if own >= 0:
                passed[cell] = True
    surface, labels = ground.copy(), numpy.full(ground.size, -1)
    surface[cells], labels[cells] = filled[:-1], label[:-1]
    return (
        surface.reshape(heights.shape),
        labels.reshape(heights.shape),
        cells[numpy.array(spill, numpy.int64)],
    )
