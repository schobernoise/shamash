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
    flat, drains = filled.ravel(), land.ravel()
    steepest = numpy.zeros(flat.size)
    receiver = numpy.arange(flat.size)
    for dr, dc in OFFSETS:
        neighbour = grid.neighbour(dr, dc)
        length = numpy.broadcast_to(grid.step_length(dr, dc), filled.shape).ravel()
        if random is not None and dr and dc:
            length = length * (2 - random.random(flat.size)) / numpy.sqrt(2)
        slope = (flat - flat[neighbour]) / length
        steeper = drains & (slope > steepest)
        steepest[steeper] = slope[steeper]
        receiver[steeper] = neighbour[steeper]
    return receiver


def levels(receiver: numpy.ndarray) -> list:
    cells = numpy.arange(receiver.size)
    root = receiver == cells
    draining = cells[~root]
    donors = draining[numpy.argsort(receiver[draining], kind="stable")]
    first = numpy.searchsorted(receiver[donors], cells)
    count = numpy.bincount(receiver[draining], minlength=receiver.size)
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
