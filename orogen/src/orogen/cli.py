import json

import argparse
import time
from collections import Counter
from pathlib import Path

from orogen import (
    boundaries,
    climate,
    dem,
    deserts,
    erosion,
    history,
    hydrology,
    lights,
    networks,
    orogeny,
    phase,
    plates,
    reconstruction,
    seafloor,
    settlements,
    texture,
)
from orogen.grid import AREA_TAPER, Grid, read_png16


def run_seafloor(args, grid, crs):
    ages = seafloor.age(args.phase, grid, args.initial_age)
    grid.write(args.out / "seafloor_age.asc", ages, crs)
    grid.write(args.out / "seafloor_depth.asc", -seafloor.depth(ages), crs)


def run_history(args, grid, crs):
    overlap, gap = history.footprint(args.phase, grid)
    grid.write(args.out / "overlap_myr.asc", overlap, crs)
    grid.write(args.out / "gap_myr.asc", gap, crs)


def run_boundaries(args, grid, crs):
    ages = seafloor.age(args.phase, grid, args.initial_age)
    samples = boundaries.classify(args.phase, lambda p: grid.at(ages, p.x, p.y))
    boundaries.write(args.out / "boundaries.geojson", samples)
    for kind, count in Counter(s.kind for s in samples).most_common():
        print("  {:<10} {:>5} samples".format(kind, count))


def run_orogeny(args, grid, crs):
    ages = seafloor.age(args.phase, grid, args.initial_age)
    samples = boundaries.classify(args.phase, lambda p: grid.at(ages, p.x, p.y))
    settings = phase.settings(args.phase)
    radius_km = settings["radius"] / 1000
    rate = orogeny.uplift(samples, grid, radius_km, float(settings["duration"]), 0)
    grid.write(args.out / "uplift_mm_yr.asc", 1000 * rate, crs)
    grid.write(
        args.out / "depression.asc", orogeny.depression(samples, grid, radius_km), crs
    )


def run_dem(args, grid, crs):
    heights = dem.build(
        args.phase,
        args.out,
        grid,
        args.gravity,
        args.range,
        args.seed,
        args.initial_age,
        args.asc,
        crs,
        aoi(args),
        None if args.continents is None else polygons(args.continents),
        args.fresh,
    )
    print(
        "elevation {:.0f}..{:.0f} m, land {:.1%} of cells".format(
            heights.min(), heights.max(), (heights > 0).mean()
        )
    )


def run_climate(args, grid, crs):
    settings = tuning(args.set)
    if args.planet is None:
        raise SystemExit("climate needs --planet, the planet.json shamash-core writes")
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    summary = climate.build(
        read_png16(args.phase, *args.range), planet, grid, args.out, crs, settings
    )
    print(json.dumps(summary))


def tuning(pairs, known=climate.TUNING) -> dict:
    out = {}
    for pair in pairs or ():
        key, _, value = pair.partition("=")
        if key not in known:
            raise SystemExit("--set takes {}, not {!r}".format(", ".join(known), key))
        try:
            out[key] = float(value)
        except ValueError:
            raise SystemExit("--set {} needs a number, not {!r}".format(key, value))
    return out


def run_hydrology(args, grid, crs):
    if args.planet is None:
        raise SystemExit(
            "hydrology needs --planet, the climate/planet.json beside the climate it reads"
        )
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    heights = read_png16(args.phase, *args.range)
    summary = hydrology.build(
        heights,
        args.planet.parent,
        planet,
        Grid(180 / heights.shape[0]),
        args.out,
        args.map_width,
        args.river_discharge,
        crs,
        aoi(args),
    )
    print(json.dumps(summary))


def run_erosion(args, grid, crs):
    if args.planet is None:
        raise SystemExit(
            "erosion needs --planet, the climate/planet.json beside the climate it reads"
        )
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    heights = read_png16(args.phase, *args.range)
    settings = {
        "duration": args.duration,
        "erodibility": args.erodibility,
        "deposition": args.deposition,
        "glacial": args.glacial,
        "steps": args.steps,
    }
    summary = erosion.build(
        heights,
        args.planet.parent,
        planet,
        Grid(180 / heights.shape[0]),
        args.out,
        settings,
        tuple(args.range),
        aoi(args),
    )
    print(json.dumps(summary))


def aoi(args) -> list | None:
    return None if args.aoi is None else polygons(args.aoi)


def polygons(path: Path) -> list:
    found = []
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        geometry = feature["geometry"]
        if geometry["type"] == "Polygon":
            found.append(geometry["coordinates"])
        elif geometry["type"] == "MultiPolygon":
            found.extend(geometry["coordinates"])
        else:
            raise SystemExit("{}: {} is not a polygon".format(path, geometry["type"]))
    return found


def run_deserts(args, grid, crs):
    if args.planet is None:
        raise SystemExit(
            "deserts needs --planet, the climate/planet.json beside the climate it reads"
        )
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    heights = read_png16(args.phase, *args.range)
    summary = deserts.build(
        heights,
        args.planet.parent,
        planet,
        Grid(180 / heights.shape[0]),
        args.out,
        aoi(args),
    )
    print(json.dumps(summary))


def run_settlements(args, grid, crs):
    if args.planet is None or args.input is None:
        raise SystemExit(
            "settlements needs --planet, the climate/planet.json beside the climate "
            "it reads, and --input, the networks/input.json shamash-core writes"
        )
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    given = json.loads(args.input.read_text(encoding="utf-8"))
    summary = settlements.build(
        read_png16(args.phase, *args.range),
        args.planet.parent,
        planet,
        args.out,
        given["settings"],
        given["fixed"],
        given["rivers"] and Path(given["rivers"]),
        given["lakes"] and Path(given["lakes"]),
        given["objects"],
        given.get("area"),
    )
    print(json.dumps(summary))


def run_networks(args, grid, crs):
    if args.planet is None or args.input is None:
        raise SystemExit(
            "networks needs --planet and --input, as settlements does, and the "
            "cities.geojson settlements wrote into OUT"
        )
    summary = networks.build(
        read_png16(args.phase, *args.range),
        args.planet.parent,
        json.loads(args.planet.read_text(encoding="utf-8")),
        args.out,
        json.loads(args.input.read_text(encoding="utf-8")),
    )
    print(json.dumps(summary))


def run_lights(args, grid, crs):
    if args.planet is None:
        raise SystemExit("lights needs --planet, for the body's radius")
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    print(json.dumps(lights.build(args.phase, args.map_width, planet["radius"])))


def run_texture(args, grid, crs):
    if args.planet is None:
        raise SystemExit(
            "texture needs --planet, the climate/planet.json beside the climate it reads"
        )
    summary = texture.build(
        read_png16(args.phase, *args.range),
        args.range,
        args.planet.parent,
        args.water,
        args.map_width,
        json.loads(args.planet.read_text(encoding="utf-8")),
        tuning(args.set, texture.SETTINGS),
        args.out,
    )
    print(json.dumps(summary))


def run_plates(args, grid, crs):
    if args.planet is None:
        raise SystemExit("plates needs --planet, the plates.json shamash-core writes")
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    result = plates.generate(planet, grid, args.seed)
    plates.write(result, args.phase, args.phase, grid, crs)
    print(json.dumps(plates.summary(result)))


def run_reconstruct(args, grid, crs):
    reconstruction.build(args.phase, overwrite=args.overwrite)


VERBS = {
    "reconstruct": run_reconstruct,
    "climate": run_climate,
    "hydrology": run_hydrology,
    "erosion": run_erosion,
    "deserts": run_deserts,
    "settlements": run_settlements,
    "networks": run_networks,
    "lights": run_lights,
    "texture": run_texture,
    "plates": run_plates,
    "seafloor": run_seafloor,
    "history": run_history,
    "boundaries": run_boundaries,
    "orogeny": run_orogeny,
    "dem": run_dem,
}


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="orogen",
        description="One verb per algorithm, each reading a shamash-core "
        "tectonics phase directory and writing ESRI ASCII grids into OUT. "
        "reconstruct writes the phase's own frames (reconstructed/) instead, so takes no "
        "OUT; climate, hydrology, erosion, deserts, settlements and networks read a "
        "dem.png and "
        "--planet planet.json instead of a phase; lights reads the networks "
        "directory settlements and networks wrote; plates generates the first phase's seed into the directory given, from "
        "--planet plates.json.",
    )
    parser.add_argument("verb", choices=VERBS)
    parser.add_argument(
        "phase",
        type=Path,
        help="a phase directory: in shamash <body>/tectonics/temp while drawn, then "
        "the snapshot the phase ends in, <body>/tectonics/<body>-<years>; for climate, hydrology, erosion, deserts "
        "and settlements, the dem.png to read; for lights, the networks directory; "
        "for plates, the directory to write",
    )
    parser.add_argument("out", type=Path, nargs="?", help="every verb but reconstruct")
    parser.add_argument("--resolution", type=float, default=0.5, help="degrees")
    parser.add_argument(
        "--crs", type=Path, help="a file holding the body's geographic CRS as WKT"
    )
    parser.add_argument(
        "--initial-age",
        type=float,
        default=seafloor.INITIAL_AGE,
        help="Myr, the age of the ocean floor a phase starts with",
    )
    parser.add_argument(
        "--gravity", type=float, default=dem.EARTH_GRAVITY, help="m/s2 of the body"
    )
    parser.add_argument(
        "--range",
        type=float,
        nargs=2,
        default=(-11200.0, 9200.0),
        metavar=("LOW", "HIGH"),
        help="m, the elevation range of the map project (dem.png spans it)",
    )
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--asc", action="store_true", help="dem also writes the float grid, dem.asc"
    )
    parser.add_argument(
        "--planet",
        type=Path,
        help="climate: the body's parameters, climate/planet.json from shamash-core",
    )
    parser.add_argument(
        "--set",
        action="append",
        metavar="KEY=VALUE",
        help="climate: one of {}, overriding its calibrated default; texture: one "
        "of {}".format(", ".join(climate.TUNING), ", ".join(texture.SETTINGS)),
    )
    parser.add_argument(
        "--map-width",
        type=int,
        default=10000,
        help="hydrology: px of the map water.png is drawn for",
    )
    parser.add_argument(
        "--water", type=Path, help="texture: hydrology's water.png, at the map's width"
    )
    parser.add_argument(
        "--river-discharge",
        type=float,
        default=50.0,
        help="hydrology: m3/s from which a channel is a river",
    )
    parser.add_argument("--duration", type=float, default=2.0, help="erosion: Myr")
    parser.add_argument(
        "--erodibility", type=float, default=1.0, help="erosion: times the calibrated K"
    )
    parser.add_argument(
        "--deposition",
        type=float,
        default=1.0,
        help="erosion: G, the deposition coefficient",
    )
    parser.add_argument(
        "--glacial",
        type=float,
        default=2.0,
        help="erosion: glacial over fluvial erodibility",
    )
    parser.add_argument("--steps", type=int, default=10, help="erosion: time steps")
    parser.add_argument(
        "--aoi",
        type=Path,
        help="dem, erosion, hydrology, deserts: a GeoJSON of lon/lat polygons, the "
        "area to work in; erosion and dem change only there, tapered inwards over "
        "{:g} km, and hydrology and deserts keep OUT's earlier results outside "
        "it".format(AREA_TAPER),
    )
    parser.add_argument(
        "--continents",
        type=Path,
        help="dem: a GeoJSON of lon/lat polygons, the land instead of the phase's "
        "continents at 0 Ma; the boundaries stay the phase's",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="dem with --aoi: a new DEM, the area's terrain at sea level elsewhere, "
        "instead of the area blended into the DEM already in OUT",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="settlements and networks: networks/input.json (settings, fixed "
        "cities, rivers, lakes)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="reconstruct replaces the phase's snapshots",
    )
    args = parser.parse_args(argv)
    if args.out is None and args.verb not in ("reconstruct", "plates", "lights"):
        parser.error("{} writes into OUT; give one".format(args.verb))
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    crs = args.crs.read_text(encoding="utf-8") if args.crs else None
    started = time.perf_counter()
    VERBS[args.verb](args, Grid(args.resolution), crs)
    print("{} took {:.1f} s".format(args.verb, time.perf_counter() - started))
    return 0
