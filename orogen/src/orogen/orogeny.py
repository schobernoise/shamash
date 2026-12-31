import numpy

from orogen import noise, rotation
from orogen.grid import box_mean

REACH = 1500.0

BLUR = 50.0

FASTEST_CLOSING = 100.0

UPLIFTS = {
    "collision": (2.0e-3, 40.0, 80.0, 160.0),
    "subduction": (1.3e-3, 200.0, 120.0, 250.0),
    "arc": (2.5e-4, 150.0, 100.0, 100.0),
}
ISLAND_FREQUENCY = 20.0
FOLD_WAVELENGTH = 60.0
FOLD_CELLS = 4
FOLD_AMPLITUDE = 0.8
FOLD_WANDER = 1.0
FOLD_FREQUENCY = 24.0
FOLD_PATCH_FREQUENCY = 16.0
SEGMENT_SPREAD = 0.5
SEGMENT_FREQUENCY = 12.0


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
# u0 is per kind here, and f is their compact (1 - (d/r)^2)^2 about a peak,
# steeper towards the boundary than behind it: Cordonnier, Cani, Benes, Braun
# & Galin 2018, https://doi.org/10.1109/TVCG.2017.2689022, a range is
# asymmetric, its front over the main fault.
def falloff(x, peak, front, back):
    d = x - peak
    width = numpy.where(d < 0, front, back)
    return numpy.clip(1 - (d / width) ** 2, 0, 1) ** 2


# Folds as Cordonnier et al. 2018: the uplift varies sinusoidally along lines
# parallel to the boundary, a wavelength apart.
def fold_wavelength(grid, radius_km) -> float:
    return max(FOLD_WAVELENGTH, FOLD_CELLS * radius_km * numpy.radians(grid.resolution))


def fold_fields(grid, wavelength, seed) -> tuple:
    wander = FOLD_WANDER * wavelength * noise.on_sphere(
        grid, seed + 6000, octaves=4, frequency=FOLD_FREQUENCY
    )
    patches = numpy.clip(
        0.5
        + 0.5
        * noise.on_sphere(grid, seed + 6500, octaves=3, frequency=FOLD_PATCH_FREQUENCY),
        0,
        1,
    )
    return wander, patches


def folds(x, wander, patches, wavelength) -> numpy.ndarray:
    return 1 + FOLD_AMPLITUDE * patches * numpy.cos(
        2 * numpy.pi * (x + wander) / wavelength
    )


def segments(grid, seed) -> numpy.ndarray:
    return numpy.exp(
        SEGMENT_SPREAD
        * noise.on_sphere(grid, seed + 7000, octaves=3, frequency=SEGMENT_FREQUENCY)
    )


def uplift(samples, grid, radius_km, duration, seed) -> numpy.ndarray:
    rate = numpy.zeros((grid.height, grid.width))
    wavelength = fold_wavelength(grid, radius_km)
    wander, patches = fold_fields(grid, wavelength, seed)
    for kind, (fastest, peak, front, back) in UPLIFTS.items():
        x, shortening = nearest([s for s in samples if s.kind == kind], grid, radius_km)
        closing = numpy.minimum(shortening / duration / FASTEST_CLOSING, 1)
        across = numpy.nan_to_num(x, nan=-numpy.inf)
        if kind != "collision":
            across = numpy.where(across > 0, across, -numpy.inf)
        shaped = fastest * closing * falloff(across, peak, front, back)
        shaped *= folds(numpy.nan_to_num(x), wander, patches, wavelength)
        if kind == "arc":
            shaped *= islands(grid, seed)
        rate = numpy.maximum(rate, shaped)
    return rate * segments(grid, seed)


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
    away = rotation.unit(lon.ravel()[cell], lat.ravel()[cell])
    s_east, s_north = rotation.unit(s_lon + 90, 0 * s_lat), rotation.unit(s_lon, s_lat + 90)
    east = (away * s_east[index]).sum(axis=1)
    north = (away * s_north[index]).sum(axis=1)
    side = numpy.where(east * normal[:, 0] + north * normal[:, 1] >= 0, 1.0, -1.0)
    signed[cell] = side * distance
    shortening[cell] = numpy.array([s.shortening for s in samples])[index]
    return signed.reshape(lon.shape), shortening.reshape(lon.shape)
