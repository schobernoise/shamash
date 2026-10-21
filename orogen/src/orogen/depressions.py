import heapq
from array import array
from collections import deque

import numpy

EPSILON = 1e-3
OFFSETS = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]


def coast(land: numpy.ndarray, grid) -> numpy.ndarray:
    flat = land.ravel()
    touching = numpy.zeros(flat.size, bool)
    for dr, dc in OFFSETS:
        touching |= flat[grid.neighbour(dr, dc)]
    return numpy.flatnonzero(~flat & touching)


# Priority-Flood+epsilon with a plain queue for the cells it raises: Barnes,
# Lehman & Mulla 2014, https://doi.org/10.1016/j.cageo.2013.04.024
def flood(heights: numpy.ndarray, land: numpy.ndarray, grid) -> tuple:
    width, height, half = grid.width, grid.height, grid.width // 2
    z = array("d", heights.ravel().tolist())
    filled = array("d", z)
    closed = bytearray((~land.ravel()).astype(numpy.uint8).tobytes())
    label = array("q", [-1]) * len(z)
    spill = []
    heap = [(z[i], i) for i in coast(land, grid).tolist()]
    heapq.heapify(heap)
    raised = deque()
    while heap or raised:
        cell = raised.popleft() if raised else heapq.heappop(heap)[1]
        level = filled[cell]
        row, col = divmod(cell, width)
        for dr, dc in OFFSETS:
            r, c = row + dr, col + dc
            if r < 0:
                r, c = 0, c + half
            elif r == height:
                r, c = height - 1, c + half
            j = r * width + c % width
            if closed[j]:
                continue
            closed[j] = 1
            if z[j] <= level:
                filled[j] = level + EPSILON
                if label[cell] < 0:
                    label[j] = len(spill)
                    spill.append(cell)
                else:
                    label[j] = label[cell]
                raised.append(j)
            else:
                heapq.heappush(heap, (z[j], j))
    shape = heights.shape
    return (
        numpy.frombuffer(filled, float).reshape(shape),
        numpy.frombuffer(label, numpy.int64).reshape(shape),
        numpy.array(spill, numpy.int64),
    )
