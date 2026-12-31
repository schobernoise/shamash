import colorsys
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy
import shapely
from PIL import Image

from orogen import climate, hydrology, runoff
from orogen.grid import WORKERS, Grid, box_mean, read_asc, read_rgba, write_rgba

LARGEST_IMPORT = (21600, 10800)
Image.MAX_IMAGE_PIXELS = LARGEST_IMPORT[0] * LARGEST_IMPORT[1]

SETTINGS = {
    "seed": 0.0,
    "noise": 0.5,
    "shading": 0.6,
    "azimuth": 315.0,
    "saturation": 0.8,
    "vegetation": 0.0,
}

MOISTURE = (
    (0.05, (214, 186, 134)),
    (0.2, (198, 168, 116)),
    (0.35, (178, 152, 98)),
    (0.6, (138, 132, 76)),
    (1.0, (94, 114, 58)),
    (2.0, (56, 90, 42)),
    (4.0, (34, 72, 32)),
)
GREEN_FROM = 0.6
COLD_DESERT = (190, 180, 152)
BOREAL = (50, 72, 50)
TUNDRA = (128, 120, 100)
SNOW = (240, 244, 248)
ROCK = (122, 104, 84)
WINTER_COLD = (0.0, -20.0)
TUNDRA_FROM = (10.0, 4.0)
SNOW_FROM = (3.0, 0.0)
ROCK_SLOPE = (0.03, 0.10)
ROCK_RESOLUTION = 0.25
ROCK_EXPONENT = 0.25
DRY_TINT = (150, 130, 90)
LAKE = (46, 106, 170)
SEA = (
    (0.0, (96, 196, 206)),
    (30.0, (70, 168, 200)),
    (200.0, (50, 130, 186)),
    (1000.0, (36, 96, 166)),
    (3000.0, (24, 70, 136)),
    (6000.0, (16, 46, 100)),
)
SEA_ICE = (232, 240, 246)
ICE_MONTHS = (3.0, 6.0)
SEA_EXAGGERATION = 4.0
SEA_SHADING = 0.5
SEA_SMOOTHING_KM = 100.0
SHELF_DEPTH = 200.0
ICE_NOISE = 1.5
RIVER_DISCHARGE = 1000.0
LAKE_KINDS = ("lake", "terminal lake")
SUN_ALTITUDE = math.radians(45)
VERTICAL_EXAGGERATION = 20.0
NOISE_CELLS = (64, 16)
NOISE_BRIGHTNESS = 0.2
NOISE_DRYNESS = 0.25
DEFAULT_SATURATION = 0.8
GROUND_ROWS = 256
CHUNK = 32


def ramp(values, stops) -> numpy.ndarray:
    keys = numpy.array([key for key, _ in stops], float)
    colours = numpy.array([rgb for _, rgb in stops], float)
    return numpy.stack(
        [numpy.interp(values, keys, colours[:, i]) for i in range(3)], axis=-1
    )


def share(values, start, full) -> numpy.ndarray:
    return numpy.clip((values - start) / (full - start), 0, 1)[..., None]


def mixed(colour, target, weight) -> numpy.ndarray:
    return colour + weight * (numpy.array(target, float) - colour)


def at_sea_level(climate_dir: Path, heights, planet: dict) -> tuple:
    fields = {
        name: read_asc(climate_dir / "{}.asc".format(name))[0]
        for name in (
            "temperature_mean_c",
            "temperature_warmest_c",
            "temperature_coldest_c",
            "precipitation_mm",
        )
    }
    coarse = Grid(180 / fields["precipitation_mm"].shape[0])
    land_share, land_height = climate.regrid(heights, coarse)
    land = land_share >= 0.5 if planet.get("ocean", True) else land_share >= 0
    lapse = lapse_rate(planet)
    lift = lapse * numpy.where(land, numpy.maximum(land_height, 0), 0)
    for name in ("temperature_mean_c", "temperature_warmest_c", "temperature_coldest_c"):
        fields[name] = filled(fields[name]) + lift
    fields["precipitation_mm"] = filled(fields["precipitation_mm"])
    return fields, lapse


def lapse_rate(planet: dict) -> float:
    return climate.LAPSE_SHARE * planet["gravity"] / planet["heat_capacity"]


def filled(values: numpy.ndarray, passes: int = 8) -> numpy.ndarray:
    values = values.astype(float).copy()
    for _ in range(passes):
        missing = numpy.isnan(values)
        if not missing.any():
            return values
        stacked = numpy.stack(
            [
                numpy.roll(values, 1, axis=1),
                numpy.roll(values, -1, axis=1),
                numpy.concatenate([values[:1], values[:-1]]),
                numpy.concatenate([values[1:], values[-1:]]),
            ]
        )
        counts = (~numpy.isnan(stacked)).sum(axis=0)
        sums = numpy.nansum(stacked, axis=0)
        grow = missing & (counts > 0)
        values[grow] = sums[grow] / counts[grow]
    return numpy.nan_to_num(values)


def plant_coloured(plant_color: str | None):
    if not plant_color:
        return lambda rgb: rgb
    hue, _, vividness = colorsys.rgb_to_hls(
        *(int(plant_color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    )

    def turned(rgb: tuple) -> tuple:
        _, lightness, saturation = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
        turned = colorsys.hls_to_rgb(hue, lightness, saturation * vividness)
        return tuple(round(255 * c) for c in turned)

    return turned


def ground(heights, climate_dir: Path, planet: dict) -> numpy.ndarray:
    fields, lapse = at_sea_level(climate_dir, heights, planet)
    rows, cols = heights.shape
    grid = Grid(180 / rows)
    lon, lat = grid.centres()
    slope = steepness(heights, planet["radius"])
    scale = (grid.resolution / ROCK_RESOLUTION) ** -ROCK_EXPONENT
    colours = numpy.empty((rows, cols, 3))
    plant = plant_coloured(planet.get("plant_color"))
    stops = [
        (math.log(key), plant(rgb) if key >= GREEN_FROM else rgb)
        for key, rgb in MOISTURE
    ]
    boreal = plant(BOREAL)
    for top in range(0, rows, GROUND_ROWS):
        band = slice(top, top + GROUND_ROWS)
        at = lon[band].ravel(), lat[band].ravel()
        climb = lapse * numpy.maximum(heights[band].ravel(), 0)
        mean, warmest, coldest = (
            climate.sample(fields[name], *at) - climb
            for name in (
                "temperature_mean_c",
                "temperature_warmest_c",
                "temperature_coldest_c",
            )
        )
        rain = climate.sample(fields["precipitation_mm"], *at)
        potential = runoff.potential_evaporation(mean, warmest, coldest)
        with numpy.errstate(divide="ignore", invalid="ignore"):
            moisture = numpy.where(
                potential > 0, rain / potential, MOISTURE[-1][0]
            )
        colour = ramp(
            numpy.log(numpy.clip(moisture, MOISTURE[0][0], MOISTURE[-1][0])),
            stops,
        )
        cold = share(coldest, *WINTER_COLD)
        wet = share(moisture, 0.5, 1.5)
        colour = mixed(colour, boreal, cold * wet)
        colour = mixed(colour, COLD_DESERT, cold * (1 - wet))
        colour = mixed(colour, TUNDRA, share(warmest, *TUNDRA_FROM))
        rock = share(slope[band].ravel(), *(s * scale for s in ROCK_SLOPE))
        colour = mixed(colour, ROCK, rock)
        colour = mixed(colour, SNOW, share(warmest, *SNOW_FROM))
        colours[band] = colour.reshape(-1, cols, 3)
    return colours


def steepness(heights, radius: float) -> numpy.ndarray:
    dz_dx, dz_dy = gradients(numpy.maximum(heights, 0.0), radius)
    return numpy.hypot(dz_dx, dz_dy)


def gradients(heights, radius: float) -> tuple:
    rows, cols = heights.shape
    cell = math.radians(180 / rows) * radius
    latitudes = numpy.radians(90 - (numpy.arange(rows) + 0.5) * 180 / rows)
    east = numpy.maximum(numpy.cos(latitudes), 0.05)[:, None] * cell
    dz_dx = (numpy.roll(heights, -1, axis=1) - numpy.roll(heights, 1, axis=1)) / (
        2 * east
    )
    north = numpy.concatenate([heights[:1], heights[:-1]])
    south = numpy.concatenate([heights[1:], heights[-1:]])
    return dz_dx, (north - south) / (2 * cell)


def resampled(
    grid: numpy.ndarray, rows: numpy.ndarray, width: int, height: int
) -> numpy.ndarray:
    source_rows, source_cols = grid.shape[:2]
    y = numpy.clip((rows + 0.5) / height * source_rows - 0.5, 0, source_rows - 1)
    x = (numpy.arange(width) + 0.5) / width * source_cols - 0.5
    y0 = numpy.floor(y).astype(int)
    y1 = numpy.minimum(y0 + 1, source_rows - 1)
    x0 = numpy.floor(x).astype(int)
    fy = (y - y0)[:, None]
    fx = (x - x0)[None, :]
    x0, x1 = x0 % source_cols, (x0 + 1) % source_cols
    if grid.ndim == 3:
        fy, fx = fy[..., None], fx[..., None]
    top = grid[y0][:, x0] * (1 - fx) + grid[y0][:, x1] * fx
    bottom = grid[y1][:, x0] * (1 - fx) + grid[y1][:, x1] * fx
    return top * (1 - fy) + bottom * fy


def shaded(
    heights: numpy.ndarray, radius: float, azimuth_deg: float, exaggeration: float
) -> numpy.ndarray:
    dz_dx, dz_dy = gradients(heights * exaggeration, radius)
    azimuth = math.radians(azimuth_deg)
    light = (
        math.sin(azimuth) * math.cos(SUN_ALTITUDE),
        math.cos(azimuth) * math.cos(SUN_ALTITUDE),
        math.sin(SUN_ALTITUDE),
    )
    length = numpy.sqrt(dz_dx**2 + dz_dy**2 + 1)
    lit = (-dz_dx * light[0] - dz_dy * light[1] + light[2]) / length
    return numpy.clip(lit, 0, 1) / math.sin(SUN_ALTITUDE)


def hillshade(
    heights: numpy.ndarray, radius: float, azimuth_deg: float
) -> numpy.ndarray:
    return shaded(
        numpy.maximum(heights, 0.0), radius, azimuth_deg, VERTICAL_EXAGGERATION
    )


def sea_floor(heights: numpy.ndarray, radius: float) -> numpy.ndarray:
    cell_km = radius / 1000 * math.radians(180 / heights.shape[0])
    half = max(1, round(SEA_SMOOTHING_KM / cell_km / 2))
    return box_mean(box_mean(numpy.minimum(heights, 0.0), half), half)


def sea_ice(climate_dir: Path) -> numpy.ndarray | None:
    path = Path(climate_dir) / "sea_ice_months.asc"
    if not path.is_file():
        return None
    months, _ = read_asc(path)
    return box_mean(filled(months), 1)


def water_mask(water_png, width: int) -> numpy.ndarray | None:
    if not water_png or not Path(water_png).is_file():
        return None
    folder = Path(water_png).parent
    lakes_file, rivers_file = folder / "lakes.geojson", folder / "rivers.geojson"
    height = width // 2
    if not (lakes_file.is_file() and rivers_file.is_file()):
        water = read_rgba(water_png)
        rows = numpy.arange(height) * water.shape[0] // height
        cols = numpy.arange(width) * water.shape[1] // width
        return water[rows][:, cols, 3] > 0
    wet = numpy.zeros((height, width), bool)
    for feature in json.loads(lakes_file.read_text(encoding="utf-8"))["features"]:
        if feature["properties"].get("kind") in LAKE_KINDS:
            painted_lake(wet, shapely.geometry.shape(feature["geometry"]))
    scale = width / hydrology.REFERENCE_WIDTH
    for feature in json.loads(rivers_file.read_text(encoding="utf-8"))["features"]:
        discharge = feature["properties"].get("discharge", 0)
        if discharge < RIVER_DISCHARGE:
            continue
        radius = scale * min(
            hydrology.WIDEST_RIVER,
            hydrology.RIVER_RADIUS * (discharge / RIVER_DISCHARGE) ** 0.25,
        )
        geometry = feature["geometry"]
        lines = (
            [geometry["coordinates"]]
            if geometry["type"] == "LineString"
            else geometry["coordinates"]
        )
        for line in lines:
            x, y = (numpy.array(axis, float) for axis in zip(*line))
            hydrology.stamp(
                wet, (x + 180) / 360 * width, (90 - y) / 180 * height, max(radius, 0.5)
            )
    return wet


def painted_lake(wet: numpy.ndarray, lake) -> None:
    height, width = wet.shape
    west, south, east, north = lake.bounds
    c0 = max(0, int((west + 180) / 360 * width))
    c1 = min(width, int(math.ceil((east + 180) / 360 * width)) + 1)
    r0 = max(0, int((90 - north) / 180 * height))
    r1 = min(height, int(math.ceil((90 - south) / 180 * height)) + 1)
    if c0 >= c1 or r0 >= r1:
        return
    lon = -180 + (numpy.arange(c0, c1) + 0.5) * 360 / width
    lat = 90 - (numpy.arange(r0, r1) + 0.5) * 180 / height
    x, y = numpy.meshgrid(lon, lat)
    shapely.prepare(lake)
    wet[r0:r1, c0:c1] |= shapely.contains_xy(lake, x, y)


def value_noise(seed: int, width: int, height: int) -> list:
    rng = numpy.random.default_rng(seed)
    return [
        rng.uniform(-1, 1, (height // cells + 2, width // cells + 2))
        for cells in NOISE_CELLS
        for _ in ("bright", "dry")
    ]


def noise_rows(lattices: list, rows: numpy.ndarray, width: int, height: int) -> tuple:
    coarse_bright, coarse_dry, fine_bright, fine_dry = (
        resampled(lattice, rows, width, height) for lattice in lattices
    )
    return 0.6 * coarse_bright + 0.4 * fine_bright, 0.6 * coarse_dry + 0.4 * fine_dry


def build(
    heights,
    elevation,
    climate_dir: Path,
    water_png,
    width: int,
    planet: dict,
    settings: dict,
    out: Path,
    progress=None,
) -> dict:
    started = time.perf_counter()
    chosen = {
        key: float(settings.get(key, default)) for key, default in SETTINGS.items()
    }
    height = width // 2
    floor = sea_floor(heights, planet["radius"])
    layers = {
        "ground": ground(heights, Path(climate_dir), planet),
        "heights": heights,
        "shade": hillshade(heights, planet["radius"], chosen["azimuth"]),
        "floor": floor,
        "floor_shade": shaded(floor, planet["radius"], chosen["azimuth"], SEA_EXAGGERATION),
        "ice": sea_ice(climate_dir),
        "water": water_mask(water_png, width),
        "ocean": planet.get("ocean", True),
        "noise": value_noise(int(chosen["seed"]), width, height),
    }
    image = numpy.empty((height, width, 4), numpy.uint8)
    image[..., 3] = 255
    chunks = [
        numpy.arange(start, min(start + CHUNK, height))
        for start in range(0, height, CHUNK)
    ]

    def paint(rows):
        return painted(layers, rows, width, height, chosen)

    with ThreadPoolExecutor(WORKERS) as pool:
        for rows, colours in zip(chunks, pool.map(paint, chunks)):
            image[rows, :, :3] = colours
            if progress:
                progress(rows[-1] + 1, height)
    out.mkdir(parents=True, exist_ok=True)
    write_rgba(out / "texture.png", image)
    summary = {
        "settings": chosen,
        "width": width,
        "seconds": round(time.perf_counter() - started, 1),
    }
    (out / "texture.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf-8"
    )
    return summary


def image_report(path: Path) -> dict:
    try:
        with Image.open(path) as image:
            return {
                "format": image.format,
                "mode": image.mode,
                "width": image.width,
                "height": image.height,
            }
    except (Image.UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise ValueError("{}: {}".format(path, error)) from error


def image_problem(found: dict) -> str | None:
    if found["width"] != 2 * found["height"]:
        return "is {} × {} pixels; a whole globe is twice as wide as high".format(
            found["width"], found["height"]
        )
    if found["width"] > LARGEST_IMPORT[0]:
        return "is {} × {} pixels; at most {} × {} are read".format(
            found["width"], found["height"], *LARGEST_IMPORT
        )
    return None


def imported(path: Path, width: int, out: Path) -> dict:
    found = image_report(path)
    problem = image_problem(found)
    if problem:
        raise ValueError("{} {}".format(path, problem))
    with Image.open(path) as image:
        rgba = image.convert("RGBA").resize(
            (width, width // 2), Image.Resampling.LANCZOS
        )
    out.mkdir(parents=True, exist_ok=True)
    write_rgba(out / "texture.png", numpy.asarray(rgba))
    summary = {"imported": path.name, "source": found, "width": width}
    (out / "texture.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf-8"
    )
    return summary


def imported_from(out: Path) -> str | None:
    record = out / "texture.json"
    if not record.is_file():
        return None
    return json.loads(record.read_text(encoding="utf-8")).get("imported")


def painted(layers: dict, rows, width, height, chosen) -> numpy.ndarray:
    metres = resampled(layers["heights"], rows, width, height)
    land = (metres > 0) | (not layers["ocean"])
    colour = resampled(layers["ground"], rows, width, height)
    bright, dry = noise_rows(layers["noise"], rows, width, height)
    colour = colour + chosen["noise"] * NOISE_DRYNESS * numpy.maximum(dry, 0)[
        ..., None
    ] * (numpy.array(DRY_TINT) - colour)
    lit = resampled(layers["shade"], rows, width, height)
    colour = colour * (1 + chosen["shading"] * (lit - 1))[..., None]
    smooth = resampled(layers["floor"], rows, width, height)
    depth = numpy.where(
        metres < -SHELF_DEPTH, numpy.maximum(-smooth, SHELF_DEPTH), -metres
    )
    sea = ramp(numpy.maximum(depth, 0), SEA)
    floor = resampled(layers["floor_shade"], rows, width, height)
    sea = sea * (1 + chosen["shading"] * SEA_SHADING * (floor - 1))[..., None]
    if layers["ice"] is not None:
        months = resampled(layers["ice"], rows, width, height)
        months = months + chosen["noise"] * 2 * ICE_NOISE * bright
        sea = mixed(sea, SEA_ICE, share(months, *ICE_MONTHS))
    colour = numpy.where(land[..., None], colour, sea)
    colour = colour * (1 + chosen["noise"] * NOISE_BRIGHTNESS * bright)[..., None]
    if layers["water"] is not None:
        wet = (layers["water"][rows] & land)[..., None]
        colour = numpy.where(wet, numpy.array(LAKE, float), colour)
    luma = colour @ numpy.array([0.2126, 0.7152, 0.0722])
    colour = luma[..., None] + (colour - luma[..., None]) * (
        chosen["saturation"] / DEFAULT_SATURATION
    )
    return numpy.clip(numpy.rint(colour), 0, 255).astype(numpy.uint8)
