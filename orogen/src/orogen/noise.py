import itertools

import numpy

from orogen.grid import threaded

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

CHUNK = 25_000


PRIMES = (0x9E3779B97F4A7C15, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9)


def mixed(h: numpy.ndarray) -> numpy.ndarray:
    h ^= h >> numpy.uint64(31)
    h *= numpy.uint64(0x94D049BB133111EB)
    return h ^ (h >> numpy.uint64(29))


# Perlin 2002, https://doi.org/10.1145/566654.566636
def perlin(points: numpy.ndarray, seed: int) -> numpy.ndarray:
    salt = numpy.uint64((seed * 0x27D4EB2F165667C5) & 0xFFFFFFFFFFFFFFFF)
    lattice, offset, weight = [], [], []
    for axis, prime in zip(points.T, PRIMES):
        base = numpy.floor(axis)
        f = axis - base
        fade = f * f * f * (f * (f * 6 - 15) + 10)
        whole = base.astype(numpy.int64).view(numpy.uint64) * numpy.uint64(prime)
        lattice.append((whole, whole + numpy.uint64(prime)))
        offset.append((f, f - 1))
        weight.append((1 - fade, fade))
    total = numpy.zeros(len(points))
    for corner in itertools.product((0, 1), repeat=3):
        x, y, z = (side[c] for side, c in zip(lattice, corner))
        slope = mixed(x ^ y ^ z ^ salt) % numpy.uint64(12)
        x, y, z = (side[c] for side, c in zip(weight, corner))
        total += (x * y * z) * sum(
            GRADIENTS[:, axis][slope] * offset[axis][c] for axis, c in enumerate(corner)
        )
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
        threaded(lambda band: fbm(band, seed, **options), points, CHUNK)
    )
    return ((values - values.mean()) / values.std()).reshape(grid.height, grid.width)
