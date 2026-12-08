import numpy

INITIAL_AGE = 60.0


# GDH1, Stein & Stein 1992, https://doi.org/10.1038/359123a0
def depth(ages: numpy.ndarray) -> numpy.ndarray:
    young = 2600 + 365 * numpy.sqrt(numpy.minimum(ages, 20))
    old = 5651 - 2473 * numpy.exp(-0.0278 * ages)
    return numpy.where(ages < 20, young, old)
