import itertools

import numpy

GRADIENTS = numpy.array(
    [
        [1, 1, 0],
        [-1, 1, 0],
        [1, -1, 0],
        [-1, -1, 0],
        [1, 0, 1],
        [-1, 0, 1],
        [1, 0, -1],
        [-1, 0, -1],
        [0, 1, 1],
        [0, -1, 1],
        [0, 1, -1],
        [0, -1, -1],
    ],
    dtype=float,
)

CHUNK = 500_000


def lattice_hash(corner: numpy.ndarray, seed: int) -> numpy.ndarray:
    c = corner.astype(numpy.int64).view(numpy.uint64)
    salt = numpy.uint64((seed * 0x27D4EB2F165667C5) & 0xFFFFFFFFFFFFFFFF)
    h = (
        c[..., 0] * numpy.uint64(0x9E3779B97F4A7C15)
        ^ c[..., 1] * numpy.uint64(0xC2B2AE3D27D4EB4F)
        ^ c[..., 2] * numpy.uint64(0x165667B19E3779F9)
        ^ salt
    )
    h ^= h >> numpy.uint64(31)
    h *= numpy.uint64(0x94D049BB133111EB)
    return h ^ (h >> numpy.uint64(29))


# Perlin 2002, https://doi.org/10.1145/566654.566636
def perlin(points: numpy.ndarray, seed: int) -> numpy.ndarray:
    base = numpy.floor(points)
    f = points - base
    fade = f * f * f * (f * (f * 6 - 15) + 10)
    total = numpy.zeros(len(points))
    for corner in itertools.product((0, 1), repeat=3):
        offset = numpy.array(corner)
        gradient = GRADIENTS[lattice_hash(base + offset, seed) % numpy.uint64(12)]
        weight = numpy.prod(numpy.where(offset, fade, 1 - fade), axis=1)
        total += weight * numpy.einsum("ij,ij->i", gradient, f - offset)
    return total


def fbm(points, seed, octaves=7, frequency=3.0, ridged=False) -> numpy.ndarray:
    total = numpy.zeros(len(points))
    amplitude, norm = 1.0, 0.0
    for octave in range(octaves):
        n = perlin(points * frequency * 2**octave, seed + octave)
        total += amplitude * ((1 - numpy.abs(n)) ** 2 if ridged else n)
        norm += amplitude
        amplitude *= 0.5
    return total / norm


def on_sphere(grid, seed, **options) -> numpy.ndarray:
    lon, lat = (numpy.radians(axis.ravel()) for axis in grid.centres())
    points = numpy.column_stack(
        [
            numpy.cos(lat) * numpy.cos(lon),
            numpy.cos(lat) * numpy.sin(lon),
            numpy.sin(lat),
        ]
    )
    values = numpy.concatenate(
        [
            fbm(points[start : start + CHUNK], seed, **options)
            for start in range(0, len(points), CHUNK)
        ]
    )
    return ((values - values.mean()) / values.std()).reshape(grid.height, grid.width)
