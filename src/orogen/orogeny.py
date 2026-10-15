"""Relief raised or cut by the plate boundaries, in metres on an Earth-like
world (dem.py scales it by gravity).

Every cell takes, for each kind of boundary, its nearest boundary sample of
that kind and the profile across it at its signed distance x (km, positive
on the side the sample's normal points to: the overriding plate). Each kind
is its own field, so a cordillera inland of a trench is not cut off where
some other boundary happens to be nearer; where kinds meet, the highest
uplift and the deepest cut win. Profiles are heuristics shaped on Earth, not
results of a model; the numbers below are where to tune them:

    collision   a flat-topped range on both sides, higher and wider with
                shortening S (Himalaya-Tibet: S ~2500 km, ~5 km plateau)
    subduction  a trench offshore, a cordillera inland (Andes)
    arc         a trench, an island arc on the overriding side (Marianas)
    rift        a valley between raised shoulders (East Africa)
    transform   a narrow fracture valley
    ridge       nothing: seafloor.py's age-depth already raises ridges
"""

import numpy

#: km beyond which no boundary shapes the ground.
REACH = 1500.0

#: km of box blur, twice over, on the summed relief: where the nearest
#: sample switches to another boundary line of a different shortening the
#: profiles meet in a straight seam, which this smooths away.
BLUR = 50.0


def collision(x, s):
    height = 6000 * (1 - numpy.exp(-s / 1500))
    half_width = 150 + 0.15 * s
    return height * numpy.exp(-((numpy.abs(x) / half_width) ** 4))


def subduction(x, s):
    trench = -3500 * numpy.exp(-(((x + 60) / 40) ** 2))
    height = 4500 * (1 - numpy.exp(-s / 800))
    cordillera = height * numpy.exp(-(((x - 200) / (100 + 0.05 * s)) ** 2))
    return trench + cordillera


def arc(x, s):
    trench = -3500 * numpy.exp(-(((x + 60) / 40) ** 2))
    islands = 4000 * (1 - numpy.exp(-s / 500)) * numpy.exp(-(((x - 150) / 60) ** 2))
    return trench + islands


def rift(x, s):
    valley = -1500 * numpy.exp(-((x / 50) ** 2))
    shoulders = 800 * numpy.exp(-(((numpy.abs(x) - 90) / 40) ** 2))
    return valley + shoulders


def transform(x, s):
    return -300 * numpy.exp(-((x / 20) ** 2))


PROFILES = {
    "collision": collision,
    "subduction": subduction,
    "arc": arc,
    "rift": rift,
    "transform": transform,
}


def relief(samples, grid, radius_km) -> numpy.ndarray:
    """Metres of relief on the grid from the classified boundary samples:
    the highest uplift any kind raises plus the deepest cut any kind makes.
    Summing kinds stacked a collision on a cordillera on an arc, 13.8 km."""
    lon, lat = grid.centres()
    up = numpy.zeros(lon.shape)
    down = numpy.zeros(lon.shape)
    for kind, profile in PROFILES.items():
        chosen = [s for s in samples if s.kind == kind]
        if not chosen:
            continue
        x, s = nearest(chosen, grid, radius_km)
        shaped = numpy.where(numpy.isfinite(x), profile(x, s), 0.0)
        up = numpy.maximum(up, shaped)
        down = numpy.minimum(down, shaped)
    return blurred(up + down, grid, radius_km)


def blurred(values, grid, radius_km) -> numpy.ndarray:
    """Two passes of a box blur BLUR km wide, east-west wrapping round the
    antimeridian, north-south held at the poles."""
    cell_km = radius_km * numpy.radians(grid.resolution)
    half = max(1, round(BLUR / cell_km / 2))
    for _ in range(2):
        for axis, mode in ((1, "wrap"), (0, "edge")):
            pad = [(0, 0), (0, 0)]
            pad[axis] = (half + 1, half)
            summed = numpy.cumsum(numpy.pad(values, pad, mode=mode), axis=axis)
            ahead = numpy.take(
                summed, numpy.arange(2 * half + 1, summed.shape[axis]), axis
            )
            behind = numpy.take(
                summed, numpy.arange(0, summed.shape[axis] - 2 * half - 1), axis
            )
            values = (ahead - behind) / (2 * half + 1)
    return values


def nearest(samples, grid, radius_km) -> tuple:
    """(signed distance km, shortening km) of each cell to its nearest
    sample, NaN beyond REACH; the sign says which side of it the cell is."""
    lon, lat = grid.centres()
    s_lon = numpy.array([s.lon for s in samples])
    s_lat = numpy.array([s.lat for s in samples])
    cell, index, distance = grid.nearest(s_lon, s_lat, radius_km, REACH)
    normal = numpy.array([s.normal for s in samples])[index]
    c_lon, c_lat = lon.ravel()[cell], lat.ravel()[cell]
    east = ((c_lon - s_lon[index] + 180) % 360 - 180) * numpy.cos(numpy.radians(c_lat))
    north = c_lat - s_lat[index]
    side = numpy.where(east * normal[:, 0] + north * normal[:, 1] >= 0, 1.0, -1.0)
    signed = numpy.full(lon.size, numpy.nan)
    shortening = numpy.zeros(lon.size)
    signed[cell] = side * distance
    shortening[cell] = numpy.array([s.shortening for s in samples])[index]
    return signed.reshape(lon.shape), shortening.reshape(lon.shape)
