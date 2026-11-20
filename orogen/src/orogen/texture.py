import json
import math
import time
from pathlib import Path

import numpy

from orogen import koppen
from orogen.grid import read_asc, read_rgba, write_rgba

SETTINGS = {
    "seed": 0.0,
    "noise": 0.5,
    "shading": 0.6,
    "azimuth": 315.0,
    "saturation": 0.8,
}

GROUND = {
    "Af": (34, 72, 30),
    "Am": (44, 84, 34),
    "Aw": (106, 122, 58),
    "As": (110, 120, 62),
    "BWh": (214, 186, 134),
    "BWk": (196, 180, 148),
    "BSh": (182, 150, 92),
    "BSk": (160, 150, 104),
    "Cs": (124, 122, 72),
    "Cw": (76, 106, 54),
    "Cf": (68, 106, 50),
    "Da": (74, 98, 56),
    "Db": (60, 86, 52),
    "Dc": (52, 74, 52),
    "Dd": (70, 76, 64),
    "ET": (128, 120, 100),
    "EF": (236, 240, 244),
}
UNKNOWN_GROUND = (90, 104, 62)
ROCK = (122, 104, 84)
DRY_TINT = (150, 130, 90)
LAKE = (61, 111, 148)
SHALLOW_SEA = (79, 143, 176)
DEEP_SEA = (27, 58, 92)
ROCK_FROM = 1500.0
ROCK_FULL = 3500.0
DEEPEST = 4000.0
SUN_ALTITUDE = math.radians(45)
VERTICAL_EXAGGERATION = 20.0
NOISE_CELLS = (64, 16)
NOISE_BRIGHTNESS = 0.2
NOISE_DRYNESS = 0.25
DEFAULT_SATURATION = 0.8
ICE_RED = 220
FILL_PASSES = 8
CHUNK = 256


def ground_of(name: str) -> tuple:
    if name in GROUND:
        return GROUND[name]
    if name[0] == "D":
        return GROUND["D" + name[-1]]
    return GROUND.get(name[:2], UNKNOWN_GROUND)


def class_colours(koppen_asc: Path) -> numpy.ndarray:
    codes, _ = read_asc(koppen_asc)
    palette = {code: ground_of(name) for code, name, _ in koppen.CLASSES}
    colours = numpy.full(codes.shape + (3,), numpy.nan)
    for code, rgb in palette.items():
        colours[codes == code] = rgb
    return filled(colours)


def filled(colours: numpy.ndarray) -> numpy.ndarray:
    for _ in range(FILL_PASSES):
        missing = numpy.isnan(colours[..., 0])
        if not missing.any():
            return colours
        neighbours = [
            numpy.roll(colours, 1, axis=1),
            numpy.roll(colours, -1, axis=1),
            numpy.concatenate([colours[:1], colours[:-1]]),
            numpy.concatenate([colours[1:], colours[-1:]]),
        ]
        stacked = numpy.stack(neighbours)
        counts = (~numpy.isnan(stacked[..., 0])).sum(axis=0)
        sums = numpy.nansum(stacked, axis=0)
        grow = missing & (counts > 0)
        colours[grow] = sums[grow] / counts[grow, None]
    colours[numpy.isnan(colours[..., 0])] = UNKNOWN_GROUND
    return colours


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


def hillshade(
    heights: numpy.ndarray, radius: float, azimuth_deg: float
) -> numpy.ndarray:
    rows, cols = heights.shape
    cell = math.radians(180 / rows) * radius
    latitudes = numpy.radians(90 - (numpy.arange(rows) + 0.5) * 180 / rows)
    east = numpy.maximum(numpy.cos(latitudes), 0.05)[:, None] * cell
    land = numpy.maximum(heights, 0.0) * VERTICAL_EXAGGERATION
    dz_dx = (numpy.roll(land, -1, axis=1) - numpy.roll(land, 1, axis=1)) / (2 * east)
    north = numpy.concatenate([land[:1], land[:-1]])
    south = numpy.concatenate([land[1:], land[-1:]])
    dz_dy = (north - south) / (2 * cell)
    azimuth = math.radians(azimuth_deg)
    light = (
        math.sin(azimuth) * math.cos(SUN_ALTITUDE),
        math.cos(azimuth) * math.cos(SUN_ALTITUDE),
        math.sin(SUN_ALTITUDE),
    )
    length = numpy.sqrt(dz_dx**2 + dz_dy**2 + 1)
    lit = (-dz_dx * light[0] - dz_dy * light[1] + light[2]) / length
    return numpy.clip(lit, 0, 1) / math.sin(SUN_ALTITUDE)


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
) -> dict:
    started = time.perf_counter()
    chosen = {
        key: float(settings.get(key, default)) for key, default in SETTINGS.items()
    }
    height = width // 2
    ground = class_colours(Path(climate_dir) / "koppen.asc")
    shade = hillshade(heights, planet["radius"], chosen["azimuth"])
    water = read_rgba(water_png) if water_png and Path(water_png).is_file() else None
    if water is not None and water.shape[:2] != (height, width):
        raise ValueError(
            "{}: is {}x{}, the map is {}x{}".format(
                water_png, water.shape[1], water.shape[0], width, height
            )
        )
    lattices = value_noise(int(chosen["seed"]), width, height)
    image = numpy.empty((height, width, 4), numpy.uint8)
    image[..., 3] = 255
    for start in range(0, height, CHUNK):
        rows = numpy.arange(start, min(start + CHUNK, height))
        image[rows, :, :3] = painted(
            ground, heights, shade, water, lattices, rows, width, height, chosen
        )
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


def painted(
    ground, heights, shade, water, lattices, rows, width, height, chosen
) -> numpy.ndarray:
    metres = resampled(heights, rows, width, height)
    land = metres > 0
    colour = resampled(ground, rows, width, height)
    rock = numpy.clip((metres - ROCK_FROM) / (ROCK_FULL - ROCK_FROM), 0, 1)[..., None]
    rock = numpy.where(colour[..., :1] > ICE_RED, 0, rock)
    colour = colour * (1 - rock) + numpy.array(ROCK) * rock
    bright, dry = noise_rows(lattices, rows, width, height)
    colour = colour + chosen["noise"] * NOISE_DRYNESS * numpy.maximum(dry, 0)[
        ..., None
    ] * (numpy.array(DRY_TINT) - colour)
    lit = resampled(shade, rows, width, height)
    colour = colour * (1 + chosen["shading"] * (lit - 1))[..., None]
    depth = numpy.clip(-metres / DEEPEST, 0, 1)[..., None]
    sea = numpy.array(SHALLOW_SEA) * (1 - depth) + numpy.array(DEEP_SEA) * depth
    colour = numpy.where(land[..., None], colour, sea)
    colour = colour * (1 + chosen["noise"] * NOISE_BRIGHTNESS * bright)[..., None]
    if water is not None:
        alpha = water[rows, :, 3:4] / 255 * land[..., None]
        colour = colour * (1 - alpha) + numpy.array(LAKE) * alpha
    luma = colour @ numpy.array([0.2126, 0.7152, 0.0722])
    colour = luma[..., None] + (colour - luma[..., None]) * (
        chosen["saturation"] / DEFAULT_SATURATION
    )
    return numpy.clip(numpy.rint(colour), 0, 255).astype(numpy.uint8)
