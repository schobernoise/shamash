import math

import numpy

DENSIFY_DEGREES = 1.0
METRES_PER_MYR_PER_MM_PER_YEAR = 1e3
KEYS = ("direction", "speed", "spin")


def unit(lon, lat) -> numpy.ndarray:
    lon, lat = numpy.radians(lon), numpy.radians(lat)
    return numpy.stack(
        [
            numpy.cos(lat) * numpy.cos(lon),
            numpy.cos(lat) * numpy.sin(lon),
            numpy.sin(lat),
        ],
        axis=-1,
    )


def densified(ring) -> numpy.ndarray:
    ring = numpy.asarray(ring, dtype=float)[:, :2]
    out = []
    for start, end in zip(ring[:-1], ring[1:]):
        pieces = max(1, math.ceil(numpy.hypot(*(end - start)) / DENSIFY_DEGREES))
        out.append(start + (end - start) * numpy.arange(pieces)[:, None] / pieces)
    return numpy.concatenate(out + [ring[-1:]])


def shoelace(ring: numpy.ndarray) -> float:
    x, y = ring[:, 0], ring[:, 1]
    return float((x[:-1] * y[1:] - x[1:] * y[:-1]).sum())


def vector_area(ring: numpy.ndarray) -> numpy.ndarray:
    r = unit(ring[:, 0], ring[:, 1])
    return 0.5 * numpy.cross(r[:-1], r[1:]).sum(axis=0)


def centre(polygons) -> numpy.ndarray:
    total = numpy.zeros(3)
    for polygon in polygons:
        for index, ring in enumerate(polygon):
            ring = densified(ring)
            area = vector_area(ring) * math.copysign(1.0, shoelace(ring))
            total += area if index == 0 else -area
    norm = numpy.linalg.norm(total)
    if norm == 0:
        raise ValueError("a plate with no area has no centre")
    return total / norm


def east_north(at: numpy.ndarray) -> tuple:
    east = numpy.cross([0.0, 0.0, 1.0], at)
    if numpy.linalg.norm(east) < 1e-12:
        east = numpy.array([0.0, 1.0, 0.0])
    east /= numpy.linalg.norm(east)
    return east, numpy.cross(at, east)


# Cox & Hart 1986, Plate Tectonics: How It Works, ch. 4: v = omega x r
def attributes(omega, at, radius: float) -> dict:
    velocity = numpy.cross(omega, at) * radius
    east, north = east_north(at)
    speed = float(numpy.linalg.norm(velocity)) / METRES_PER_MYR_PER_MM_PER_YEAR
    direction = math.degrees(math.atan2(velocity @ east, velocity @ north)) % 360.0
    return {
        "direction": direction if speed > 0 else 0.0,
        "speed": speed,
        "spin": math.degrees(float(omega @ at)),
    }


def omega(direction: float, speed: float, spin: float, at, radius: float):
    east, north = east_north(at)
    turn = math.radians(direction)
    heading = math.sin(turn) * east + math.cos(turn) * north
    along = speed * METRES_PER_MYR_PER_MM_PER_YEAR / radius
    return along * numpy.cross(at, heading) + math.radians(spin) * numpy.asarray(at)
