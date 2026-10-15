"""`orogen VERB PHASE OUT`: one verb per algorithm, each reading a shamash-core
tectonics phase directory and writing ESRI ASCII grids into OUT."""

import argparse
import time
from pathlib import Path

from orogen import history, seafloor
from orogen.grid import Grid


def run_seafloor(args, grid, crs):
    ages = seafloor.age(args.phase, grid, args.initial_age)
    grid.write(args.out / "seafloor_age.asc", ages, crs)
    grid.write(args.out / "seafloor_depth.asc", -seafloor.depth(ages), crs)


def run_history(args, grid, crs):
    overlap, gap = history.footprint(args.phase, grid)
    grid.write(args.out / "overlap_myr.asc", overlap, crs)
    grid.write(args.out / "gap_myr.asc", gap, crs)


VERBS = {"seafloor": run_seafloor, "history": run_history}


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="orogen", description=__doc__)
    parser.add_argument("verb", choices=VERBS)
    parser.add_argument("phase", type=Path, help="<body>/tectonics/phase-N")
    parser.add_argument("out", type=Path)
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
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    crs = args.crs.read_text(encoding="utf-8") if args.crs else None
    started = time.perf_counter()
    VERBS[args.verb](args, Grid(args.resolution), crs)
    print("{} took {:.1f} s".format(args.verb, time.perf_counter() - started))
    return 0
