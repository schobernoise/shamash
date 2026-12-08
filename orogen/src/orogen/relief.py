import numpy

from orogen import texture
from orogen.grid import write_rgba

RAMP = (
    (-11000.0, "#1b3f7a"),
    (-6000.0, "#2e5f9e"),
    (-4000.0, "#3f78b5"),
    (-2000.0, "#5a95c8"),
    (-200.0, "#8ec3e6"),
    (-1.0, "#b5dcf2"),
    (0.0, "#5d9e5a"),
    (200.0, "#8dbb6c"),
    (500.0, "#d8d48c"),
    (1000.0, "#e2c27f"),
    (2000.0, "#bf8f55"),
    (3000.0, "#94693f"),
    (4000.0, "#8c7b6e"),
    (5000.0, "#d9d4cf"),
    (9000.0, "#ffffff"),
)
AZIMUTH = 315.0
LAND_LIGHT = (0.55, 0.45)
SEA_LIGHT = (0.9, 0.1)


def coloured(heights) -> numpy.ndarray:
    values = [value for value, _ in RAMP]
    rgb = [[int(colour[i : i + 2], 16) for i in (1, 3, 5)] for _, colour in RAMP]
    return numpy.stack(
        [numpy.interp(heights, values, [c[k] for c in rgb]) for k in range(3)], -1
    )


def write(path, heights, radius) -> None:
    shade = texture.hillshade(heights - heights.min(), radius, AZIMUTH)
    base, span = (
        numpy.where(heights > 0, land, sea) for land, sea in zip(LAND_LIGHT, SEA_LIGHT)
    )
    rgb = coloured(heights) * (base + span * shade)[..., None]
    alpha = numpy.full(heights.shape + (1,), 255.0)
    write_rgba(path, numpy.clip(numpy.concatenate([rgb, alpha], -1), 0, 255))
