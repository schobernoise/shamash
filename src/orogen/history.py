import numpy

from orogen import phase


def footprint(directory, grid) -> tuple:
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
