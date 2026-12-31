import json
import math
import time
from pathlib import Path

import numpy

from orogen import (
    climate,
    depressions,
    drainage,
    hydrology,
    lakes,
    rain,
    relief,
    runoff,
)
from orogen.grid import Grid, great_circle, read_asc

FLUVIAL_ERODIBILITY = 1e-7
AREA_EXPONENT = 0.5
GLACIER_BAND = 500.0
HILLSLOPE_DIFFUSIVITY = 25.0
ITERATIONS = 3
LOWEST_LAND = 0.5
DESERT_DRYNESS = {"BWh": 1.0, "BWk": 1.0, "BSh": 0.5, "BSk": 0.5}
SECONDS_PER_YEAR = 365.25 * 86400


def receiver_distance(receiver: numpy.ndarray, grid: Grid, radius: float):
    lon, lat = (axis.ravel() for axis in grid.centres())
    cells = numpy.flatnonzero(receiver != numpy.arange(receiver.size))
    to = receiver[cells]
    length = numpy.zeros(receiver.size)
    length[cells] = 1000 * great_circle(lon[cells], lat[cells], lon[to], lat[to], radius / 1000)
    return length


# Erosion and deposition after Yuan et al. 2019,
# https://doi.org/10.1029/2018JF004867 (building on Davy & Lague 2009,
# https://doi.org/10.1029/2008JF001146): dh/dt = -K (pA)^m S + G Qs / (pA),
# Qs the net erosion upstream, solved implicitly receiver-first as Braun &
# Willett 2013, https://doi.org/10.1016/j.geomorph.2012.10.008, with Qs from
# the previous of ITERATIONS Gauss-Seidel passes. Glacial erosion after
# Hergarten 2021, https://doi.org/10.5194/esurf-9-937-2021: the same law on
# the ice flux, meltwater eroding the rest of the discharge.
# Linear hillslope diffusion, dz/dt = D laplacian(z) on the sphere, implicit
# in latitude and then longitude (cyclic), with the climate model's
# tridiagonal solvers; the sea is held at sea level, the base level.
def hillslope(
    z: numpy.ndarray, sea: numpy.ndarray, grid: Grid, radius: float, dt: float
):
    step = math.radians(grid.resolution)
    lat = numpy.radians(grid.centres()[1][:, :1])
    kappa = HILLSLOPE_DIFFUSIVITY * dt / radius**2
    south_face = numpy.zeros(lat.shape)
    south_face[:-1] = numpy.cos(lat[:-1] - step / 2)
    north_face = numpy.roll(south_face, 1, axis=0)
    north_face[0] = 0.0
    to_north = kappa * north_face / (numpy.cos(lat) * step**2)
    to_south = kappa * south_face / (numpy.cos(lat) * step**2)
    shape = z.shape
    across = climate.factored(
        numpy.broadcast_to(-to_north, shape),
        numpy.broadcast_to(1 + to_north + to_south, shape),
        numpy.broadcast_to(-to_south, shape),
    )
    sideways = numpy.broadcast_to(kappa / (numpy.cos(lat) ** 2 * step**2), shape)
    along = climate.cyclic(-sideways.T, (1 + 2 * sideways).T, -sideways.T)
    smoothed = along(across(numpy.where(sea, 0.0, z)).T).T
    return numpy.where(sea, z, numpy.maximum(smoothed, LOWEST_LAND))


def step(
    z, sea, settings, climate_fields, planet, grid, dt, mean_runoff, area, random
) -> dict:
    land = ~sea
    filled, label, _ = depressions.flood(z, land, grid)
    flat_land = land.ravel()
    lake = flat_land & (filled - z >= lakes.MIN_LAKE_DEPTH).ravel()
    receiver = drainage.receivers(filled, land, grid, random)
    found = drainage.levels(receiver)
    water = drainage.accumulate(
        climate_fields["runoff_m"] * area / mean_runoff,
        receiver,
        found,
        spilled(filled - z, label, receiver, climate_fields["dryness"]),
    )
    lapse = climate.LAPSE_SHARE * planet["gravity"] / planet["heat_capacity"]
    warmest = climate_fields["warmest"] - lapse * (z.ravel() - climate_fields["height"])
    production = climate_fields["rain_m"] * numpy.minimum(
        -warmest / (lapse * GLACIER_BAND), 1
    )
    ice = drainage.accumulate_clamped(
        numpy.where(flat_land, production, 0) * area / mean_runoff, receiver, found
    )
    ice = numpy.minimum(ice, water)
    length = receiver_distance(receiver, grid, planet["radius"])
    k_fluvial = FLUVIAL_ERODIBILITY * settings["erodibility"]
    k_glacial = k_fluvial * settings["glacial"]
    drains = receiver != numpy.arange(receiver.size)
    erodes = flat_land & ~lake & drains & (water > 0)
    with numpy.errstate(divide="ignore", invalid="ignore"):
        factor = numpy.where(
            erodes,
            dt
            * (
                k_fluvial * (water - ice) ** AREA_EXPONENT
                + k_glacial * ice**AREA_EXPONENT
            )
            / length,
            0.0,
        )
    old = numpy.where(sea.ravel(), 0.0, filled.ravel())
    new = old.copy()
    passes = numpy.where(lake, 0.0, 1.0)
    sediment = numpy.zeros_like(old)
    with numpy.errstate(divide="ignore", invalid="ignore"):
        settling = numpy.where(erodes, settings["deposition"] * area / water, 0.0)
    for _ in range(ITERATIONS):
        own = (old - new) * area / dt
        sediment = drainage.accumulate(own, receiver, found, passes)
        with numpy.errstate(divide="ignore", invalid="ignore"):
            upstream = numpy.maximum(sediment - own, 0)
            share = numpy.minimum(settings["deposition"] * area / water, 1.0)
            deposit = numpy.where(erodes, dt * share * upstream / area, 0.0)
        previous = new.copy()
        for cells in found[1:]:
            cells = cells[erodes[cells]]
            settled = old[cells] + deposit[cells] / (1 + settling[cells])
            new[cells] = numpy.minimum(
                ((1 + settling[cells]) * settled + factor[cells] * new[receiver[cells]])
                / (1 + factor[cells] + settling[cells]),
                settled,
            )
    moved = float(numpy.abs(new - previous).max())
    sediment = drainage.accumulate((old - new) * area / dt, receiver, found, passes)
    lift = (filled - z).ravel()
    result = numpy.where(
        flat_land & ~lake, numpy.maximum(new - lift, LOWEST_LAND), z.ravel()
    )
    arriving = numpy.maximum(sediment[lake], 0) * dt
    into_lakes = numpy.bincount(
        label.ravel()[lake], arriving, max(int(label.max()) + 1, 1)
    )
    lake_area = numpy.bincount(
        label.ravel()[lake], area[lake], max(int(label.max()) + 1, 1)
    )
    with numpy.errstate(divide="ignore", invalid="ignore"):
        rise = numpy.where(lake_area > 0, into_lakes / lake_area, 0.0)
    wanted = z.ravel() + rise[label.ravel().clip(min=0)]
    kept = filled.ravel() - rain.BASIN_KEPT * climate_fields["dryness"]
    raised = numpy.maximum(numpy.minimum(wanted, kept), z.ravel())
    result = numpy.where(lake, raised, result).reshape(z.shape)
    smoothed = hillslope(result, sea, grid, planet["radius"], dt)
    diffused = float(((result - smoothed).ravel() * area).sum())
    return {
        "heights": smoothed,
        "exported": float((sediment[sea.ravel()] * dt).sum()) + diffused,
        "overflowed": float(((wanted - raised) * area)[lake].sum()),
        "moved": moved,
        "glaciated": float((ice > 0)[flat_land].mean()),
    }


def spilled(depth, label, receiver, dryness) -> numpy.ndarray:
    label, depth = label.ravel(), depth.ravel()
    count = max(int(label.max()) + 1, 1)
    inside = label >= 0
    held = numpy.bincount(label[inside], weights=dryness[inside], minlength=count) / numpy.maximum(
        numpy.bincount(label[inside], minlength=count), 1
    )
    deepest = numpy.zeros(count)
    numpy.maximum.at(deepest, label[inside], depth[inside])
    held = numpy.where(deepest >= lakes.MIN_LAKE_DEPTH, held, 0.0)
    leaving = inside & (label[receiver] != label)
    return numpy.where(leaving, 1 - held[label.clip(min=0)], 1.0)


def desert_dryness(climate_dir, grid: Grid) -> numpy.ndarray:
    if not (climate_dir / "koppen.json").exists():
        return numpy.zeros((grid.height, grid.width))
    classes, resolution = read_asc(climate_dir / "koppen.asc")
    legend = json.loads((climate_dir / "koppen.json").read_text(encoding="utf-8"))
    dry = numpy.zeros(max(entry["code"] for entry in legend) + 1)
    for entry in legend:
        dry[entry["code"]] = DESERT_DRYNESS.get(entry["name"], 0.0)
    codes = numpy.nan_to_num(classes).astype(int).ravel()
    found = codes[runoff.coarse_index(grid, Grid(resolution))]
    return dry[found.clip(0, dry.size - 1)].reshape(grid.height, grid.width)


def erode(
    heights,
    climate_dir,
    planet: dict,
    grid: Grid,
    settings: dict,
    aoi=None,
    progress=None,
) -> tuple:
    if settings["duration"] <= 0:
        nothing = ("eroded_km3", "deposited_km3", "exported_km3", "lake_overflow_km3")
        return heights.copy(), {
            **dict.fromkeys(nothing, 0.0),
            "last_iteration_m": 0.0,
            "glaciated_share": 0.0,
            "deepest_incision_m": 0.0,
            "thickest_deposit_m": 0.0,
        }
    sea = heights <= 0
    area = numpy.broadcast_to(grid.cell_areas(planet["radius"]), heights.shape).ravel()
    found = runoff.downscaled(climate_dir, heights, grid, planet)
    water = hydrology.water_balance(heights, climate_dir, planet, grid)
    runoff_m = water["runoff_mm"] / 1000
    on_land = ~sea.ravel()
    mean_runoff = max(
        float((runoff_m * area)[on_land].sum() / area[on_land].sum()), 1e-3
    )
    climate_fields = {
        "runoff_m": runoff_m,
        "rain_m": found["precipitation_mm"] / 1000,
        "warmest": found["temperature_warmest_c"],
        "height": heights.ravel().copy(),
        "dryness": numpy.maximum(
            rain.dryness(rain.wetness(heights, grid)).ravel(),
            desert_dryness(climate_dir, grid).ravel(),
        ),
    }
    weight = None if aoi is None else grid.area_weight(aoi, planet["radius"])
    steps = max(1, int(settings["steps"]))
    dt = settings["duration"] * 1e6 / steps
    z, exported, overflowed, glaciated, unsettled = heights.copy(), 0.0, 0.0, 0.0, 0.0
    for number in range(steps):
        random = numpy.random.default_rng(number)
        done = step(
            z,
            sea,
            settings,
            climate_fields,
            planet,
            grid,
            dt,
            mean_runoff,
            area,
            random,
        )
        z = (
            done["heights"]
            if weight is None
            else numpy.where(weight > 0, z + weight * (done["heights"] - z), z)
        )
        glaciated = done["glaciated"]
        unsettled = max(unsettled, done["moved"])
        exported, overflowed = (
            exported + done["exported"],
            overflowed + done["overflowed"],
        )
        if progress:
            progress(number + 1, steps)
    change = (z - heights).ravel()
    balance = {
        "eroded_km3": float((numpy.maximum(-change, 0) * area).sum() / 1e9),
        "deposited_km3": float((numpy.maximum(change, 0) * area).sum() / 1e9),
        "exported_km3": exported / 1e9,
        "lake_overflow_km3": overflowed / 1e9,
        "last_iteration_m": unsettled,
        "glaciated_share": glaciated,
        "deepest_incision_m": float(-change.min()),
        "thickest_deposit_m": float(change.max()),
    }
    if weight is not None:
        del balance["exported_km3"], balance["lake_overflow_km3"]
        balance["aoi_share_of_land"] = float((weight > 0)[~sea].mean())
    return z, balance


def build(
    heights,
    climate_dir: Path,
    planet: dict,
    grid: Grid,
    out: Path,
    settings: dict,
    elevation,
    aoi=None,
    young=None,
    progress=None,
) -> dict:
    started = time.perf_counter()
    cones = numpy.zeros_like(heights) if young is None else young
    low, high = elevation
    eroded, balance = erode(
        heights - cones, climate_dir, planet, grid, settings, aoi, progress
    )
    eroded = numpy.clip(eroded + cones, low, high)
    out.mkdir(parents=True, exist_ok=True)
    grid.write_png16(out / "dem.png", eroded, low, high)
    grid.write_png8(out / "dem_8bit.png", eroded, low, high)
    relief.write(out / "relief.png", eroded, planet["radius"])
    (out / "dem.json").write_text(
        json.dumps({"resolution": grid.resolution, "elevation": [low, high]}) + "\n",
        encoding="utf-8",
    )
    change = eroded - heights
    reach = max(float(numpy.abs(change).max()), 1.0)
    grid.write_png16(out / "change.png", change, -reach, reach)
    summary = {
        **balance,
        "change_range": [-reach, reach],
        "settings": settings,
        "seconds": round(time.perf_counter() - started, 1),
    }
    (out / "erosion.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", out / "erosion.json")
    return summary
