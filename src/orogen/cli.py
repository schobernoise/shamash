import json

import argparse
import time
from collections import Counter
from pathlib import Path

from orogen import (
    boundaries,
    climate,
    dem,
    history,
    orogeny,
    phase,
    reconstruction,
    seafloor,
)
from orogen.grid import Grid, read_png16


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
    radius_km = phase.settings(args.phase)["radius"] / 1000
    grid.write(args.out / "relief.asc", orogeny.relief(samples, grid, radius_km), crs)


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
    )
    print(
        "elevation {:.0f}..{:.0f} m, land {:.1%} of cells".format(
            heights.min(), heights.max(), (heights > 0).mean()
        )
    )


def run_climate(args, grid, crs):
    if args.planet is None:
        raise SystemExit("climate needs --planet, the planet.json shamash-core writes")
    planet = json.loads(args.planet.read_text(encoding="utf-8"))
    summary = climate.build(
        read_png16(args.phase, *args.range), planet, grid, args.out, crs
    )
    print(json.dumps(summary))


def run_reconstruct(args, grid, crs):
    reconstruction.build(args.phase, overwrite=args.overwrite)


VERBS = {
    "reconstruct": run_reconstruct,
    "climate": run_climate,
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
        "reconstruct writes the phase's own snapshots instead, so takes no "
        "OUT; climate reads a dem.png and --planet planet.json instead of a "
        "phase.",
    )
    parser.add_argument("verb", choices=VERBS)
    parser.add_argument(
        "phase",
        type=Path,
        help="<body>/tectonics/phase-N; for climate, the dem.png to read",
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
        "--overwrite",
        action="store_true",
        help="reconstruct replaces the phase's snapshots",
    )
    args = parser.parse_args(argv)
    if args.out is None and args.verb != "reconstruct":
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
