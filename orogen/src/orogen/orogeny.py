import numpy

from orogen import noise
from orogen.grid import box_mean

REACH = 1500.0

BLUR = 50.0

FASTEST_CLOSING = 100.0

UPLIFTS = {
    "collision": (1.5e-3, 0.0, 500.0),
    "subduction": (1.0e-3, 200.0, 300.0),
    "arc": (2.5e-4, 150.0, 150.0),
}
ISLAND_FREQUENCY = 20.0


def trench(x):
    return -3500 * numpy.exp(-(((x + 60) / 40) ** 2))


def rift(x):
    valley = -1500 * numpy.exp(-((x / 50) ** 2))
    shoulders = 800 * numpy.exp(-(((numpy.abs(x) - 90) / 40) ** 2))
    return valley + shoulders


def transform(x):
    return -300 * numpy.exp(-((x / 20) ** 2))


DEPRESSIONS = {
    "subduction": trench,
    "arc": trench,
    "rift": rift,
    "transform": transform,
}


# Uplift after Cortial, Peytavie, Galin & Guérin 2019,
# https://doi.org/10.1111/cgf.13614: u0 f(d) g(v), g = v / v0 with their v0.
# u0 is per kind here, and f is their compact (1 - (d/r)^2)^2 about a peak.
def falloff(x, peak, width):
    d = numpy.abs(x) if peak == 0 else numpy.where(x > 0, x, numpy.inf)
    return numpy.clip(1 - ((d - peak) / width) ** 2, 0, 1) ** 2


def uplift(samples, grid, radius_km, duration, seed) -> numpy.ndarray:
    rate = numpy.zeros((grid.height, grid.width))
    for kind, (fastest, peak, width) in UPLIFTS.items():
        x, shortening = nearest([s for s in samples if s.kind == kind], grid, radius_km)
        closing = numpy.minimum(shortening / duration / FASTEST_CLOSING, 1)
        shaped = (
            fastest * closing * falloff(numpy.nan_to_num(x, nan=numpy.inf), peak, width)
        )
        if kind == "arc":
            shaped *= islands(grid, seed)
        rate = numpy.maximum(rate, shaped)
    return rate


def islands(grid, seed) -> numpy.ndarray:
    chain = noise.on_sphere(grid, seed + 3000, octaves=3, frequency=ISLAND_FREQUENCY)
    return 1.6 * numpy.maximum(chain, 0)


def depression(samples, grid, radius_km) -> numpy.ndarray:
    down = numpy.zeros((grid.height, grid.width))
    for kind, profile in DEPRESSIONS.items():
        x, _ = nearest([s for s in samples if s.kind == kind], grid, radius_km)
        down = numpy.minimum(down, numpy.where(numpy.isfinite(x), profile(x), 0.0))
    return blurred(down, grid, radius_km)


def blurred(values, grid, radius_km) -> numpy.ndarray:
    cell_km = radius_km * numpy.radians(grid.resolution)
    half = max(1, round(BLUR / cell_km / 2))
    return box_mean(box_mean(values, half), half)


def nearest(samples, grid, radius_km) -> tuple:
    lon, lat = grid.centres()
    signed = numpy.full(lon.size, numpy.nan)
    shortening = numpy.zeros(lon.size)
    if not samples:
        return signed.reshape(lon.shape), shortening.reshape(lon.shape)
    s_lon = numpy.array([s.lon for s in samples])
    s_lat = numpy.array([s.lat for s in samples])
    cell, index, distance = grid.nearest(s_lon, s_lat, radius_km, REACH)
    normal = numpy.array([s.normal for s in samples])[index]
    c_lon, c_lat = lon.ravel()[cell], lat.ravel()[cell]
    east = ((c_lon - s_lon[index] + 180) % 360 - 180) * numpy.cos(numpy.radians(c_lat))
    north = c_lat - s_lat[index]
    side = numpy.where(east * normal[:, 0] + north * normal[:, 1] >= 0, 1.0, -1.0)
    signed[cell] = side * distance
    shortening[cell] = numpy.array([s.shortening for s in samples])[index]
    return signed.reshape(lon.shape), shortening.reshape(lon.shape)
