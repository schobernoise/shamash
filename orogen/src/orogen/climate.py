import json
import math
import time
from pathlib import Path

import numpy
import scipy.sparse

from orogen import koppen, ocean
from orogen.grid import Grid
from orogen.ocean import EARTH_ROTATION_RATE

STEFAN_BOLTZMANN = 5.670374419e-8
GAS_CONSTANT = 8.314462618

EARTH_PRESSURE = 101325.0
EARTH_HEAT_CAPACITY = 1004.0
EARTH_MOLAR_MASS = 0.028964
EARTH_RADIUS = 6.371e6
EARTH_HADLEY = 30.0
# Below this width a planet counts as almost equally warm everywhere and gets
# one cell per hemisphere (2026-12-04). Held & Hou give a Jupiter-like fast
# rotator about 4 deg, so banded planets keep their cells; the failures seen
# were 0.008 and 0.08 deg, which would have made hundreds of cells.
MIN_HADLEY = 1.0
UNIFORM_CONTRAST = 5.0

EARTH_DIFFUSION = 0.2
LOCKED_DIFFUSION = 1.5

LATENT_HEAT = 2.5e6
ZONAL_SHARE = 0.1

EARTH_GRADIENT = 0.166

WATER_VAPOUR_FEEDBACK = 0.62

WATER_HEAT_CAPACITY = 4.18e6
LAND_AIR_SHARE = 0.5

ICE_ALBEDO = 0.6
LAND_ICE = (0.0, -10.0)
LOWEST_OPEN_ALBEDO = 0.05
HIGHEST_OPEN_ALBEDO = 0.99

SEA_FREEZING = 271.35
ICE_CONDUCTIVITY = 2.0
ICE_LATENT_HEAT = 3.0e8
OCEAN_UNDER_ICE_FLUX = 4.0
ICE_THINNEST = 0.01
ICE_CLOSING = 1.0

LAPSE_SHARE = 0.65

CONVERGED = 0.005
MAX_ORBITS = 60
LOCKED_MAX_ORBITS = 200
LOCKED_START = 300.0
LONGEST_STEP = 0.3
STEADY_YEAR = 365.25 * 86400
NEWTON_STEPS = 40

ITCZ_SMOOTHING = 30.0

SURFACE_WIND = 6.0
CROSS_ISOBAR = math.radians(30)

BELT_BASE = 0.12
ITCZ_PEAK = 1.6
ITCZ_WIDTH = 7.0
LOCKED_RAIN_WIDTH = 40.0
STORM_PEAK = 1.2
STORM_WIDTH = 0.4
STORM_TAIL = 1.5
CLAUSIUS_CLAPEYRON = 0.07
MOISTURE_LIMITS = (0.05, 4.0)

CLIMB_LOSS = 0.4
WINDWARD_GAIN = 30.0
UPWIND_REACH = 5000.0
STEEPEST = 0.05

GYRE_DEPTH = 150.0
UPWELLING_RATE = 0.1
DEEP_WATER_LATITUDE = 60.0
ADVECTION_STEP_CELLS = 3.0

ARROW_SPACING = 5.0
DOWNSCALE_ROWS = 100

TUNING = {
    "itcz_reach": 1.0,
    "dry_damping": 0.5,
    "rainfall": 3.7,
    "humidity": 0.8,
    "inland_scale": 3000.0,
    "mixed_layer": 50.0,
}


def build(
    heights,
    planet: dict,
    grid: Grid,
    out: Path,
    crs=None,
    settings=None,
    progress=None,
) -> dict:
    started = time.perf_counter()
    settings = {
        key: float((settings or {}).get(key, default))
        for key, default in TUNING.items()
    }
    land_share, height = regrid(heights, grid)
    land = land_share >= 0.5 if planet["ocean"] else numpy.ones_like(land_share, bool)
    height = numpy.where(land, height, 0.0)
    lapse = LAPSE_SHARE * planet["gravity"] / planet["heat_capacity"]
    model = spin_up(planet, grid, land, lapse * height, height, settings, progress)
    surface = model["months"] - lapse * height
    winds, circulation = model["winds"], model["circulation"]
    if "away" in circulation:
        print("the planet always shows its star the same face: a day and a night side")
    elif circulation["gradient"] <= 0:
        print(
            "warning: the poles are as warm as the tropics over a year (gradient {:.3f}); "
            "Hadley cells reach the poles".format(circulation["gradient"])
        )
    elif circulation["uniform"]:
        print(
            "warning: the tropics are only {:.3g} K warmer than the poles over a year; "
            "too little for separate Hadley cells, so one cell reaches each "
            "pole".format(circulation["contrast"])
        )
    rain = precipitation(
        model["months"], circulation, land, height, grid, planet, settings
    )
    out.mkdir(parents=True, exist_ok=True)
    write(out, grid, surface, rain, winds, model["currents"], planet, crs)
    write_months(out / "monthly.npz", surface, rain, height, lapse, planet)
    fine = Grid(180 / heights.shape[0])
    on_land = heights > 0 if planet["ocean"] else numpy.ones(heights.shape, bool)
    classes = downscaled_classes(
        model["months"], rain, numpy.where(on_land, heights, 0.0), on_land, fine, lapse
    )
    fine.write(out / "koppen.asc", numpy.where(on_land, classes, numpy.nan), crs)
    grid.write(
        out / "sea_ice_months.asc",
        numpy.where(land, numpy.nan, (model["ice"] >= 0.5).sum(axis=0)),
        crs,
    )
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
        "change_k": round(model["change"], 4),
        **zonal_cells(circulation),
        "gyre_transport_sv": round(model["gyre_sv"], 1),
        "fastest_current": round(float(numpy.hypot(*model["currents"]).max()), 2),
        "sea_ice": sea_ice_extent(
            model["ice"], model["thickest"], grid, planet["radius"]
        ),
        "seconds": round(time.perf_counter() - started, 1),
        "settings": settings,
    }
    (out / "climate.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("wrote", out / "climate.json")
    return summary


def zonal_cells(circulation) -> dict:
    if "away" in circulation:
        return {}
    return {
        "hadley_width": circulation["hadley"],
        "annual_gradient": round(circulation["gradient"], 3),
        "nearly_uniform": circulation["uniform"],
        "equator_pole_contrast_k": round(circulation["contrast"], 4),
        "cells_per_hemisphere": len(circulation["edges"]),
    }


def sea_ice_extent(ice, thickest, grid: Grid, radius) -> dict:
    area = grid.cell_areas(radius) / 1e12
    lat = grid.centres()[1]
    extent = {}
    for name, side in (("north", lat > 0), ("south", lat < 0)):
        monthly = [float((area * month * side).sum()) for month in ice]
        extent[name] = {
            "most_mkm2": round(max(monthly), 2),
            "least_mkm2": round(min(monthly), 2),
        }
    return dict(extent, thickest_m=round(float(thickest.max()), 2))


def regrid(heights, grid: Grid) -> tuple:
    rows, cols = heights.shape
    if rows < grid.height:
        return sampled(heights, grid)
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


def sampled(heights, grid: Grid) -> tuple:
    rows, cols = heights.shape
    lon, lat = grid.centres()
    row = numpy.minimum(((90 - lat) / 180 * rows).astype(int), rows - 1)
    col = numpy.minimum(((lon + 180) / 360 * cols).astype(int), cols - 1)
    picked = heights[row, col]
    return (picked > 0).astype(float), picked


# Budyko 1969, Sellers 1969; seasonal and two-dimensional as in North,
# Cahalan & Coakley 1981, https://doi.org/10.1029/RG019i001p00091
def spin_up(
    planet: dict, grid: Grid, land, cooling, height, settings: dict, progress=None
) -> dict:
    steps = len(planet["insolation"])
    locked = "subsolar" in planet
    year_step = planet["year"] / steps
    dt = max(year_step, STEADY_YEAR / steps) if locked else year_step
    most_orbits = LOCKED_MAX_ORBITS if locked else MAX_ORBITS
    lat = numpy.radians(grid.centres()[1][:, 0])
    insolation = numpy.array(
        [
            numpy.interp(numpy.degrees(lat), planet["latitudes"], row)
            for row in planet["insolation"]
        ]
    )[:, :, None] * numpy.ones(grid.width)
    if locked:
        insolation = numpy.array(
            [
                flux * numpy.maximum(facing(grid, *place), 0.0)
                for *place, flux in planet["subsolar"]
            ]
        )
    capacity = numpy.where(
        land,
        LAND_AIR_SHARE
        * planet["heat_capacity"]
        * planet["pressure"]
        / planet["gravity"],
        settings["mixed_layer"] * WATER_HEAT_CAPACITY,
    )
    if not planet["ocean"]:
        capacity = numpy.full(land.shape, capacity.min())
    if locked:
        dt = max(year_step, min(dt, LONGEST_STEP * capacity.min()))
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
    lon, latitudes = grid.centres()
    km = math.radians(grid.resolution) * planet["radius"] / 1000 * 0.75
    sweeps = math.ceil(UPWIND_REACH / km)
    wetness = numpy.ones(land.shape)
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
    t = numpy.full(land.shape, max(LOCKED_START, t0) if locked else t0)
    open_capacity, air_capacity = capacity, capacity.min()
    enthalpy = numpy.where(sea, open_capacity * (t - SEA_FREEZING), 0.0)
    open_albedo, previous, change = albedo, None, float("inf")
    months = numpy.zeros((12,) + land.shape)
    ice_months = numpy.zeros((12,) + land.shape)
    for orbit in range(1, most_orbits + 1):
        if psi is not None:
            drift = interpolator(
                *departure(flow / GYRE_DEPTH, dt, grid, planet["radius"])
            )
        damping = damped(slope, wetness, weights, settings["dry_damping"])
        forcing = damping * t0 - baseline + imbalance(damping, previous, t0, weights)
        mixing = t if previous is None else previous
        months[:] = 0
        ice_months[:] = 0
        thickest = numpy.zeros(land.shape)
        sums = numpy.zeros(3)
        factored_for = None
        for step in range(steps):
            covered = sea & (enthalpy < 0)
            if factored_for is None or step * 12 // steps != (step - 1) * 12 // steps:
                capacity = open_capacity + (air_capacity - open_capacity) * ice_cover(
                    enthalpy, sea
                )
                if factored_for is None or (capacity != factored_for).any():
                    across, along = diffusion(
                        planet, grid, capacity / dt, mixing, settings["humidity"]
                    )
                    inertia = capacity / dt + damping
                    factored_for = capacity
            ice = numpy.where(land, frozen(t - cooling), ice_cover(enthalpy, sea))
            local = open_albedo + (ICE_ALBEDO - open_albedo) * ice
            q = insolation[step]
            before = t
            gained = factored_for / dt * t + q * (1 - local)
            if planet["ocean"]:
                t = (gained + forcing) / inertia
            else:
                t = radiated(t, factored_for / dt, gained, emissivity)
            t = across(factored_for / dt * t)
            t = along(factored_for / dt * t)
            if drift is not None:
                open_sea = sea & ~covered
                t = drifted(t, open_sea, water_share, drift, factored_for * weights)
                t = upwelled(
                    t, cooling_rate * dt * open_sea, deep, factored_for * weights
                )
            if sea.any():
                t, enthalpy = sea_ice(
                    before, t, enthalpy, covered, sea, factored_for, open_capacity, dt
                )
                thickest = numpy.maximum(thickest, -enthalpy / ICE_LATENT_HEAT)
            months[step * 12 // steps] += t / (steps / 12)
            ice_months[step * 12 // steps] += covered / (steps / 12)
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
        open_albedo = min(open_albedo, HIGHEST_OPEN_ALBEDO)
        if not numpy.isfinite(months).all():
            raise ValueError("the climate is not finite after orbit {}".format(orbit))
        winds, circulation = circulate(months, planet, grid, settings["itcz_reach"])
        if planet["ocean"]:
            wetness = numpy.where(
                land,
                carried(
                    winds.mean(axis=0),
                    land,
                    height,
                    lon,
                    latitudes,
                    km,
                    sweeps,
                    planet,
                    settings["inland_scale"],
                    wetness,
                )[0],
                1.0,
            )
        if sea.any():
            annual = winds.mean(axis=0)
            flow, psi = ocean.currents(annual, sea, grid, planet, psi, open_water)
            cooling_rate = (
                UPWELLING_RATE
                * ocean.upwelling(annual, sea, grid, planet)
                / (cell_width * settings["mixed_layer"])
            )
            polar = sea & (numpy.abs(lats) >= DEEP_WATER_LATITUDE)
            deep = (
                max(float(months.mean(axis=0)[polar].mean()), 271.15)
                if polar.any()
                else t0
            )
        mean = months.mean(axis=0)
        if progress:
            progress(orbit, most_orbits)
        if previous is not None:
            change = float((numpy.abs(mean - previous) * weights).sum() / weights.sum())
            if change < CONVERGED and dt > year_step:
                dt = year_step
            elif change < CONVERGED:
                return {
                    "months": months.copy(),
                    "currents": flow / GYRE_DEPTH,
                    "gyre_sv": (
                        float(numpy.abs(psi).max() / 1e6) if psi is not None else 0.0
                    ),
                    "winds": winds,
                    "circulation": circulation,
                    "open_albedo": open_albedo,
                    "ice": ice_months.copy(),
                    "thickest": thickest,
                    "orbits": orbit,
                    "converged": True,
                    "change": change,
                }
        previous = mean
    print(
        "warning: the climate did not settle in {} orbits (mean change {:.4f} K)".format(
            most_orbits, change
        )
    )
    return {
        "months": months.copy(),
        "currents": flow / GYRE_DEPTH,
        "gyre_sv": float(numpy.abs(psi).max() / 1e6) if psi is not None else 0.0,
        "winds": winds,
        "circulation": circulation,
        "open_albedo": open_albedo,
        "ice": ice_months.copy(),
        "thickest": thickest,
        "orbits": most_orbits,
        "converged": False,
        "change": change,
    }


def radiated(t, inertia, gained, emissivity) -> numpy.ndarray:
    for _ in range(NEWTON_STEPS):
        before, slope = t, 4 * emissivity * STEFAN_BOLTZMANN * t**3
        t = (gained + 0.75 * slope * t) / (inertia + slope)
        if numpy.abs(t - before).max() < CONVERGED:
            break
    return t


def facing(grid: Grid, star_lat, star_lon) -> numpy.ndarray:
    lon, lat = (numpy.radians(v) for v in grid.centres())
    star_lat, star_lon = math.radians(star_lat), math.radians(star_lon)
    return numpy.sin(lat) * math.sin(star_lat) + numpy.cos(lat) * math.cos(
        star_lat
    ) * numpy.cos(lon - star_lon)


def mean_star_point(subsolar) -> tuple:
    lat, lon = numpy.radians(numpy.array(subsolar)[:, :2]).T
    x, y, z = (
        float(v.mean())
        for v in (
            numpy.cos(lat) * numpy.cos(lon),
            numpy.cos(lat) * numpy.sin(lon),
            numpy.sin(lat),
        )
    )
    return math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))


def departure(velocity, dt, grid: Grid, radius) -> tuple:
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
    wet = at_departure(sea.astype(float))
    carried = at_departure(numpy.where(sea, t, 0.0)) / numpy.maximum(wet, 1e-9)
    moved = numpy.where(sea & (wet > 0.5), t + share * (carried - t), t)
    return conserved(moved, t, weight)


def upwelled(t, fraction, deep, weight):
    return conserved(t - numpy.minimum(fraction, 1.0) * (t - deep), t, weight)


def conserved(moved, before, weight):
    return moved - (weight * (moved - before)).sum() / weight.sum()


def frozen(celsius_offset_k) -> numpy.ndarray:
    c = celsius_offset_k - 273.15
    return numpy.clip((LAND_ICE[0] - c) / (LAND_ICE[0] - LAND_ICE[1]), 0.0, 1.0)


# Hibler 1979, https://doi.org/10.1175/1520-0485(1979)009%3C0815:ADTSIM%3E2.0.CO;2:
# open water closes as ice grows towards a demarcation thickness h0 (0.5 m in
# his Arctic runs, 1.0 m in Hibler & Walsh's Weddell Sea; both read from papers
# citing it, the original unread). Blending heat capacity and albedo by that
# share is ours.
def ice_cover(enthalpy, sea) -> numpy.ndarray:
    return sea * numpy.clip(-enthalpy / (ICE_LATENT_HEAT * ICE_CLOSING), 0.0, 1.0)


# Wagner & Eisenman 2015, https://doi.org/10.1175/JCLI-D-14-00654.1, after
# their sea_ice_EBM_WE15.py: sea ice is the sign of one enthalpy per cell
# (open water above SEA_FREEZING, ice of thickness -E / ICE_LATENT_HEAT below
# it), conducting heat up from the water at ICE_CONDUCTIVITY / thickness and
# melted from below by OCEAN_UNDER_ICE_FLUX.
def sea_ice(before, t, enthalpy, covered, sea, capacity, water, dt) -> tuple:
    gained = numpy.where(sea & ~covered, enthalpy + capacity * (t - before), enthalpy)
    open_water = sea & ~covered
    t = numpy.where(
        open_water & (gained >= 0) & (capacity != water),
        SEA_FREEZING + gained / water,
        t,
    )
    t = numpy.where(open_water & (gained < 0), SEA_FREEZING, t)
    thickness = numpy.maximum(-enthalpy / ICE_LATENT_HEAT, ICE_THINNEST)
    rate = ICE_CONDUCTIVITY / thickness * dt / capacity
    warmed = (t + rate * SEA_FREEZING) / (1 + rate)
    iced = (
        enthalpy
        - capacity * (warmed - t)
        + capacity * numpy.maximum(warmed - SEA_FREEZING, 0.0)
        + OCEAN_UNDER_ICE_FLUX * dt
    )
    enthalpy = numpy.where(covered, iced, gained)
    t = numpy.where(covered, numpy.minimum(warmed, SEA_FREEZING), t)
    thawed = covered & (enthalpy >= 0)
    return numpy.where(thawed, SEA_FREEZING + enthalpy / water, t), enthalpy


# Williams & Kasting 1997, https://doi.org/10.1006/icar.1997.5759; no more
# transport below Earth's rotation rate: Kaspi & Showman 2015, section 3.1,
# https://arxiv.org/abs/1407.6349
# LOCKED_DIFFUSION fitted to TRAPPIST-1 e in Haqq-Misra 2026,
# https://doi.org/10.33232/001c.165290
def diffusion(planet: dict, grid: Grid, inertia, temperature, humidity) -> tuple:
    locked = "subsolar" in planet
    d = moist(temperature, planet, humidity) * (
        (LOCKED_DIFFUSION if locked else EARTH_DIFFUSION)
        * planet["pressure"]
        / EARTH_PRESSURE
        * planet["heat_capacity"]
        / EARTH_HEAT_CAPACITY
        * (EARTH_MOLAR_MASS / planet["molar_mass"]) ** 2
        * (1 if locked else EARTH_ROTATION_RATE / ocean.capped_rotation(planet)) ** 2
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
    east_face = (1 if locked else ZONAL_SHARE) * (d + numpy.roll(d, -1, axis=1)) / 2
    east_face /= numpy.cos(centres) ** 2 * step**2
    west_face = numpy.roll(east_face, 1, axis=1)
    along = cyclic(-west_face.T, (inertia + west_face + east_face).T, -east_face.T)
    return across, lambda rhs: along(rhs.T).T


def imbalance(damping, temperature, t0, weights) -> float:
    if temperature is None:
        return 0.0
    mean_damping = (damping * weights).sum() / weights.sum()
    anomaly = (damping - mean_damping) * (temperature - t0)
    return float((anomaly * weights).sum() / weights.sum())


def damped(slope, wetness, weights, dry_damping) -> numpy.ndarray:
    share = dry_damping + (1 - dry_damping) * wetness
    return slope * share / ((share * weights).sum() / weights.sum())


# Hwang & Frierson 2010, https://doi.org/10.1029/2010GL045440; Magnus formula
# after Alduchov & Eskridge 1996,
# https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2
def moist(temperature, planet: dict, humidity) -> numpy.ndarray:
    if not planet["ocean"]:
        return numpy.ones(temperature.shape)
    c = temperature - 273.15
    saturation = (
        0.622 * 610.94 * numpy.exp(17.625 * c / (c + 243.04)) / planet["pressure"]
    )
    slope = saturation * 17.625 * 243.04 / (c + 243.04) ** 2
    return 1 + LATENT_HEAT / planet["heat_capacity"] * humidity * slope


def factored(lower, diagonal, upper):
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


def towards_star(planet: dict, grid: Grid) -> tuple:
    lon, lat = (numpy.radians(v) for v in grid.centres())
    star = mean_star_point(planet["subsolar"])
    star_lat, star_lon = (math.radians(v) for v in star)
    east = math.cos(star_lat) * numpy.sin(star_lon - lon)
    north = math.sin(star_lat) * numpy.cos(lat) - math.cos(star_lat) * numpy.sin(
        lat
    ) * numpy.cos(star_lon - lon)
    winds = numpy.repeat(SURFACE_WIND * numpy.stack([east, north])[None], 12, axis=0)
    away = numpy.degrees(numpy.arccos(numpy.clip(facing(grid, *star), -1, 1)))
    return winds, {"away": away, "inflow": winds}


# Held & Hou 1980,
# https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2
def circulate(months, planet: dict, grid: Grid, itcz_reach) -> tuple:
    if "subsolar" in planet:
        return towards_star(planet, grid)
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
    # Ferreira et al. 2014, Climate at high-obliquity, Icarus 243, https://doi.org/10.1016/j.icarus.2014.09.015 (DOI checked, text unverified)
    hadley = (
        90.0 if gradient <= 0 else float(min(90.0, EARTH_HADLEY * math.sqrt(ratio)))
    )
    # Almost equally warm everywhere (e.g. a thick hot atmosphere): one cell per
    # hemisphere reaching the pole, as for a gradient at or below zero. Clamping
    # instead would split each hemisphere into hundreds of thin cells (Fabian,
    # 2026-12-04).
    uniform = gradient > 0 and (
        hadley < MIN_HADLEY
        or tropics - poles < UNIFORM_CONTRAST
        or not (numpy.abs(lats) <= itcz_reach * hadley).any()
    )
    if uniform:
        hadley = 90.0
    if not (numpy.abs(lats) <= itcz_reach * hadley).any():
        raise ValueError(
            "no latitude lies within itcz_reach {} x the Hadley cell of {:.3g} deg, "
            "half a {} deg grid cell being the nearest; the equator is {:.3g} K "
            "warmer than the poles".format(
                itcz_reach, hadley, grid.resolution, tropics - poles
            )
        )
    pairs = max(0, round((90 / hadley - 1) / 2)) if hadley < 90 else 0
    edges = [hadley] + [
        hadley + (90 - hadley) * k / (2 * pairs) for k in range(1, 2 * pairs + 1)
    ]
    itcz = convergence_line(months, lats, hadley, grid, itcz_reach)

    winds = numpy.zeros((12, 2) + lat.shape)
    inflow = numpy.zeros(winds.shape)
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
        inflow[month, 0] = winds[month, 0]
        inflow[month, 1] = winds[month, 1] * numpy.where(direct & (cell > 0), -1, 1)
        middles = [(edges[k - 1] + edges[k]) / 2 for k in range(1, len(edges), 2)]
        widths = [edges[k] - edges[k - 1] for k in range(1, len(edges), 2)]
        tails = [STORM_WIDTH] * (len(widths) - 1) + [STORM_TAIL]
        storms.append(
            [
                (line + side * m / 90 * (90 - side * line), side, w, tail)
                for side in (1, -1)
                for m, w, tail in zip(middles, widths, tails)
            ]
        )
    return winds, {
        "hadley": hadley,
        "edges": edges,
        "itcz": itcz,
        "storms": storms,
        "inflow": inflow,
        "gradient": float(gradient),
        "uniform": bool(uniform),
        "contrast": float(tropics - poles),
    }


def convergence_line(months, lats, hadley, grid: Grid, itcz_reach) -> numpy.ndarray:
    width = max(1, round(ITCZ_SMOOTHING / grid.resolution))
    kernel = numpy.ones(width) / width
    reach = numpy.abs(lats) <= itcz_reach * hadley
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


def rain_belt(circulation, month, lat) -> numpy.ndarray:
    if "away" in circulation:
        distance = circulation["away"] / LOCKED_RAIN_WIDTH
        return BELT_BASE + ITCZ_PEAK * numpy.exp(-(distance**2))
    line = circulation["itcz"][month][None, :]
    belt = BELT_BASE + ITCZ_PEAK * numpy.exp(-(((lat - line) / ITCZ_WIDTH) ** 2))
    for track, side, width, tail in circulation["storms"][month]:
        reach = numpy.where(side * (lat - track) > 0, tail, STORM_WIDTH) * width
        belt = belt + STORM_PEAK * numpy.exp(-(((lat - track) / reach) ** 2))
    return belt


def precipitation(
    months, circulation, land, height, grid: Grid, planet, settings: dict
) -> numpy.ndarray:
    lon, lat = grid.centres()
    rain = numpy.zeros(months.shape)
    km = math.radians(grid.resolution) * planet["radius"] / 1000 * 0.75
    sweeps = math.ceil(UPWIND_REACH / km)
    for month in range(12):
        belt = rain_belt(circulation, month, lat)
        moisture = numpy.clip(
            numpy.exp(CLAUSIUS_CLAPEYRON * (months[month] - 273.15 - 15)),
            *MOISTURE_LIMITS,
        )
        humidity, windward = carried(
            circulation["inflow"][month],
            land,
            height,
            lon,
            lat,
            km,
            sweeps,
            planet,
            settings["inland_scale"],
        )
        rain[month] = (
            settings["rainfall"]
            * belt
            * moisture
            * humidity
            * (1 + WINDWARD_GAIN * windward)
        )
    return rain


def carried(
    wind, land, height, lon, lat, km, sweeps, planet, inland_scale, carrying=None
) -> tuple:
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
    upwind = interpolator(upwind_lon, upwind_lat)
    climb = numpy.maximum(0.0, height - upwind(height)) / 1000
    loss = numpy.exp(-moved / inland_scale - CLIMB_LOSS * climb)
    humidity = numpy.ones(land.shape) if carrying is None else carrying
    for _ in range(sweeps):
        humidity = numpy.where(land, upwind(humidity) * loss, 1.0)
    windward = numpy.minimum(climb / numpy.maximum(moved, 1.0), STEEPEST)
    return humidity, windward


def interpolator(lon, lat):
    rows, cols = lon.shape
    x = ((lon + 180) % 360) / 360 * cols - 0.5
    y = numpy.clip((90 - lat) / 180 * rows - 0.5, 0, rows - 1)
    x0, y0 = numpy.floor(x).astype(int), numpy.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    y1 = numpy.minimum(y0 + 1, rows - 1)
    x0, x1 = x0 % cols, (x0 + 1) % cols
    corners = numpy.stack(
        [y0 * cols + x0, y0 * cols + x1, y1 * cols + x0, y1 * cols + x1], axis=-1
    )
    shares = numpy.stack(
        [(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy], axis=-1
    )
    gather = scipy.sparse.csr_array(
        (shares.ravel(), corners.ravel(), numpy.arange(0, corners.size + 1, 4)),
        shape=(lon.size, rows * cols),
    )
    return lambda field: (gather @ field.ravel()).reshape(lon.shape)


def sample(field, lon, lat) -> numpy.ndarray:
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


def write(out, grid, surface, rain, winds, currents, planet, crs) -> None:
    celsius = surface - 273.15
    grid.write(out / "temperature_mean_c.asc", celsius.mean(axis=0), crs)
    grid.write(out / "temperature_warmest_c.asc", celsius.max(axis=0), crs)
    grid.write(out / "temperature_coldest_c.asc", celsius.min(axis=0), crs)
    grid.write(out / "precipitation_mm.asc", rain.mean(axis=0) * 365.25, crs)
    (out / "koppen.json").write_text(
        json.dumps(
            [
                {
                    "code": c,
                    "name": n,
                    "description": koppen.DESCRIPTIONS[n],
                    "rgb": list(rgb),
                }
                for c, n, rgb in koppen.CLASSES
            ],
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


def write_months(path: Path, surface, rain, height, lapse, planet) -> None:
    longitudes = numpy.array(planet["solar_longitude"])
    numpy.savez_compressed(
        path,
        temperature_c=numpy.round(surface - 273.15, 2).astype(numpy.float32),
        precipitation_mm_day=numpy.round(rain, 3).astype(numpy.float32),
        height_m=numpy.round(height).astype(numpy.float32),
        lapse_k_m=lapse,
        solar_longitude=longitudes[len(longitudes) // 24 :: len(longitudes) // 12],
        year_s=planet["year"],
    )
    print("wrote", path)


def months_at(path: Path, lon: float, lat: float, height: float) -> dict:
    with numpy.load(path) as months:
        lapse = float(months["lapse_k_m"])
        sea_level = months["temperature_c"] + lapse * months["height_m"]
        rain = months["precipitation_mm_day"]
        longitudes = months["solar_longitude"].tolist()
    celsius = numpy.array([sample(month, lon, lat) for month in sea_level])
    celsius = celsius - lapse * height
    daily = numpy.array([sample(month, lon, lat) for month in rain])
    code = int(koppen.classify(celsius[:, None], daily[:, None] * 30)[0])
    name = next(name for number, name, _ in koppen.CLASSES if number == code)
    return {
        "temperature_c": celsius.tolist(),
        "precipitation_mm": (daily * 365.25 / 12).tolist(),
        "solar_longitude": longitudes,
        "koppen": {"name": name, "description": koppen.DESCRIPTIONS[name]},
    }


def downscaled_classes(
    sea_level, rain, heights, on_land, fine: Grid, lapse
) -> numpy.ndarray:
    lon, lat = fine.centres()
    classes = numpy.zeros(heights.shape)
    for top in range(0, fine.height, DOWNSCALE_ROWS):
        rows = slice(top, top + DOWNSCALE_ROWS)
        cells = on_land[rows]
        if not cells.any():
            continue
        at = lon[rows][cells], lat[rows][cells]
        celsius = numpy.stack([sample(month, *at) for month in sea_level])
        celsius = celsius - lapse * heights[rows][cells] - 273.15
        wet = numpy.stack([sample(month, *at) for month in rain]) * 30
        classes[rows][cells] = koppen.classify(celsius, wet)
    return classes


def arrows(wind, grid: Grid, typical=SURFACE_WIND, compressed=False) -> dict:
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
