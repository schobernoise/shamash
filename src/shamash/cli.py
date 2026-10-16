from __future__ import annotations

import argparse
import shutil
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
        help="The world file to read (default: the seed world, Sol, Earth and "
        "the Moon). With create, also the file it modifies.",
    )
    parser.add_argument(
        "-l",
        "--log",
        action="store_true",
        default=default(False),
        help="Also write the log to settings.log_file.",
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
    """Parse CLI args: the flags, and optionally one verb. A bare `shamash`
    has nothing to do, so it prints the help and sets `args.helped`; `-w`
    alone still loads (and so checks) a world."""
    parser = argparse.ArgumentParser(prog="shamash")
    add_common_args(parser)
    verbs = parser.add_subparsers(dest="verb")

    new = verbs.add_parser(
        "new",
        help="Start a world file from the seed world.",
        description="Copy the seed world (Sol, Earth and the Moon) to PATH, "
        "to edit into your own world and pass to other commands with -w.",
    )
    new.add_argument("path", metavar="PATH", type=Path)
    new.add_argument(
        "-y", "--yes", action="store_true", help="Overwrite PATH without asking."
    )
    add_common_args(new, suppress=True)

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

    map_verb = verbs.add_parser(
        "map",
        help="Build a map project: templates, QGIS, Blender, tectonics, terrain, climate.",
        description="A map project is a directory holding an equirectangular "
        "Inkscape template per body. shamash owns the locked layers it draws "
        "and may redraw them; every other layer is yours.",
    )
    add_common_args(map_verb, suppress=True)
    actions = map_verb.add_subparsers(
        dest="map_action", metavar="ACTION", required=True
    )

    init = actions.add_parser(
        "init",
        help="Start a map project for a body and its moons.",
        description="Write DIRECTORY/<id>/map.svg for ENTITY_ID and each of "
        "its moons, plus DIRECTORY/map.yml naming the world they came from "
        "(-w, or the seed world). DIRECTORY must be empty or not exist.",
    )
    init.add_argument("entity_id", metavar="ENTITY_ID", help="Usually a Planet.")
    init.add_argument("directory", metavar="DIRECTORY", type=Path)
    init.add_argument(
        "--width",
        type=int,
        default=10000,
        metavar="PX",
        help="Long edge of the body's template, in pixels (default 10000).",
    )
    init.add_argument(
        "--moon-width",
        type=int,
        default=4096,
        metavar="PX",
        help="Long edge of each moon's template, in pixels (default 4096).",
    )
    init.add_argument(
        "--major", type=float, default=30.0, metavar="DEG", help="Major grid spacing."
    )
    init.add_argument(
        "--minor", type=float, default=10.0, metavar="DEG", help="Minor grid spacing."
    )
    add_common_args(init, suppress=True)

    refresh = actions.add_parser(
        "refresh",
        help="Bring the templates up to date with the world and this shamash.",
        description="Redraw the layers shamash owns in every template (grid, "
        "tropics, moon tracks, the tectonics guide), add any channel layer a "
        "template lacks, and rewrite export.sh and setup.sh. Run it after "
        "changing the world (axial_tilt, a moon's orbit) or updating shamash. "
        "Each SVG is copied to map.svg.bak first; your layers are left alone.",
    )
    refresh.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(refresh, suppress=True)

    georeference = actions.add_parser(
        "georeference",
        help="Place the exported PNGs on the body's sphere, for GDAL and QGIS.",
        description="For every DIRECTORY/<id>/map.png, write map.pgw (where "
        "it lies) and map.png.aux.xml (its CRS). The size is read from the "
        "PNG, so export at any resolution. Rerun after the world's radius "
        "changes.",
    )
    georeference.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(georeference, suppress=True)

    qgis = actions.add_parser(
        "qgis",
        help="Write the data and script that build a QGIS project per body.",
        description="Write DIRECTORY/qgis/project.json and build_project.py. "
        "Run the script with QGIS's Python to get one .qgz per body; shamash "
        "itself never imports QGIS.",
    )
    qgis.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(qgis, suppress=True)

    blender = actions.add_parser(
        "blender",
        help="Write the data and script that build a Blender scene of the system.",
        description="Write DIRECTORY/blender/scene.json and build_scene.py: the "
        "planet, its moons and its star's light at the planet's vernal "
        "equinox, at true scale. Run `blender -b --python-exit-code 1 -P "
        "blender/build_scene.py` "
        "to get scene.blend; shamash itself never imports bpy.",
    )
    blender.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(blender, suppress=True)

    tectonics = actions.add_parser(
        "tectonics",
        help="Reconstruct the plates drawn in QGIS, in the latest tectonics phase.",
        description="Read the plates.gpkg of each body's latest tectonics phase "
        "(plates, one motion arrow per moving plate, continents), turn each "
        "arrow into a rotation about an Euler pole over the body's "
        "tectonics.duration in map.yml, write the phase's gplates/ "
        "(tectonics.json, rotations.rot, the plates and continents as GeoJSON) "
        "and reconstruct it with shamash-orogen: reconstructed/ every "
        "tectonics.step Myr, and next/, the present as a next phase's drawing.",
    )
    tectonics.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(tectonics, suppress=True)

    next_phase = actions.add_parser(
        "next-phase",
        help="Start a new tectonics phase from the end of the latest one.",
        description="For each body whose latest phase (<id>/tectonics/phase-N) "
        "has been reconstructed, start phase-N+1 with that phase's 0 Ma state "
        "as its seed: plates made disjoint, collided continents merged. "
        "qgis/build_project.py turns the seed into the new phase's plates.gpkg, "
        "where the next arrows are drawn.",
    )
    next_phase.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(next_phase, suppress=True)

    terrain = actions.add_parser(
        "terrain",
        help="Build each body's elevation map from its plate tectonics.",
        description="For each body with a reconstructed tectonics phase, build "
        "a global DEM of the latest one's present with shamash-orogen, at the "
        "body's terrain.resolution in map.yml, over its elevation range: "
        "<id>/terrain/dem.png, georeferenced as a height map and linked into "
        "the bottom of the height channel of its map.svg.",
    )
    terrain.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(terrain, suppress=True)

    climate = actions.add_parser(
        "climate",
        help="Build each body's climate from its elevation map and its star.",
        description="For each body with a DEM (`map terrain`) and an atmosphere, "
        "run shamash-orogen's climate model: a seasonal energy balance model "
        "with the body's insolation, greenhouse effect and Bond albedo, Hadley "
        "cells scaled by its rotation, and heuristic rain, on a grid of the "
        "body's climate.resolution in map.yml. Writes <id>/climate/: monthly "
        "temperature and precipitation summaries, Köppen-Geiger classes and "
        "solstice winds, for QGIS.",
    )
    climate.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_common_args(climate, suppress=True)
    args = parser.parse_args(argv)
    args.helped = args.verb is None and not (
        args.export or args.print_world or args.worldfile
    )
    if args.helped:
        parser.print_help()
    return args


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
    """No verb: load the world and export or print it."""
    sh.services.BaseService().run(
        export_path=args.export,
        input_path=args.worldfile,
        print_world=args.print_world,
        fmt=args.format,
    )


def new_world(args: argparse.Namespace) -> None:
    """The `new` verb: a copy of the seed world to edit into your own."""
    flags = world_output_flags(args) + (["-w"] if args.worldfile else [])
    if flags:
        raise ValueError(
            "new copies the seed world to PATH and takes no {}".format(", ".join(flags))
        )
    confirm_overwrite(args.path, args.yes, sh.services.InteractionService({}))
    shutil.copyfile(sh.services.BaseService.default_world_path(), args.path)
    sh.logger.info("Wrote %s, a copy of the seed world", args.path)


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


def world_output_flags(args: argparse.Namespace) -> list:
    """The shared flags that write or reshape the world, where given.

    Every verb's parser inherits them, so a verb that has no use for them
    must refuse them by name: `shamash crs earth -e earth.wkt` quietly
    writing nothing would look like it had worked.
    """
    return [
        flag
        for flag, given in (
            ("-e", args.export),
            ("-p", args.print_world),
            ("-f", args.format != "yaml"),
        )
        if given
    ]


def crs(args: argparse.Namespace) -> None:
    """The `crs` verb: load a world and print one body's CRS. Writes no file.

    The shared world-output flags are refused rather than ignored.
    """
    ignored = world_output_flags(args)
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


def map_init(args: argparse.Namespace) -> None:
    input_path = args.worldfile or sh.services.BaseService.default_world_path()
    with sh.god.scope():
        sh.services.Worldloader().load(input_path)
        sh.services.CartographyService().init_project(
            args.entity_id,
            args.directory,
            world_path=args.worldfile,
            width=args.width,
            moon_width=args.moon_width,
            major=args.major,
            minor=args.minor,
        )


def in_project_world(action):
    """A map action on an existing project: load the world its map.yml
    names, then act. -w is refused -- a second opinion on which world the
    project belongs to could only disagree with the first."""

    def run_action(args: argparse.Namespace) -> None:
        if args.worldfile:
            raise ValueError(
                "map {} takes no -w: the project's map.yml names its world".format(
                    args.map_action
                )
            )
        world = sh.services.cartography.project_world(args.directory)
        with sh.god.scope():
            sh.services.Worldloader().load(
                world or sh.services.BaseService.default_world_path()
            )
            action(args.directory)

    return run_action


MAP_ACTIONS = {
    "init": map_init,
    "refresh": in_project_world(
        lambda directory: sh.services.CartographyService().refresh(directory)
    ),
    "georeference": in_project_world(
        lambda directory: sh.services.CartographyService().georeference_exports(
            directory
        )
    ),
    "qgis": in_project_world(
        lambda directory: sh.services.CartographyService().write_qgis(directory)
    ),
    "blender": in_project_world(
        lambda directory: sh.services.SceneService().write_blender(directory)
    ),
    "tectonics": in_project_world(
        lambda directory: sh.services.TectonicsService().prepare(directory)
    ),
    "terrain": in_project_world(
        lambda directory: sh.services.TerrainService().build(directory)
    ),
    "climate": in_project_world(
        lambda directory: sh.services.ClimateService().build(directory)
    ),
    "next-phase": in_project_world(
        lambda directory: sh.services.TectonicsService().next_phase(directory)
    ),
}


def map_verb(args: argparse.Namespace) -> None:
    """The `map` verb: one action on a map project directory.

    It writes into its project and nowhere else, so the world-output flags
    are refused like crs refuses them.
    """
    ignored = world_output_flags(args)
    if ignored:
        raise ValueError(
            "map writes into its project directory and takes no {}".format(
                ", ".join(ignored)
            )
        )
    MAP_ACTIONS[args.map_action](args)


VERBS = {"new": new_world, "create": create, "crs": crs, "map": map_verb}


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.helped:
        return 0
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
