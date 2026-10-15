"""Where a phase's plates overlapped and pulled apart, accumulated over its
snapshots: on a fixed grid, the Myr each cell lay under two or more plates
(convergence) and under none (divergence). Cells are places, not crust --
the crust moves on with its plate -- so this is a footprint of where the
action was, the raw input for deciding where mountains rise.
"""

import numpy

from orogen import phase


def footprint(directory, grid) -> tuple:
    """(overlap_myr, gap_myr) arrays over the grid."""
    step = float(phase.settings(directory)["step"])
    overlap = numpy.zeros((grid.height, grid.width))
    gap = numpy.zeros((grid.height, grid.width))
    for t in phase.times(directory)[:-1]:
        cover = sum(
            grid.rasterise(plate).astype(int)
            for plate in phase.plates(phase.snapshot(directory, "plates", t)).values()
        )
        overlap += step * (cover >= 2)
        gap += step * (cover == 0)
    return overlap, gap
