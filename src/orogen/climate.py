"""A body's climate from its heights and planetary parameters: monthly
temperature, precipitation and surface winds, and from them Köppen-Geiger
classes (koppen.py). A worldbuilding model, fast enough to rerun after every
change of the map, not a GCM.

    temperature    a seasonal energy balance model on the lon/lat grid:
                   C dT/dt = Q (1 - albedo) - e sigma T^4 + div(D grad T),
                   after Budyko 1969 and Sellers 1969 in the two-dimensional,
                   seasonal form of North, Cahalan & Coakley 1981,
                   https://doi.org/10.1029/RG019i001p00091. e is the body's
                   effective emissivity (shamash's greenhouse_effect), so the
                   global mean follows the same balance as the body's own
                   surface temperature; ice and snow brighten the albedo but
                   its global mean is held at the body's Bond albedo.
    circulation    the Hadley cell's width from Held & Hou 1980,
                   https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2,
                   anchored to Earth's 30 deg; cells alternate thermally
                   direct and indirect to the pole, and follow the ITCZ, the
                   warmest latitude of each month and longitude.
    ocean          the mixed layer carried by wind-driven gyres and cooled
                   where coastal upwelling brings deep water up (ocean.py).
    precipitation  wet at the ITCZ and along the storm tracks of the
                   thermally indirect cells, dry where the air descends, more in warm air
                   (Clausius-Clapeyron), less the further the air has come
                   over land and the more it has climbed (a semi-Lagrangian
                   sweep upwind), more on windward slopes.

Every coefficient marked heuristic is a guess calibrated on Earth.
"""

import json
import math
import time
from pathlib import Path

import numpy

from orogen import koppen, ocean
from orogen.grid import Grid

STEFAN_BOLTZMANN = 5.670374419e-8
GAS_CONSTANT = 8.314462618

#: Earth, the anchor of every scaling here.
EARTH_PRESSURE = 101325.0
EARTH_HEAT_CAPACITY = 1004.0
EARTH_MOLAR_MASS = 0.028964
EARTH_ROTATION_RATE = 7.2921e-5
EARTH_RADIUS = 6.371e6
EARTH_HADLEY = 30.0

#: W/m2/K, the heat transport of Earth's atmosphere and ocean as diffusion
#: of dry static energy on the unit sphere (moist transport multiplies it),
#: calibrated on Earth's zonal mean temperatures (heuristic).
EARTH_DIFFUSION = 0.2

#: Moist transport (Hwang & Frierson 2010, https://doi.org/10.1029/2010GL045440):
#: diffusing moist static energy c_p T + L q rather than c_p T multiplies D by
#: 1 + (L / c_p) RH dq_s/dT, with q at this relative humidity over a body with
#: an ocean. Zonal mixing is weaker than meridional by ZONAL_SHARE, or
#: continents could not keep seasons of their own (heuristic).
LATENT_HEAT = 2.5e6
RELATIVE_HUMIDITY = 0.8
ZONAL_SHARE = 0.1

#: Earth's equator-to-pole difference of the model's sea-level temperature
#: over its global mean, the Held & Hou scaling's reference: what gives
#: Earth its 30 deg.
EARTH_GRADIENT = 0.203

#: Outgoing radiation is linearised about the body's equilibrium temperature
#: T0, e sigma T0^4 + B (T - T0), as in Budyko's A + B T, so the global mean
#: is the body's own: B is the blackbody slope 4 e sigma T0^3 times this share
#: on a body with an ocean, where warmer air holds more water vapour, a
#: greenhouse gas (Earth: 0.62 x 3.35 = North et al.'s 2.09 W/m2/K).
WATER_VAPOUR_FEEDBACK = 0.62

#: m and J/m2/K, an ocean mixed layer of 50 m; and the share of the air
#: column's heat capacity that takes part in the seasonal cycle over land
#: (heuristic; Siberia's seasons hardly depend on it).
MIXED_LAYER = 50.0
OCEAN_HEAT_CAPACITY = MIXED_LAYER * 4.18e6
LAND_AIR_SHARE = 0.5

#: Albedo of ice and snow, and the temperatures (deg C) over which ground and
#: sea go from open to frozen (heuristic).
ICE_ALBEDO = 0.6
LAND_ICE = (0.0, -10.0)
SEA_ICE = (-2.0, -12.0)
LOWEST_OPEN_ALBEDO = 0.05

#: The environmental lapse rate as a share of the dry adiabat g / c_p:
#: Earth's 6.5 K/km of 9.8.
LAPSE_SHARE = 0.65

#: The spin-up ends when no cell's orbit mean moves more than this (K).
CONVERGED = 0.05
MAX_ORBITS = 60

#: How far the ITCZ may stray from the equator, as a share of the Hadley
#: cell, and the width (deg of longitude) it is smoothed over.
ITCZ_REACH = 0.65
ITCZ_SMOOTHING = 30.0

#: Surface winds: speed at the middle of a cell (m/s) and the angle they
#: cross the isobars at, towards low pressure (heuristic).
SURFACE_WIND = 6.0
CROSS_ISOBAR = math.radians(30)

#: Precipitation, mm per Earth day: P0 times the belt, moisture and inland
#: factors (heuristic, P0 calibrated on Earth's ~1000 mm a year).
P0 = 3.7
BELT_BASE = 0.12
ITCZ_PEAK = 1.6
ITCZ_WIDTH = 7.0
STORM_PEAK = 1.2
STORM_WIDTH = 0.4
CLAUSIUS_CLAPEYRON = 0.07
MOISTURE_LIMITS = (0.05, 4.0)

#: km over which air loses its moisture over land, its loss per km climbed,
#: and the extra rain per unit of windward slope (heuristic).
INLAND_SCALE = 3000.0
CLIMB_LOSS = 0.4
WINDWARD_GAIN = 30.0
UPWIND_REACH = 5000.0
STEEPEST = 0.05

#: The mixed layer is carried by the wind-driven currents (ocean.py): their
#: transport spread over a wind-driven layer GYRE_DEPTH deep (heuristic).
#: Where the wind drives the surface water offshore, water from below wells
#: up at UPWELLING_RATE times the Ekman transport per mixed layer (heuristic),
#: at the temperature of the sea poleward of DEEP_WATER_LATITUDE, where deep
#: water forms. Departure points are traced in substeps of at most
#: ADVECTION_STEP_CELLS grid cells.
GYRE_DEPTH = 150.0
UPWELLING_RATE = 0.1
DEEP_WATER_LATITUDE = 60.0
ADVECTION_STEP_CELLS = 3.0

#: Wind arrows written every this many degrees.
ARROW_SPACING = 5.0


def build(heights, planet: dict, grid: Grid, out: Path, crs=None) -> dict:
    """The climate of a body written into out; returns the summary.

    heights is any whole-globe lon/lat array of metres (rows north first);
    planet is the mapping shamash-core writes to climate/planet.json."""
    started = time.perf_counter()
    land_share, height = regrid(heights, grid)
    land = land_share >= 0.5 if planet["ocean"] else numpy.ones_like(land_share, bool)
    height = numpy.where(land, height, 0.0)
    lapse = LAPSE_SHARE * planet["gravity"] / planet["heat_capacity"]
    model = spin_up(planet, grid, land, lapse * height)
    surface = model["months"] - lapse * height
    winds, circulation = model["winds"], model["circulation"]
    rain = precipitation(
        model["months"], winds, circulation, land, height, grid, planet
    )
    out.mkdir(parents=True, exist_ok=True)
    write(out, grid, surface, rain, land, winds, model["currents"], planet, crs)
    weights = numpy.cos(numpy.radians(grid.centres()[1]))
    summary = {
        "global_mean_temperature_c": float(
            (surface.mean(axis=0) * weights).sum() / weights.sum() - 273.15
        ),
        "global_mean_precipitation_mm": float(
            (rain.mean(axis=0) * weights).sum() / weights.sum() * 365.25
        ),
        "open_albedo": model["open_albedo"],
        "orbits": model["orbits"],
        "converged": model["converged"],
        "hadley_width": circulation["hadley"],
        "cells_per_hemisphere": len(circulation["edges"]),
        "gyre_transport_sv": round(model["gyre_sv"], 1),
        "fastest_current": round(float(numpy.hypot(*model["currents"]).max()), 2),
        "seconds": round(time.perf_counter() - started, 1),
    }
    (out / "climate.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("wrote", out / "climate.json")
    return summary


def regrid(heights, grid: Grid) -> tuple:
    """(land share, mean height of the land part) of each grid cell, from a
    finer whole-globe array, every fine cell weighted by its area."""
    rows, cols = heights.shape
    lat = 90 - 180 * (numpy.arange(rows) + 0.5) / rows
    row = numpy.minimum(((90 - lat) / grid.resolution).astype(int), grid.height - 1)
    col = numpy.minimum(
        (numpy.arange(cols) * 360 / cols / grid.resolution).astype(int), grid.width - 1
    )
    index = (row[:, None] * grid.width + col[None, :]).ravel()
    weight = numpy.repeat(numpy.cos(numpy.radians(lat)), cols)
    above = heights.ravel() > 0
    size = grid.width * grid.height
    total = numpy.bincount(index, weight, size)
    land = numpy.bincount(index, weight * above, size)
    land_height = numpy.bincount(index, weight * above * heights.ravel(), size)
    all_height = numpy.bincount(index, weight * heights.ravel(), size)
    mean = numpy.where(
        land > 0, land_height / numpy.maximum(land, 1e-12), all_height / total
    )
    return (land / total).reshape(grid.height, -1), mean.reshape(grid.height, -1)


def spin_up(planet: dict, grid: Grid, land, cooling) -> dict:
    """The energy balance model run orbit after orbit to a repeating year:
    {"months": (12, rows, cols) sea-level temperature in K, "open_albedo",
    "orbits", "converged"}. cooling is the lapse-rate drop to the ground (K)
    that decides where it is frozen."""
    steps = len(planet["insolation"])
    dt = planet["year"] / steps
    lat = numpy.radians(grid.centres()[1][:, 0])
    insolation = numpy.array(
        [
            numpy.interp(numpy.degrees(lat), planet["latitudes"], row)
            for row in planet["insolation"]
        ]
    )[:, :, None] * numpy.ones(grid.width)
    capacity = numpy.where(
        land,
        LAND_AIR_SHARE
        * planet["heat_capacity"]
        * planet["pressure"]
        / planet["gravity"],
        OCEAN_HEAT_CAPACITY,
    )
    if not planet["ocean"]:
        capacity = numpy.full(land.shape, capacity.min())
    sea = ~land if planet["ocean"] else numpy.zeros_like(land)
    water_share = numpy.where(
        sea,
        1 - planet["heat_capacity"] * planet["pressure"] / planet["gravity"] / capacity,
        0.0,
    )
    lats = numpy.degrees(lat)[:, None] * numpy.ones(grid.width)
    cell_width = (
        numpy.radians(grid.resolution)
        * planet["radius"]
        * numpy.maximum(numpy.cos(lat)[:, None], 0.05)
    )
    psi, drift, cooling_rate, deep = None, None, numpy.zeros(land.shape), None
    open_water = ocean.open_sea(sea) if sea.any() else sea
    flow = numpy.zeros((2,) + land.shape)
    emissivity, albedo = planet["emissivity"], planet["albedo"]
    weights = numpy.cos(lat)[:, None] * numpy.ones(grid.width)
    mean_q = (insolation.mean(axis=0) * weights).sum() / weights.sum()
    t0 = (mean_q * (1 - albedo) / (emissivity * STEFAN_BOLTZMANN)) ** 0.25
    slope = 4 * emissivity * STEFAN_BOLTZMANN * t0**3
    if planet["ocean"]:
        slope *= WATER_VAPOUR_FEEDBACK
    baseline = emissivity * STEFAN_BOLTZMANN * t0**4
    t = numpy.full(land.shape, t0)
    open_albedo, previous, change = albedo, None, float("inf")
    months = numpy.zeros((12,) + land.shape)
    for orbit in range(1, MAX_ORBITS + 1):
        across, along = diffusion(
            planet, grid, capacity / dt, t if previous is None else previous
        )
        months[:] = 0
        sums = numpy.zeros(3)
        for step in range(steps):
            ice = frozen(t - cooling, land)
            local = open_albedo + (ICE_ALBEDO - open_albedo) * ice
            q = insolation[step]
            t = (capacity / dt * t + q * (1 - local) - baseline + slope * t0) / (
                capacity / dt + slope
            )
            t = across(capacity / dt * t)
            t = along(capacity / dt * t)
            if drift is not None:
                t = drifted(t, sea, water_share, drift, capacity * weights)
                t = upwelled(t, cooling_rate * dt, deep, capacity * weights)
            months[step * 12 // steps] += t / (steps / 12)
            sums += [
                (weights * q).sum(),
                (weights * q * ice).sum(),
                (weights * q * (1 - ice)).sum(),
            ]
        open_albedo = (albedo * sums[0] - ICE_ALBEDO * sums[1]) / max(sums[2], 1e-12)
        if open_albedo < LOWEST_OPEN_ALBEDO:
            print(
                "warning: so much ice that the Bond albedo {:.2f} cannot be held; "
                "open ground and sea at {:.2f}".format(albedo, LOWEST_OPEN_ALBEDO)
            )
            open_albedo = LOWEST_OPEN_ALBEDO
        winds, circulation = circulate(months, planet, grid)
        if sea.any():
            annual = winds.mean(axis=0)
            flow, psi = ocean.currents(annual, sea, grid, planet, psi, open_water)
            drift = interpolator(
                *departure(flow / GYRE_DEPTH, dt, grid, planet["radius"])
            )
            cooling_rate = (
                UPWELLING_RATE
                * ocean.upwelling(annual, sea, grid, planet)
                / (cell_width * MIXED_LAYER)
            )
            polar = sea & (numpy.abs(lats) >= DEEP_WATER_LATITUDE)
            deep = (
                max(float(months.mean(axis=0)[polar].mean()), 271.15)
                if polar.any()
                else t0
            )
        mean = months.mean(axis=0)
        if previous is not None:
            change = float(numpy.abs(mean - previous).max())
            if change < CONVERGED:
                return {
                    "months": months.copy(),
                    "currents": flow / GYRE_DEPTH,
                    "gyre_sv": (
                        float(numpy.abs(psi).max() / 1e6) if psi is not None else 0.0
                    ),
                    "winds": winds,
                    "circulation": circulation,
                    "open_albedo": open_albedo,
                    "orbits": orbit,
                    "converged": True,
                }
        previous = mean
    print(
        "warning: the climate did not settle in {} orbits (last change {:.2f} K)".format(
            MAX_ORBITS, change
        )
    )
    return {
        "months": months.copy(),
        "currents": flow / GYRE_DEPTH,
        "gyre_sv": float(numpy.abs(psi).max() / 1e6) if psi is not None else 0.0,
        "winds": winds,
        "circulation": circulation,
        "open_albedo": open_albedo,
        "orbits": MAX_ORBITS,
        "converged": False,
    }


def departure(velocity, dt, grid: Grid, radius) -> tuple:
    """(lon, lat) each cell centre's air or water was at dt seconds ago,
    traced backwards along a velocity field (2, rows, cols), (east, north) in
    m/s, in substeps of at most ADVECTION_STEP_CELLS cells."""
    lon, lat = grid.centres()
    cell = math.radians(grid.resolution) * radius
    fastest = float(numpy.hypot(*velocity).max())
    substeps = max(1, math.ceil(fastest * dt / (ADVECTION_STEP_CELLS * cell)))
    h = dt / substeps
    x, y = lon.copy(), lat.copy()
    for _ in range(substeps):
        east, north = sample(velocity[0], x, y), sample(velocity[1], x, y)
        x = x - numpy.degrees(
            east * h / (radius * numpy.maximum(numpy.cos(numpy.radians(y)), 0.05))
        )
        y = numpy.clip(y - numpy.degrees(north * h / radius), -89.9, 89.9)
    return x, y


def drifted(t, sea, share, at_departure, weight):
    """t with `share` of each sea cell replaced by the sea's value at its
    departure point (semi-Lagrangian advection, `at_departure` an
    interpolator; land is left out of the interpolation, and a cell whose
    departure point is mostly land keeps its own), then fixed to the heat
    content it had (`conserved`)."""
    wet = at_departure(sea.astype(float))
    carried = at_departure(numpy.where(sea, t, 0.0)) / numpy.maximum(wet, 1e-9)
    moved = numpy.where(sea & (wet > 0.5), t + share * (carried - t), t)
    return conserved(moved, t, weight)


def upwelled(t, fraction, deep, weight):
    """t relaxed by `fraction` (per step) towards the deep water's
    temperature where water wells up, the heat it takes spread back over
    the globe, as the upwelled water warms again elsewhere (`conserved`)."""
    return conserved(t - numpy.minimum(fraction, 1.0) * (t - deep), t, weight)


def conserved(moved, before, weight):
    """moved shifted uniformly so its weighted heat content is before's:
    neither semi-Lagrangian advection nor upwelling conserves it alone (a
    global fixer)."""
    return moved - (weight * (moved - before)).sum() / weight.sum()


def frozen(celsius_offset_k, land) -> numpy.ndarray:
    """Share of each cell under ice or snow, from its temperature in K."""
    c = celsius_offset_k - 273.15
    start, end = numpy.where(land, LAND_ICE[0], SEA_ICE[0]), numpy.where(
        land, LAND_ICE[1], SEA_ICE[1]
    )
    return numpy.clip((start - c) / (start - end), 0.0, 1.0)


def diffusion(planet: dict, grid: Grid, inertia, temperature) -> tuple:
    """Two implicit solvers, across latitude and along longitude, for
    (inertia - div(D grad)) T = rhs: each a tridiagonal system per column or
    row, factored once per orbit (Thomas algorithm), the longitudinal one
    cyclic (Sherman-Morrison). D scales Earth's transport by pressure, heat
    capacity, molar mass and rotation as in Williams & Kasting 1997,
    https://doi.org/10.1006/icar.1997.5759, and grows with the moisture warm
    air carries (`moist`), at the temperature (K) of the last orbit."""
    d = moist(temperature, planet) * (
        EARTH_DIFFUSION
        * planet["pressure"]
        / EARTH_PRESSURE
        * planet["heat_capacity"]
        / EARTH_HEAT_CAPACITY
        * (EARTH_MOLAR_MASS / planet["molar_mass"]) ** 2
        * (EARTH_ROTATION_RATE / planet["rotation_rate"]) ** 2
    )
    step = math.radians(grid.resolution)
    centres = numpy.radians(grid.centres()[1][:, 0])[:, None]
    south_face = numpy.zeros(d.shape)
    south_face[:-1] = (d[:-1] + d[1:]) / 2 * numpy.cos(centres[:-1] - step / 2)
    north_face = numpy.roll(south_face, 1, axis=0)
    north_face[0] = 0.0
    to_north = north_face / (numpy.cos(centres) * step**2)
    to_south = south_face / (numpy.cos(centres) * step**2)
    across = factored(-to_north, inertia + to_north + to_south, -to_south)
    east_face = ZONAL_SHARE * (d + numpy.roll(d, -1, axis=1)) / 2
    east_face /= numpy.cos(centres) ** 2 * step**2
    west_face = numpy.roll(east_face, 1, axis=1)
    along = cyclic(-west_face.T, (inertia + west_face + east_face).T, -east_face.T)
    return across, lambda rhs: along(rhs.T).T


def moist(temperature, planet: dict) -> numpy.ndarray:
    """1 + (L / c_p) RH dq_s/dT of each cell, from the saturation vapour
    pressure by the Magnus formula (Alduchov & Eskridge 1996,
    https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2);
    1 on a body without an ocean."""
    if not planet["ocean"]:
        return numpy.ones(temperature.shape)
    c = temperature - 273.15
    saturation = (
        0.622 * 610.94 * numpy.exp(17.625 * c / (c + 243.04)) / planet["pressure"]
    )
    slope = saturation * 17.625 * 243.04 / (c + 243.04) ** 2
    return 1 + LATENT_HEAT / planet["heat_capacity"] * RELATIVE_HUMIDITY * slope


def factored(lower, diagonal, upper):
    """A solver for tridiagonal systems along axis 0, one per column: the
    Thomas algorithm's forward sweep done once, its substitution per call."""
    n = diagonal.shape[0]
    scaled, pivot = numpy.zeros_like(diagonal), numpy.zeros_like(diagonal)
    pivot[0] = diagonal[0]
    scaled[0] = upper[0] / pivot[0]
    for i in range(1, n):
        pivot[i] = diagonal[i] - lower[i] * scaled[i - 1]
        scaled[i] = upper[i] / pivot[i]

    def solve(rhs):
        x = numpy.empty_like(rhs)
        x[0] = rhs[0] / pivot[0]
        for i in range(1, n):
            x[i] = (rhs[i] - lower[i] * x[i - 1]) / pivot[i]
        for i in range(n - 2, -1, -1):
            x[i] -= scaled[i] * x[i + 1]
        return x

    return solve


def cyclic(lower, diagonal, upper):
    """factored() for cyclic systems (row 0 and n-1 coupled, as longitude
    wraps), by Sherman-Morrison: one ordinary solve plus a correction."""
    gamma = -diagonal[0]
    modified = diagonal.copy()
    modified[0] -= gamma
    modified[-1] -= lower[0] * upper[-1] / gamma
    solve = factored(lower, modified, upper)
    u = numpy.zeros_like(diagonal)
    u[0], u[-1] = gamma, upper[-1]
    z = solve(u)
    factor = 1 + z[0] + lower[0] * z[-1] / gamma

    def solve_cyclic(rhs):
        y = solve(rhs)
        return y - (y[0] + lower[0] * y[-1] / gamma) / factor * z

    return solve_cyclic


def circulate(months, planet: dict, grid: Grid) -> tuple:
    """Surface winds (12, 2, rows, cols), (east, north) in m/s, and
    {"hadley": deg, "edges": each cell's poleward edge in the coordinate
    stretched from the ITCZ (0) to the pole (90), "itcz": (12, cols),
    "storms": per month (latitudes (1, cols), width in deg) of the storm
    tracks, the middle of each thermally indirect cell}."""
    lon, lat = grid.centres()
    annual = months.mean(axis=0).mean(axis=1)
    lats = lat[:, 0]
    tropics = annual[numpy.abs(lats) <= 5].mean()
    poles = annual[numpy.abs(lats) >= 80].mean()
    gradient = (tropics - poles) / annual.mean()
    ratio = (
        gradient
        / planet["molar_mass"]
        / (planet["rotation_rate"] * planet["radius"]) ** 2
    ) / (EARTH_GRADIENT / EARTH_MOLAR_MASS / (EARTH_ROTATION_RATE * EARTH_RADIUS) ** 2)
    hadley = float(min(90.0, EARTH_HADLEY * math.sqrt(max(ratio, 0.0))))
    pairs = max(0, round((90 / hadley - 1) / 2)) if hadley < 90 else 0
    edges = [hadley] + [
        hadley + (90 - hadley) * k / (2 * pairs) for k in range(1, 2 * pairs + 1)
    ]
    itcz = convergence_line(months, lats, hadley, grid)

    winds = numpy.zeros((12, 2) + lat.shape)
    storms = []
    for month in range(12):
        line = itcz[month][None, :]
        north = lat >= line
        reach = numpy.where(north, 90 - line, 90 + line)
        stretched = numpy.abs(lat - line) / reach * 90
        cell = numpy.searchsorted(numpy.array(edges[:-1]), stretched, side="right")
        inner = numpy.concatenate([[0.0], edges[:-1]])[cell]
        outer = numpy.array(edges)[cell]
        shape = numpy.sin(numpy.pi * (stretched - inner) / (outer - inner))
        direct = cell % 2 == 0
        hemisphere = numpy.where(north, 1.0, -1.0)
        north_going = numpy.where(direct, -1.0, 1.0) * hemisphere
        winds[month, 1] = SURFACE_WIND * shape * north_going * math.sin(CROSS_ISOBAR)
        winds[month, 0] = (
            SURFACE_WIND
            * shape
            * numpy.sign(lat)
            * north_going
            * math.cos(CROSS_ISOBAR)
        )
        middles = [(edges[k - 1] + edges[k]) / 2 for k in range(1, len(edges), 2)]
        widths = [edges[k] - edges[k - 1] for k in range(1, len(edges), 2)]
        storms.append(
            [(line + m / 90 * (90 - line), w) for m, w in zip(middles, widths)]
            + [(line - m / 90 * (90 + line), w) for m, w in zip(middles, widths)]
        )
    return winds, {"hadley": hadley, "edges": edges, "itcz": itcz, "storms": storms}


def convergence_line(months, lats, hadley, grid: Grid) -> numpy.ndarray:
    """(12, cols): the ITCZ, the temperature-weighted mean latitude of the
    warmest air within ITCZ_REACH of the Hadley cell, after smoothing the
    temperature over ITCZ_SMOOTHING of longitude."""
    width = max(1, round(ITCZ_SMOOTHING / grid.resolution))
    kernel = numpy.ones(width) / width
    reach = numpy.abs(lats) <= ITCZ_REACH * hadley
    out = numpy.zeros((12, grid.width))
    for month in range(12):
        padded = numpy.concatenate(
            [months[month][:, -width:], months[month], months[month][:, :width]], axis=1
        )
        smooth = numpy.apply_along_axis(
            lambda r: numpy.convolve(r, kernel, "same"), 1, padded
        )[:, width:-width]
        band = smooth[reach]
        weight = numpy.exp((band - band.max(axis=0)) / 2.0)
        out[month] = (weight * lats[reach][:, None]).sum(axis=0) / weight.sum(axis=0)
    return out


def precipitation(
    months, winds, circulation, land, height, grid: Grid, planet
) -> numpy.ndarray:
    """(12, rows, cols) mm per Earth day."""
    lon, lat = grid.centres()
    rain = numpy.zeros(months.shape)
    km = math.radians(grid.resolution) * planet["radius"] / 1000 * 0.75
    sweeps = math.ceil(UPWIND_REACH / km)
    for month in range(12):
        line = circulation["itcz"][month][None, :]
        belt = BELT_BASE + ITCZ_PEAK * numpy.exp(-(((lat - line) / ITCZ_WIDTH) ** 2))
        for track, width in circulation["storms"][month]:
            belt = belt + STORM_PEAK * numpy.exp(
                -(((lat - track) / (STORM_WIDTH * width)) ** 2)
            )
        moisture = numpy.clip(
            numpy.exp(CLAUSIUS_CLAPEYRON * (months[month] - 273.15 - 15)),
            *MOISTURE_LIMITS,
        )
        humidity, windward = carried(
            winds[month], land, height, lon, lat, km, sweeps, planet
        )
        rain[month] = P0 * belt * moisture * humidity * (1 + WINDWARD_GAIN * windward)
    return rain


def carried(wind, land, height, lon, lat, km, sweeps, planet) -> tuple:
    """(humidity 0..1, windward slope) of each cell: air is saturated over
    the sea and loses moisture with every km it travels over land and every
    km it climbs, traced upwind by a semi-Lagrangian sweep."""
    if not planet["ocean"]:
        return numpy.zeros(land.shape), numpy.zeros(land.shape)
    speed = numpy.hypot(*wind) / SURFACE_WIND
    moved = km * speed
    radius_km = planet["radius"] / 1000
    upwind_lon = lon - numpy.degrees(
        wind[0]
        / SURFACE_WIND
        * km
        / (radius_km * numpy.maximum(numpy.cos(numpy.radians(lat)), 0.05))
    )
    upwind_lat = numpy.clip(
        lat - numpy.degrees(wind[1] / SURFACE_WIND * km / radius_km), -89.9, 89.9
    )
    climb = numpy.maximum(0.0, height - sample(height, upwind_lon, upwind_lat)) / 1000
    loss = numpy.exp(-moved / INLAND_SCALE - CLIMB_LOSS * climb)
    humidity = numpy.ones(land.shape)
    for _ in range(sweeps):
        humidity = numpy.where(
            land, sample(humidity, upwind_lon, upwind_lat) * loss, 1.0
        )
    windward = numpy.minimum(climb / numpy.maximum(moved, 1.0), STEEPEST)
    return humidity, windward


def interpolator(lon, lat):
    """sample() at fixed lon/lat points, its indices and weights worked out
    once: a function of the field alone."""
    rows, cols = lon.shape
    x = ((lon + 180) % 360) / 360 * cols - 0.5
    y = numpy.clip((90 - lat) / 180 * rows - 0.5, 0, rows - 1)
    x0, y0 = numpy.floor(x).astype(int), numpy.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    y1 = numpy.minimum(y0 + 1, rows - 1)
    x0, x1 = x0 % cols, (x0 + 1) % cols
    corners = [
        (y0, x0, (1 - fx) * (1 - fy)),
        (y0, x1, fx * (1 - fy)),
        (y1, x0, (1 - fx) * fy),
        (y1, x1, fx * fy),
    ]
    return lambda field: sum(field[i, j] * w for i, j, w in corners)


def sample(field, lon, lat) -> numpy.ndarray:
    """Bilinear values of a whole-globe grid at lon/lat points, wrapping in
    longitude."""
    rows, cols = field.shape
    x = ((lon + 180) % 360) / 360 * cols - 0.5
    y = numpy.clip((90 - lat) / 180 * rows - 0.5, 0, rows - 1)
    x0, y0 = numpy.floor(x).astype(int), numpy.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    y1 = numpy.minimum(y0 + 1, rows - 1)
    x0, x1 = x0 % cols, (x0 + 1) % cols
    top = field[y0, x0] * (1 - fx) + field[y0, x1] * fx
    bottom = field[y1, x0] * (1 - fx) + field[y1, x1] * fx
    return top * (1 - fy) + bottom * fy


def write(out, grid, surface, rain, land, winds, currents, planet, crs) -> None:
    celsius = surface - 273.15
    grid.write(out / "temperature_mean_c.asc", celsius.mean(axis=0), crs)
    grid.write(out / "temperature_warmest_c.asc", celsius.max(axis=0), crs)
    grid.write(out / "temperature_coldest_c.asc", celsius.min(axis=0), crs)
    grid.write(out / "precipitation_mm.asc", rain.mean(axis=0) * 365.25, crs)
    classes = koppen.classify(celsius, rain * 30).astype(float)
    grid.write(out / "koppen.asc", numpy.where(land, classes, numpy.nan), crs)
    (out / "koppen.json").write_text(
        json.dumps(
            [{"code": c, "name": n, "rgb": list(rgb)} for c, n, rgb in koppen.CLASSES],
            indent=1,
        )
        + "\n"
    )
    for name, longitude in (("northern_summer", 90.0), ("northern_winter", 270.0)):
        step = int(
            numpy.argmin(
                numpy.abs(
                    (numpy.array(planet["solar_longitude"]) - longitude + 180) % 360
                    - 180
                )
            )
        )
        month = step * 12 // len(planet["solar_longitude"])
        (out / "winds_{}.geojson".format(name)).write_text(
            json.dumps(arrows(winds[month], grid))
        )
    speeds = numpy.hypot(*currents)
    typical = float(numpy.median(speeds[speeds > 0])) if (speeds > 0).any() else 1.0
    (out / "currents.geojson").write_text(
        json.dumps(arrows(currents, grid, typical, compressed=True))
    )


def arrows(wind, grid: Grid, typical=SURFACE_WIND, compressed=False) -> dict:
    """Arrows of a velocity field (2, rows, cols) every ARROW_SPACING
    degrees, as GeoJSON lines from each point a third of the spacing per
    `typical` m/s downstream, or, compressed, with the square root of that
    length and at most 0.9 of the spacing, so slow flow stays visible beside
    fast; still points are left out."""
    lon, lat = grid.centres()
    every = max(1, round(ARROW_SPACING / grid.resolution))
    features = []
    for i in range(every // 2, grid.height, every):
        for j in range(every // 2, grid.width, every):
            east, north = wind[0, i, j], wind[1, i, j]
            if east == 0 and north == 0:
                continue
            speed = math.hypot(east, north)
            reach = ARROW_SPACING / 3 / typical
            if compressed:
                reach = min(
                    reach * math.sqrt(typical / speed), 0.9 * ARROW_SPACING / speed
                )
            features.append(
                {
                    "type": "Feature",
                    "properties": {"speed": round(float(math.hypot(east, north)), 2)},
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [
                            [float(lon[i, j]), float(lat[i, j])],
                            [
                                float(lon[i, j] + east * reach),
                                float(lat[i, j] + north * reach),
                            ],
                        ],
                    },
                }
            )
    return {"type": "FeatureCollection", "features": features}
