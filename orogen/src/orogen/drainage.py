import numpy

from orogen.depressions import OFFSETS


# D8, every cell draining to its steepest of eight neighbours: O'Callaghan &
# Mark 1984, https://doi.org/10.1016/S0734-189X(84)80011-0. Given a random
# generator, Rho8 (Fairfield & Leymarie 1991, https://doi.org/10.1029/90WR02658):
# a diagonal step's length is (2 - r) / sqrt(2) of its own, r uniform in [0, 1),
# so flow follows the gradient on average instead of lining up with the grid.
def receivers(
    filled: numpy.ndarray, land: numpy.ndarray, grid, random=None
) -> numpy.ndarray:
    ringed = grid.ringed(filled)
    steepest = numpy.zeros(filled.shape)
    way = numpy.full(filled.shape, -1, numpy.int8)
    for number, (dr, dc) in enumerate(OFFSETS):
        length = grid.step_length(dr, dc)
        if random is not None and dr and dc:
            length = length * (2 - random.random(filled.shape)) / numpy.sqrt(2)
        slope = (
            filled - ringed[1 + dr : grid.height + 1 + dr, 1 + dc : grid.width + 1 + dc]
        )
        slope /= length
        steeper = land & (slope > steepest)
        numpy.copyto(steepest, slope, where=steeper)
        way[steeper] = number
    receiver = numpy.arange(filled.size)
    for number, (dr, dc) in enumerate(OFFSETS):
        cells = numpy.flatnonzero(way == number)
        receiver[cells] = grid.neighbour(dr, dc, cells)
    return receiver


def levels(receiver: numpy.ndarray) -> list:
    cells = numpy.arange(receiver.size)
    root = receiver == cells
    draining = cells[~root]
    donors = draining[numpy.argsort(receiver[draining], kind="stable")]
    count = numpy.bincount(receiver[draining], minlength=receiver.size)
    first = numpy.cumsum(count) - count
    frontier, found = cells[root], []
    while frontier.size:
        found.append(frontier)
        counts = count[frontier]
        total = int(counts.sum())
        if not total:
            break
        starts = numpy.repeat(first[frontier] - numpy.cumsum(counts) + counts, counts)
        frontier = donors[starts + numpy.arange(total)]
    return found


def accumulate(
    values: numpy.ndarray, receiver: numpy.ndarray, found: list, passes=None
) -> numpy.ndarray:
    total = values.astype(float).ravel().copy()
    for cells in reversed(found[1:]):
        carried = total[cells] if passes is None else total[cells] * passes[cells]
        numpy.add.at(total, receiver[cells], carried)
    return total


def accumulate_clamped(
    values: numpy.ndarray, receiver: numpy.ndarray, found: list
) -> numpy.ndarray:
    total = values.astype(float).ravel().copy()
    for cells in reversed(found[1:]):
        carried = numpy.maximum(total[cells], 0)
        total[cells] = carried
        numpy.add.at(total, receiver[cells], carried)
    return numpy.maximum(total, 0)
