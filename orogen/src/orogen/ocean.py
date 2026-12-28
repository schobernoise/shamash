import math

import numpy

from orogen.grid import Grid

WATER_DENSITY = 1025.0
GAS_CONSTANT = 8.314462618

DRAG = 1.3e-3

BOUNDARY_CELLS = 2.0

ISLAND_CELLS = 30

CURRENT_LATITUDES = 72.0

EKMAN_LATITUDE = 5.0

EARTH_ROTATION_RATE = 7.2921e-5

RELAXATION = 1.6
TOLERANCE = 1e-4
MAX_SWEEPS = 6000


def capped_rotation(planet: dict) -> float:
    rate = planet["rotation_rate"]
    return math.copysign(max(abs(rate), EARTH_ROTATION_RATE), rate)


# Stommel 1948, https://doi.org/10.1029/TR029i002p00202
def currents(wind, sea, grid: Grid, planet: dict, start=None, open_water=None) -> tuple:
    walls = ~(open_sea(sea) if open_water is None else open_water)
    lat = numpy.radians(grid.centres()[1])
    radius = planet["radius"]
    dy = math.radians(grid.resolution) * radius
    dx = numpy.maximum(numpy.cos(lat), 0.05) * dy
    beta = 2 * capped_rotation(planet) * numpy.cos(lat) / radius
    friction = beta * BOUNDARY_CELLS * dx
    forcing = curl(stress(wind, planet), dx, dy) / WATER_DENSITY
    solved = numpy.abs(numpy.degrees(lat)) < CURRENT_LATITUDES
    fixed = walls | ~solved
    psi = numpy.zeros(sea.shape) if start is None else numpy.where(fixed, 0.0, start)
    east_w, west_w = friction / dx**2 + beta / dx, friction / dx**2
    north_w = south_w = friction / dy**2
    centre = 2 * friction / dx**2 + 2 * friction / dy**2 + beta / dx
    rows, cols = numpy.indices(sea.shape)
    colours = [((rows + cols) % 2 == c) & ~fixed for c in (0, 1)]
    for _ in range(MAX_SWEEPS):
        largest = 0.0
        for colour in colours:
            east, west = numpy.roll(psi, -1, axis=1), numpy.roll(psi, 1, axis=1)
            north = numpy.vstack([numpy.zeros((1, psi.shape[1])), psi[:-1]])
            south = numpy.vstack([psi[1:], numpy.zeros((1, psi.shape[1]))])
            target = (
                east_w * east
                + west_w * west
                + north_w * north
                + south_w * south
                - forcing
            ) / centre
            change = RELAXATION * (target - psi)
            psi = numpy.where(colour, psi + change, psi)
            largest = max(largest, float(numpy.abs(change[colour]).max(initial=0.0)))
        if largest < TOLERANCE * max(float(numpy.abs(psi).max()), 1.0):
            break
    north_row = numpy.vstack([psi[:1], psi[:-1]])
    south_row = numpy.vstack([psi[1:], psi[-1:]])
    east_flow = -(north_row - south_row) / (2 * dy)
    north_flow = (numpy.roll(psi, -1, axis=1) - numpy.roll(psi, 1, axis=1)) / (2 * dx)
    flow = numpy.stack([east_flow, north_flow]) * sea
    return flow, psi


def stress(wind, planet: dict) -> numpy.ndarray:
    air = planet["pressure"] * planet["molar_mass"] / (GAS_CONSTANT * 288.0)
    return air * DRAG * numpy.hypot(*wind) * wind


def curl(tau, dx, dy) -> numpy.ndarray:
    d_north_dx = (numpy.roll(tau[1], -1, axis=1) - numpy.roll(tau[1], 1, axis=1)) / (
        2 * dx
    )
    north_row = numpy.vstack([tau[0][:1], tau[0][:-1]])
    south_row = numpy.vstack([tau[0][1:], tau[0][-1:]])
    d_east_dy = (north_row - south_row) / (2 * dy)
    return d_north_dx - d_east_dy


def open_sea(sea) -> numpy.ndarray:
    labels = numpy.where(sea, -1, numpy.arange(sea.size).reshape(sea.shape))
    land = ~sea
    while True:
        neighbours = [
            numpy.roll(labels, 1, axis=1),
            numpy.roll(labels, -1, axis=1),
            numpy.vstack([labels[:1], labels[:-1]]),
            numpy.vstack([labels[1:], labels[-1:]]),
        ]
        smallest = labels.copy()
        for n in neighbours:
            smallest = numpy.where(
                land & (n >= 0), numpy.minimum(smallest, n), smallest
            )
        if (smallest == labels).all():
            break
        labels = smallest
    counts = numpy.bincount(labels[land], minlength=sea.size)
    return sea | (land & (counts[numpy.maximum(labels, 0)] < ISLAND_CELLS))


def upwelling(wind, sea, grid: Grid, planet: dict) -> numpy.ndarray:
    lat = grid.centres()[1]
    f = 2 * capped_rotation(planet) * numpy.sin(numpy.radians(lat))
    tau = stress(wind, planet)
    safe_f = numpy.where(numpy.abs(lat) < EKMAN_LATITUDE, numpy.inf, f)
    ekman = numpy.stack([tau[1], -tau[0]]) / (WATER_DENSITY * safe_f)
    land = (~sea).astype(float)
    away_east = numpy.roll(land, 1, axis=1) - numpy.roll(land, -1, axis=1)
    away_north = numpy.vstack([land[1:], land[-1:]]) - numpy.vstack(
        [land[:1], land[:-1]]
    )
    offshore = ekman[0] * away_east + ekman[1] * away_north
    coastal = sea & ((away_east != 0) | (away_north != 0))
    return numpy.where(coastal, numpy.maximum(offshore, 0.0), 0.0)
