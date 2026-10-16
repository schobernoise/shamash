"""Wind-driven ocean currents and coastal upwelling, from a body's surface
winds, its sea and its rotation.

The wind's torque on the sea drives one gyre per basin between the trades
and the westerlies, and because the Coriolis parameter grows with latitude
(the beta effect) each gyre's return flow is squeezed against the western
side of its basin: the Gulf Stream and the Kuroshio. Both follow from the
Stommel model of the wind-driven circulation, Stommel 1948,
https://doi.org/10.1029/TR029i002p00202, which is solved here for the
transport streamfunction psi over the sea:

    r laplacian(psi) + beta d(psi)/dx = curl(tau) / rho_water

with psi = 0 on land, tau the wind stress by bulk drag and r the bottom
friction, set so the western boundary layer r / beta is BOUNDARY_CELLS grid
cells wide, as the grid must resolve it. Along a coast where the wind
drives the surface water offshore (Ekman transport, tau x k / (rho f)), cold
water wells up from below: the Humboldt, Benguela and California coasts.

Known limits: no Antarctic Circumpolar Current (psi = 0 on both sides of a
passage lets nothing through), no equatorial cold tongue (Ekman transport
is singular at the equator), no thermohaline overturning, and the plane is
the lon/lat grid with the sphere's metric terms left out.
"""

import math

import numpy

from orogen.grid import Grid

WATER_DENSITY = 1025.0
GAS_CONSTANT = 8.314462618

#: Bulk drag coefficient of wind on the sea surface.
DRAG = 1.3e-3

#: Width of the western boundary current in grid cells.
BOUNDARY_CELLS = 2.0

#: Land patches of fewer cells than this count as sea for the currents, or
#: every islet would be a wall the gyres must go around.
ISLAND_CELLS = 30

#: Currents are solved within this latitude; beyond it the meridians
#: converge too fast for the plane approximation.
CURRENT_LATITUDES = 72.0

#: No Ekman upwelling this close to the equator, where f vanishes.
EKMAN_LATITUDE = 5.0

#: Over-relaxation factor and convergence of the SOR solve.
RELAXATION = 1.6
TOLERANCE = 1e-4
MAX_SWEEPS = 6000


def currents(wind, sea, grid: Grid, planet: dict, start=None, open_water=None) -> tuple:
    """((east, north) transport per unit width in m2/s, (2, rows, cols); the
    streamfunction psi in m3/s, rows x cols). wind is the annual mean
    surface wind (2, rows, cols) in m/s; start a previous psi to begin
    from; open_water open_sea(sea), when already worked out."""
    walls = ~(open_sea(sea) if open_water is None else open_water)
    lat = numpy.radians(grid.centres()[1])
    radius = planet["radius"]
    dy = math.radians(grid.resolution) * radius
    dx = numpy.maximum(numpy.cos(lat), 0.05) * dy
    beta = 2 * planet["rotation_rate"] * numpy.cos(lat) / radius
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
    """Wind stress (2, rows, cols) in N/m2, by bulk drag on air of the body's
    surface pressure at 288 K."""
    air = planet["pressure"] * planet["molar_mass"] / (GAS_CONSTANT * 288.0)
    return air * DRAG * numpy.hypot(*wind) * wind


def curl(tau, dx, dy) -> numpy.ndarray:
    """d(tau_north)/dx - d(tau_east)/dy, centred, rows north first."""
    d_north_dx = (numpy.roll(tau[1], -1, axis=1) - numpy.roll(tau[1], 1, axis=1)) / (
        2 * dx
    )
    north_row = numpy.vstack([tau[0][:1], tau[0][:-1]])
    south_row = numpy.vstack([tau[0][1:], tau[0][-1:]])
    d_east_dy = (north_row - south_row) / (2 * dy)
    return d_north_dx - d_east_dy


def open_sea(sea) -> numpy.ndarray:
    """The sea with land patches under ISLAND_CELLS cells counted as sea."""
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
    """Offshore Ekman transport (m2/s) of every coastal sea cell, where the
    wind drives the surface water away from the coast; 0 elsewhere."""
    lat = grid.centres()[1]
    f = 2 * planet["rotation_rate"] * numpy.sin(numpy.radians(lat))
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
