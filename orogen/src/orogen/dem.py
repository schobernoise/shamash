import json

import numpy
import shapely

from orogen import (
    boundaries,
    climate,
    crust,
    growth,
    noise,
    orogeny,
    phase,
    relief,
    seafloor,
    volcanoes,
)
from orogen.grid import read_asc, read_png8, read_png16

EARTH_GRAVITY = 9.80665
VOLCANOES = "volcanoes.png"

COAST_HEIGHT = 50.0
INTERIOR_HEIGHT = 450.0
INTERIOR_SCALE = 400.0

SHELF_DEPTH = 130.0
PASSIVE_SHELF_WIDTH = 88.0
ACTIVE_SHELF_WIDTH = 31.0
ACTIVE_KINDS = ("subduction", "arc", "collision")
ACTIVE_REACH = 300.0
SLOPE_WIDTH = 200.0

COAST_REACH = 2500.0

ROUGHNESS = 150.0

COAST_OCTAVES = 6
COAST_FREQUENCY = 8.0
UPLAND_HEIGHT = 3000.0
UPLAND_FREQUENCY = 6.0
UPLAND_NOISE_SHARE = 0.5
UPLAND_SHIFT = -0.2
UPLAND_FLOOR = 0.5
SAG_DEPTH = 500.0
SAG_FROM = -0.2
SAG_FULL = -1.2
INTERIOR_RANGE_RATE = 1.2e-4
INTERIOR_RANGE_FREQUENCY = 40.0


def compose(
    directory,
    grid,
    gravity,
    elevation_range,
    seed,
    land,
    on_land,
    progress=None,
    at=None,
):
    settings = phase.settings(directory)
    radius_km = settings["radius"] / 1000
    report = progress or (lambda done, total, label=None: None)
    found = {
        name: moved(values, at)
        for name, values in crust.on_grid(directory, grid).items()
    }
    report(1, 5, "crust sampled onto the grid")
    ages = numpy.where(on_land, numpy.nan, found["age"])
    floor = -seafloor.depth(ages)

    samples = boundaries.classify(directory, lambda p: grid.at(ages, p.x, p.y), land)
    report(2, 5, "plate boundaries classified")
    coast = coast_distance(on_land, grid, radius_km)
    report(3, 5, "coasts measured")
    rise = INTERIOR_HEIGHT - (INTERIOR_HEIGHT - COAST_HEIGHT) * numpy.exp(
        -coast / INTERIOR_SCALE
    )
    thick = numpy.where(on_land, thickened(found["then"]), 0.0)
    rise = rise - (rise - COAST_HEIGHT) * thick
    width = moved(shelf_width(samples, grid, radius_km), at)
    shelf = -SHELF_DEPTH * numpy.minimum(coast / width, 1)
    slope = numpy.clip((coast - width) / SLOPE_WIDTH, 0, 1)
    sea = shelf + slope * (floor - shelf)
    lighter = EARTH_GRAVITY / gravity
    normal = numpy.where(on_land, rise, sea) + lighter * ROUGHNESS * noise.on_sphere(
        grid, seed
    )
    root = numpy.where(on_land, found["then"] - crust.NORMAL_THICKNESS, 0.0)
    root = lighter * 1000 * root
    recent = numpy.where(on_land, found["thickness"] - found["then"], 0.0)
    rooting = lighter * 1000 * numpy.maximum(recent, 0.0) / (growth.GROWTH * 1e6)

    uplift = moved(
        orogeny.uplift(samples, grid, radius_km, float(settings["duration"]), seed),
        at,
    ) + interior_ranges(grid, seed, thick)
    report(4, 5, "uplift found")
    raised = numpy.where(on_land, lighter * uplands(directory, grid, seed), 0.0)
    raised = numpy.maximum(raised, numpy.minimum(COAST_HEIGHT - normal, 0.0))
    report(5, 5, "uplands raised")
    ranges = growth.grown(
        normal + raised + crust.isostasy() * root,
        lighter * uplift + crust.isostasy() * rooting,
        grid,
        settings["radius"],
        seed,
        normal + UPLAND_FLOOR * raised,
        root,
        rooting,
        1 - crust.isostasy(),
        lighter * growth.PLATEAU_HEIGHT,
        thick,
        progress,
    )
    depression = lighter * moved(orogeny.depression(samples, grid, radius_km), at)
    arcs, hotspots = volcanoes.cones(samples, directory, grid, radius_km, seed)
    surface = ranges + depression
    low, high = elevation_range
    bare = numpy.clip(surface, low, high)
    built = numpy.clip(
        surface + volcanoes.raised(surface, moved(arcs, at), hotspots, lighter),
        low,
        high,
    )
    return built, built - bare


def thickened(thickness) -> numpy.ndarray:
    span = crust.FLOW_FULL - crust.FLOW_FROM
    return numpy.clip((numpy.nan_to_num(thickness) - crust.FLOW_FROM) / span, 0, 1)


def interior_ranges(grid, seed, thick) -> numpy.ndarray:
    ranges = noise.on_sphere(
        grid, seed + 12000, octaves=3, frequency=INTERIOR_RANGE_FREQUENCY, ridged=True
    )
    return INTERIOR_RANGE_RATE * thick * ranges


# Dynamic topography: land lifted over the mantle's upwellings (Glisovic &
# Forte 2019, https://doi.org/10.1073/pnas.1816188116, doming over plumes) and
# drawn down over its downwellings, as the Congo basin by 400-600 m (Crosby,
# Fishwick & White 2010, https://doi.org/10.1029/2009GC003014), from the
# convection potential generated plates come from, standardised; without one
# (drawn plates) from noise alone.
def uplands(directory, grid, seed) -> numpy.ndarray:
    path = directory.parent / "convection" / "convection.asc"
    field = noise.on_sphere(grid, seed + 9000, octaves=4, frequency=UPLAND_FREQUENCY)
    if path.exists():
        potential, _ = read_asc(path)
        potential = (potential - numpy.nanmean(potential)) / numpy.nanstd(potential)
        lon, lat = grid.centres()
        field = UPLAND_NOISE_SHARE * field + (1 - UPLAND_NOISE_SHARE) * climate.sample(
            numpy.nan_to_num(potential), lon, lat
        )
    lifted = UPLAND_HEIGHT * numpy.clip(field + UPLAND_SHIFT, 0, 1)
    sunk = SAG_DEPTH * numpy.clip((SAG_FROM - field) / (SAG_FROM - SAG_FULL), 0, 1)
    return lifted - sunk


def displaced(grid, amplitude, seed) -> tuple:
    lon, lat = grid.centres()
    east, north = (
        amplitude
        * noise.on_sphere(
            grid, seed + offset, octaves=COAST_OCTAVES, frequency=COAST_FREQUENCY
        )
        for offset in (4000, 5000)
    )
    return (
        (lon + east / numpy.maximum(numpy.cos(numpy.radians(lat)), 0.2) + 180) % 360
        - 180,
        numpy.clip(lat + north, -90, 90),
    )


def warped(land, grid, amplitude, seed, at=None) -> numpy.ndarray:
    lon, lat = displaced(grid, amplitude, seed) if at is None else at
    shapely.prepare(land)
    return shapely.contains_xy(land, lon, lat)


def moved(field, at) -> numpy.ndarray:
    return field if at is None else climate.sample(field, *at)


def coast_distance(on_land, grid, radius_km) -> numpy.ndarray:
    sea = ~on_land
    shore = on_land & (
        numpy.roll(sea, 1, axis=1)
        | numpy.roll(sea, -1, axis=1)
        | numpy.vstack([sea[1:], sea[-1:]])
        | numpy.vstack([sea[:1], sea[:-1]])
    )
    lon, lat = grid.centres()
    cells, _, km = grid.nearest(lon[shore], lat[shore], radius_km, reach_km=COAST_REACH)
    distance = numpy.full(grid.width * grid.height, numpy.inf)
    distance[cells] = km
    return distance.reshape(grid.height, grid.width)


# Harris, Macmillan-Lawler, Rupp & Baker 2014, https://doi.org/10.1016/j.margeo.2014.01.011:
# shelves average 88 km on passive margins and 31 km on active ones (abstract;
# full text unread). ACTIVE_REACH and the ramp to twice it are ours.
def shelf_width(samples, grid, radius_km) -> numpy.ndarray:
    active = [s for s in samples if s.kind in ACTIVE_KINDS]
    distance = numpy.full(grid.width * grid.height, numpy.inf)
    if active:
        cells, _, km = grid.nearest(
            numpy.array([s.lon for s in active]),
            numpy.array([s.lat for s in active]),
            radius_km,
            reach_km=2 * ACTIVE_REACH,
        )
        distance[cells] = km
    passive = numpy.clip(
        distance.reshape(grid.height, grid.width) / ACTIVE_REACH - 1, 0, 1
    )
    return ACTIVE_SHELF_WIDTH + (PASSIVE_SHELF_WIDTH - ACTIVE_SHELF_WIDTH) * passive


def imported(heights, grid, out, elevation, radius, source) -> None:
    out.mkdir(parents=True, exist_ok=True)
    grid.write_png16(out / "dem.png", heights, *elevation)
    grid.write_grey8(out / "dem_8bit.png", grid.png8_grey(heights, *elevation))
    relief.write(out / "relief.png", heights, radius)
    (out / "dem.json").write_text(
        json.dumps(
            {
                "resolution": grid.resolution,
                "elevation": list(elevation),
                "imported": source,
            }
        )
        + "\n",
        encoding="utf-8",
    )


def imported_from(out) -> str | None:
    record = out / "dem.json"
    if not record.is_file():
        return None
    return json.loads(record.read_text(encoding="utf-8")).get("imported")


def volcano_heights(dem_path):
    described = json.loads(dem_path.with_name("dem.json").read_text(encoding="utf-8"))
    path = dem_path.with_name(VOLCANOES)
    if "volcanoes" not in described or not path.is_file():
        return None
    return read_png16(path, 0.0, float(described["volcanoes"]))


def previous(out, grid, elevation) -> dict:
    described = out / "dem.json"
    if not described.is_file():
        raise ValueError(
            "{}: no DEM to keep outside the area; build the terrain everywhere "
            "first".format(out)
        )
    found = json.loads(described.read_text(encoding="utf-8"))
    if (found["resolution"], list(found["elevation"])) != (
        grid.resolution,
        list(elevation),
    ):
        raise ValueError(
            "{}: the DEM there is {} deg over {} m, not {} deg over {} m; build the "
            "terrain everywhere first".format(
                out,
                found["resolution"],
                found["elevation"],
                grid.resolution,
                list(elevation),
            )
        )
    heights = read_png16(out / "dem.png", *elevation)
    cones = volcano_heights(out / "dem.png")
    return {
        "heights": heights,
        "grey": read_png8(out / "dem_8bit.png"),
        "cones": numpy.zeros_like(heights) if cones is None else cones,
    }


def sea_level(grid, elevation) -> dict:
    heights = numpy.zeros((grid.height, grid.width))
    return {
        "heights": heights,
        "grey": grid.png8_grey(heights, *elevation),
        "cones": numpy.zeros_like(heights),
    }


def build(
    directory,
    out,
    grid,
    gravity,
    elevation,
    seed,
    asc=False,
    crs=None,
    area=None,
    continents=None,
    fresh=False,
    progress=None,
):
    if area is None:
        kept = None
    else:
        kept = sea_level(grid, elevation) if fresh else previous(out, grid, elevation)
    land = (
        phase.present_land(directory)
        if continents is None
        else phase.drawn_land(continents)
    )
    at = (
        displaced(grid, float(phase.settings(directory)["resolution"]), seed)
        if continents is None
        else None
    )
    on_land = grid.rasterise(land) if at is None else warped(land, grid, 0, seed, at)
    heights, cones = compose(
        directory, grid, gravity, elevation, seed, land, on_land, progress, at
    )
    grey = grid.png8_grey(heights, *elevation)
    if area is not None:
        weight = grid.area_weight(area, phase.settings(directory)["radius"])
        inside = weight > 0
        heights = numpy.where(
            inside,
            kept["heights"] + weight * (heights - kept["heights"]),
            kept["heights"],
        )
        grey = numpy.where(inside, grid.png8_grey(heights, *elevation), kept["grey"])
        cones = numpy.where(
            inside,
            kept["cones"] + weight * (cones - kept["cones"]),
            kept["cones"],
        )
    out.mkdir(parents=True, exist_ok=True)
    if asc:
        grid.write(out / "dem.asc", heights, crs)
    grid.write_png16(out / "dem.png", heights, *elevation)
    grid.write_grey8(out / "dem_8bit.png", grey)
    relief.write(out / "relief.png", heights, phase.settings(directory)["radius"])
    reach = max(float(cones.max()), 1.0)
    grid.write_png16(out / VOLCANOES, cones, 0.0, reach)
    (out / "dem.json").write_text(
        json.dumps(
            {
                "resolution": grid.resolution,
                "elevation": list(elevation),
                "volcanoes": reach,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return heights
