from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import shamash as sh


def add_common_args(parser, suppress: bool = False) -> None:
    """The flags that mean the same thing with or without a verb.

    They are added to the top-level parser *and* to each verb's parser, so
    `shamash -w w.yml create Orbit sol` and `shamash create Orbit sol -w
    w.yml` both work. The verb's copy uses SUPPRESS defaults: a subparser
    writes its defaults over whatever the top-level parser already put in
    the namespace, so a real default there would silently discard a flag
    given before the verb -- the classic argparse trap.
    """
    default = (lambda value: argparse.SUPPRESS) if suppress else (lambda value: value)
    parser.add_argument(
        "-e",
        "--export",
        metavar="PATH",
        default=default(None),
        help="Export the loaded world to PATH in the selected format.",
    )
    parser.add_argument(
        "-w",
        "--worldfile",
        metavar="PATH",
        default=default(None),
        help="Input Path of a World YAML File. With a verb, also the file "
        "the verb modifies.",
    )
    parser.add_argument(
        "-i",
        "--init",
        metavar="PATH",
        default=default(None),
        help="Input Path of a new World YAML file to initialize.",
    )
    parser.add_argument(
        "-l",
        "--log",
        action="store_true",
        default=default(False),
        help="Also log to the logfile specified in settings (core.config.settings.log_file).",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=sh.services.formats.FORMATS,
        default=default("yaml"),
        help="Output notation for -e and -p. csv is a flat row per scalar "
        "and does not reload with -w; yaml and json do.",
    )
    parser.add_argument(
        "-p",
        "--print",
        dest="print_world",
        action="store_true",
        default=default(False),
        help="Print the loaded world to stdout, identical to -e output.",
    )


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse CLI args: the flags, and optionally one verb."""
    parser = argparse.ArgumentParser(prog="shamash")
    add_common_args(parser)
    verbs = parser.add_subparsers(dest="verb")

    create = verbs.add_parser(
        "create",
        help="Create one entity and hang it off an existing one.",
        description="Create one entity of TYPE on PARENT_ID. Required "
        "fields not given with --set are asked for. The result is written "
        "back to -w, or to -e when given.",
    )
    create.add_argument("entity_type", metavar="TYPE", help="Star, Planet, Orbit, ...")
    create.add_argument(
        "parent_id",
        metavar="PARENT_ID",
        nargs="?",
        default=None,
        help="Id of the entity to hang it off. A Star has no parent and " "takes none.",
    )
    create.add_argument(
        "--id",
        dest="entity_id",
        default=None,
        help="Id for the new entity (default: the next free <type>_<n>).",
    )
    create.add_argument(
        "--set",
        dest="values",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Set a field instead of being asked for it. Values are SI "
        "unless given a unit, as in --set mass=1.0:MSol. Repeatable.",
    )
    create.add_argument(
        "--answer",
        dest="answers",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="Answer a question up front instead of being prompted, as in "
        "--answer strategy=add. Repeatable; what is left over is asked.",
    )
    create.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Overwrite the destination file without asking.",
    )
    add_common_args(create, suppress=True)

    crs = verbs.add_parser(
        "crs",
        help="Print a coordinate reference system for a body's surface.",
        description="Print WKT2:2019 for a sphere of ENTITY_ID's radius, "
        "for QGIS, GDAL or pyproj. Read-only; redirect stdout to keep it. "
        "PROJ guesses the celestial body from the radius and treats one of "
        "roughly 6,330-6,423 km as Earth, so a world that size will "
        "transform to WGS 84 without complaint.",
    )
    crs.add_argument("entity_id", metavar="ENTITY_ID", help="A Star, Planet or Moon.")
    crs.add_argument(
        "--projection",
        choices=sh.services.cartography.PROJECTIONS,
        default="geographic",
        help="geographic is latitude/longitude; the rest are projected, in metres.",
    )
    crs.add_argument(
        "--central-meridian",
        type=float,
        default=0.0,
        metavar="DEG",
        help="Longitude of the projection's origin. The polar projections "
        "refuse anything but 0.",
    )
    add_common_args(crs, suppress=True)
    return parser.parse_args(argv)


def parse_values(pairs: Sequence[str]) -> dict:
    """`--set mass=1.0:MSol` into {"mass": "1.0:MSol"}.

    The value stays text; `CreateService._coerce` reads the field's own
    metadata to interpret it, so --set and a prompted answer go through
    exactly the same conversion.
    """
    values = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise ValueError("--set expects KEY=VALUE, got {!r}".format(pair))
        values[key.strip()] = value
    return values


def run(args: argparse.Namespace) -> None:
    """No verb: load, and optionally initialize/export/print."""
    sh.services.BaseService().run(
        export_path=args.export,
        input_path=args.worldfile,
        initialize_path=args.init,
        print_world=args.print_world,
        fmt=args.format,
    )


def create(args: argparse.Namespace) -> None:
    """The `create` verb: load a world, add one entity, write it back.

    Unlike a plain run this *modifies a file*, so it refuses to guess which
    one. Without -w the input is the seed world inside the installed
    package, and writing there would edit the world every future run starts
    from.
    """
    destination = args.export or args.worldfile
    if destination is None:
        raise ValueError("create needs -w (the file to modify) or -e (where to write)")
    if args.format == "csv":
        raise ValueError("create cannot write csv: it does not reload as a world")

    interaction = sh.services.InteractionService(parse_values(args.answers))
    input_path = args.worldfile or sh.services.BaseService.default_world_path()
    with sh.god.scope():
        loader = sh.services.Worldloader()
        loader.load(input_path)
        sh.services.CreateService(ask=interaction.ask).create(
            args.entity_type,
            args.parent_id,
            values=parse_values(args.values),
            entity_id=args.entity_id,
        )
        text = loader.dumps(fmt=args.format)

    confirm_overwrite(destination, args.yes, interaction)
    Path(destination).write_text(text, encoding="utf-8")
    sh.logger.info("Wrote %s", destination)
    if args.print_world:
        sh.utils.helpers.print_highlighted(text, args.format)


def confirm_overwrite(destination, yes: bool, interaction) -> None:
    """Ask before replacing a file that already exists.

    Routed through the interaction service rather than a bare input(), so a
    piped or scripted run refuses instead of silently rewriting a world --
    `ask` is the one place that knows there is no terminal to ask at.
    """
    if yes or not Path(destination).exists():
        return
    answer = interaction.ask(
        [
            {
                "name": "overwrite",
                "question": "'{}' already exists.".format(destination),
                "options": {"overwrite": "overwrite it", "abort": "leave it alone"},
            }
        ]
    )["overwrite"]
    if answer != "overwrite":
        raise ValueError("aborted: '{}' was left alone".format(destination))


def crs(args: argparse.Namespace) -> None:
    """The `crs` verb: load a world and print one body's CRS. Writes no file.

    The shared world-output flags are refused rather than ignored: they
    arrive with every verb's parser, and `shamash crs earth -e earth.wkt`
    quietly writing nothing would look like it had worked.
    """
    ignored = [
        flag
        for flag, given in (
            ("-e", args.export),
            ("-i", args.init),
            ("-p", args.print_world),
            ("-f", args.format != "yaml"),
        )
        if given
    ]
    if ignored:
        raise ValueError(
            "crs prints WKT to stdout and takes no {}; redirect stdout to "
            "keep it".format(", ".join(ignored))
        )
    input_path = args.worldfile or sh.services.BaseService.default_world_path()
    with sh.god.scope():
        sh.services.Worldloader().load(input_path)
        wkt = sh.services.CartographyService().crs(
            args.entity_id, args.projection, args.central_meridian
        )
    sh.utils.helpers.print_highlighted(wkt + "\n", "text")


VERBS = {"create": create, "crs": crs}


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    sh.settings.log_to_file = args.log
    sh.utils.configure_logging()

    try:
        sh.logger.info(
            "Starting %s v%s", sh.settings.app_name, sh.settings.get_version()
        )

        VERBS.get(args.verb, run)(args)

        sh.logger.info("EXIT SUCCESSFUL")
        return 0
    except Exception:
        # Without this the CLI exits 1 with no output at all — no stdout, no
        # log line, no traceback — and every failure inside run() looks
        # identical. Goes to stderr, so `shamash -p > world.yml` stays clean.
        sh.logger.exception("EXIT FAILED")
        return 1
