from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import shamash as sh


def add_common_args(parser, suppress: bool = False) -> None:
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

    map_verb = verbs.add_parser(
        "map",
        help="Make and update map templates for a body and its moons.",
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

    grid = actions.add_parser(
        "grid",
        help="Redraw the grid layers of a map project.",
        description="Reload the world map.yml names and redraw the grid of "
        "every template, e.g. after setting axial_tilt. Each SVG is copied "
        "to map.svg.bak first.",
    )
    grid.add_argument("directory", metavar="DIRECTORY", type=Path)
    add_common_args(grid, suppress=True)

    georef = actions.add_parser(
        "georef",
        help="Georeference the exported map.png of each body for GDAL/QGIS.",
        description="For every DIRECTORY/<id>/map.png, write map.pgw (where "
        "it lies) and map.png.aux.xml (its CRS). The size is read from the "
        "PNG, so export at any resolution. Rerun after the world's radius "
        "changes.",
    )
    georef.add_argument("directory", metavar="DIRECTORY", type=Path)
    add_common_args(georef, suppress=True)

    qgis = actions.add_parser(
        "qgis",
        help="Write the data and script that build a QGIS project per body.",
        description="Write DIRECTORY/qgis/project.json and build_project.py. "
        "Run the script with QGIS's Python to get one .qgz per body; shamash "
        "itself never imports QGIS.",
    )
    qgis.add_argument("directory", metavar="DIRECTORY", type=Path)
    add_common_args(qgis, suppress=True)

    layers = actions.add_parser(
        "layers",
        help="Add the channel layers a project's templates lack, and rewrite export.sh.",
        description="Give every template the hidden, unlocked channel layers "
        "(height, water, night, clouds) it does not have yet, and rewrite "
        "DIRECTORY/export.sh, which exports map.png and one PNG per channel "
        "through Inkscape. Painted layers are left alone.",
    )
    layers.add_argument("directory", metavar="DIRECTORY", type=Path)
    add_common_args(layers, suppress=True)

    blender = actions.add_parser(
        "blender",
        help="Write the data and script that build a Blender scene of the system.",
        description="Write DIRECTORY/blender/scene.json and build_scene.py: the "
        "planet, its moons and its star's light at the planet's vernal "
        "equinox, at true scale. Run `blender -b --python-exit-code 1 -P "
        "blender/build_scene.py` "
        "to get scene.blend; shamash itself never imports bpy.",
    )
    blender.add_argument("directory", metavar="DIRECTORY", type=Path)
    add_common_args(blender, suppress=True)
    return parser.parse_args(argv)


def parse_values(pairs: Sequence[str]) -> dict:
    values = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise ValueError("--set expects KEY=VALUE, got {!r}".format(pair))
        values[key.strip()] = value
    return values


def run(args: argparse.Namespace) -> None:
    sh.services.BaseService().run(
        export_path=args.export,
        input_path=args.worldfile,
        initialize_path=args.init,
        print_world=args.print_world,
        fmt=args.format,
    )


def create(args: argparse.Namespace) -> None:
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
    return [
        flag
        for flag, given in (
            ("-e", args.export),
            ("-i", args.init),
            ("-p", args.print_world),
            ("-f", args.format != "yaml"),
        )
        if given
    ]


def crs(args: argparse.Namespace) -> None:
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
    def run_action(args: argparse.Namespace) -> None:
        if args.worldfile:
            raise ValueError(
                "map {} takes no -w: the project's map.yml names its world".format(
                    args.map_action
                )
            )
        world = sh.services.cartography.read_manifest(args.directory)["world"]
        with sh.god.scope():
            sh.services.Worldloader().load(
                world or sh.services.BaseService.default_world_path()
            )
            action(args.directory)

    return run_action


MAP_ACTIONS = {
    "init": map_init,
    "grid": in_project_world(
        lambda directory: sh.services.CartographyService().update_grids(directory)
    ),
    "layers": in_project_world(
        lambda directory: sh.services.CartographyService().add_layers(directory)
    ),
    "georef": in_project_world(
        lambda directory: sh.services.CartographyService().georef(directory)
    ),
    "qgis": in_project_world(
        lambda directory: sh.services.CartographyService().write_qgis(directory)
    ),
    "blender": in_project_world(
        lambda directory: sh.services.SceneService().write_blender(directory)
    ),
}


def map_verb(args: argparse.Namespace) -> None:
    ignored = world_output_flags(args)
    if ignored:
        raise ValueError(
            "map writes into its project directory and takes no {}".format(
                ", ".join(ignored)
            )
        )
    MAP_ACTIONS[args.map_action](args)


VERBS = {"create": create, "crs": crs, "map": map_verb}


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
        sh.logger.exception("EXIT FAILED")
        return 1
