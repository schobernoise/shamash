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
    parser = argparse.ArgumentParser(prog="shamash")
    add_common_args(parser)
    verbs = parser.add_subparsers(dest="verb")

    new = verbs.add_parser(
        "new",
        help="Start a world file from the seed world, or empty.",
        description="Copy the seed world (Sol, Earth and the Moon) to PATH, "
        "to edit into your own world and pass to other commands with -w; with "
        "--empty, write a world with no entities to build up with create.",
    )
    new.add_argument("path", metavar="PATH", type=Path)
    new.add_argument(
        "--empty", action="store_true", help="Start with no entities at all."
    )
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

    set_verb = verbs.add_parser(
        "set",
        help="Change fields of an entity in a world file.",
        description="Set fields of ENTITY_ID in the world file -w, in place. "
        "Values are SI unless given a unit, as in --set mass=1.0:MSol; an "
        "empty value unsets an optional field. Only the changed fields are "
        "rewritten, in the unit the file already uses for them.",
    )
    set_verb.add_argument("entity_id", metavar="ENTITY_ID", help="the entity to change")
    set_verb.add_argument(
        "--set",
        dest="values",
        action="append",
        required=True,
        metavar="KEY=VALUE",
        help="a field to set. Repeatable.",
    )
    add_common_args(set_verb, suppress=True)

    delete = verbs.add_parser(
        "delete",
        help="Delete an entity from a world file.",
        description="Delete ENTITY_ID from the world file -w, in place, and "
        "take it out of its parents' lists (a planet's moons, a star's "
        "planets and orbits). Refuses while other entities hang off it.",
    )
    delete.add_argument("entity_id", metavar="ENTITY_ID", help="the entity to delete")
    delete.add_argument(
        "--cascade",
        action="store_true",
        help="also delete everything that hangs off it, deepest first",
    )
    add_common_args(delete, suppress=True)

    solve_verb = verbs.add_parser(
        "solve",
        help="Solve one field so a planet reaches a mean temperature.",
        description="Move one field until PLANET's mean surface temperature (the "
        "mean of its perihelion and aphelion values, at sea level) is the "
        "target, by bisection, and write the result into -w in place.",
    )
    solve_verb.add_argument(
        "entity_id", metavar="PLANET", help="the planet to solve for"
    )
    solve_verb.add_argument(
        "--mean-temperature",
        required=True,
        metavar="VALUE:UNIT",
        help="the target, as in 27:C, 300:K or 80:F",
    )
    solve_verb.add_argument(
        "--free",
        required=True,
        choices=sorted(sh.services.SolveService.FREE),
        help="the field that moves: the planet's greenhouse_effect or "
        "albedo_bond, its orbit's semi_major_axis, or its star's mass",
    )
    solve_verb.add_argument(
        "--between",
        metavar="LOW:HIGH",
        help="bounds for the free field, in SI (default: a range per field)",
    )
    solve_verb.add_argument(
        "--dry-run",
        action="store_true",
        help="report the solution without writing it",
    )
    add_common_args(solve_verb, suppress=True)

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
        description="Write DIRECTORY/<id>/inkscape/map.svg for ENTITY_ID and each of "
        "its moons, DIRECTORY/<id>/map.yml per body, and DIRECTORY/world.yml: a copy of -w, "
        "or of the seed world. A project's world is always its world.yml. "
        "DIRECTORY must be empty, not exist, or hold only its world.yml.",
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
        "tropics, moon tracks, the tectonics guide) and add any channel layer a "
        "template lacks. Run it after changing the world (axial_tilt, a moon's "
        "orbit) or updating shamash. An SVG that changes is copied to "
        "map.svg.bak first; your layers are left alone.",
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
        description="Write DIRECTORY/<id>/qgis/project.json and build_project.py "
        "per body. Run a script with QGIS's Python to get its <id>.qgz; shamash "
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

    build = actions.add_parser(
        "build",
        help="Regenerate everything derived from the world, each body's map.yml and the SVGs.",
        description="Run every step in order: the tectonics, the layers, the "
        "terrain, climate, erosion, rivers, sand seas and cities, the Inkscape "
        "export (only maps whose SVG is newer than their PNGs), the "
        "georeferencing, the QGIS projects and the Blender scene. Each step "
        "prints [step/steps] first. Save and close the SVGs in Inkscape "
        "first; the .qgz and scene.blend are rebuilt from scratch. Inkscape, "
        "QGIS's Python and Blender come from PATH, or INKSCAPE, QGIS_PYTHON "
        "and BLENDER.",
    )
    build.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    chosen_steps = build.add_mutually_exclusive_group()
    chosen_steps.add_argument(
        "--layers",
        action="store_true",
        help="only the layers, the export, georeferencing, QGIS and Blender, not the simulations",
    )
    chosen_steps.add_argument(
        "--steps",
        metavar="STEP",
        nargs="+",
        help="only these steps, in the build's order",
    )
    add_common_args(build, suppress=True)

    generate = actions.add_parser(
        "plates",
        help="Generate the plates, their motion and continents from the planet.",
        description="For each body whose world has a Tectonics entity, generate "
        "phase-1's plates, each with its motion, and its continents from the "
        "mantle's convection (shamash-orogen), into <id>/tectonics/phase-1/seed/; "
        "`map qgis` and <id>/qgis/build_project.py then turn them into plates.gpkg to "
        "edit. tectonics.seed and tectonics.resolution in <id>/map.yml choose the "
        "layout and its grid. Refuses where phase-1 is drawn or seeded already.",
    )
    generate.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    generate.add_argument(
        "--overwrite",
        action="store_true",
        help="replace phase-1's drawing (kept as plates.gpkg.bak) or seed",
    )
    add_common_args(generate, suppress=True)

    tectonics = actions.add_parser(
        "tectonics",
        help="Reconstruct the plates drawn in QGIS, in the latest tectonics phase.",
        description="Read the plates.gpkg of each body's latest tectonics phase "
        "(plates, each moving by its direction, speed and spin, and continents), "
        "turn each plate's motion into a rotation about an Euler pole over the body's "
        "tectonics.duration in <id>/map.yml, write the phase's gplates/ "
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
        "as its seed: plates made disjoint, collided continents merged, each "
        "plate still turning as it did. <id>/qgis/build_project.py turns the seed "
        "into the new phase's plates.gpkg, where its motion can be changed.",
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
        "body's terrain.resolution in <id>/map.yml, over its elevation range: "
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
    add_area_argument(terrain, "terrain")
    add_variant_argument(terrain)
    add_common_args(terrain, suppress=True)

    climate = actions.add_parser(
        "climate",
        help="Build each body's climate from its elevation map and its star.",
        description="For each body with a DEM (`map terrain`) and an atmosphere, "
        "run shamash-orogen's climate model: a seasonal energy balance model "
        "with the body's insolation, greenhouse effect and Bond albedo, Hadley "
        "cells scaled by its rotation, and heuristic rain, on a grid of the "
        "body's climate.resolution in <id>/map.yml. Writes <id>/climate/: monthly "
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
    add_variant_argument(climate)
    add_common_args(climate, suppress=True)

    erosion = actions.add_parser(
        "erosion",
        help="Carve each body's terrain by rivers and glaciers, depositing the sediment.",
        description="For each body whose <id>/map.yml erosion.duration is above 0 (Myr), "
        "erode its terrain/dem.png with shamash-orogen: stream power with "
        "deposition (Yuan et al. 2019) for rivers and glaciers (Hergarten 2021), "
        "driven by the climate's runoff and temperature. Writes <id>/erosion/, "
        "links the eroded DEM into the height channel, and rebuilds the climate on "
        "it. erosion.area (or --area) limits it to one feature of <id>/areas.gpkg, "
        "tapered inwards; 0 means everywhere. Off (duration 0) by "
        "default; build.sh runs it after map climate.",
    )
    erosion.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_area_argument(erosion, "erosion")
    add_variant_argument(erosion)
    add_common_args(erosion, suppress=True)

    hydrology = actions.add_parser(
        "hydrology",
        help="Route water over each body's elevation map: rivers and lakes.",
        description="For each body with a DEM (`map terrain`) and a climate (`map "
        "climate`), run shamash-orogen's hydrology: depressions filled by "
        "Priority-Flood, D8 flow, runoff from the climate by the Budyko curve, "
        "lakes from a water balance (spilling, terminal, or salt flats) and "
        "rivers from hydrology.river_discharge m3/s on in <id>/map.yml. Writes "
        "<id>/hydrology/ and links its water.png into the bottom of the water "
        "channel, under what is painted there.",
    )
    hydrology.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_area_argument(hydrology, "hydrology")
    add_variant_argument(hydrology)
    add_common_args(hydrology, suppress=True)

    deserts = actions.add_parser(
        "deserts",
        help="Find each body's sand seas and the dunes its winds would build.",
        description="For each body with a DEM and a climate, run shamash-orogen's "
        "deserts: sand seas where the climate is BWh or BWk on gentle ground lower "
        "than its surroundings, their dune type from the drift-potential ratio of "
        "the solstice winds (Fryberger & Dean 1979) and crests along the trend of "
        "most bedform-normal transport (Rubin & Hunter 1987). Writes <id>/deserts/ "
        "and redraws the owned layers, among them the locked guide layer "
        "'shamash: deserts'.",
    )
    deserts.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_area_argument(deserts, "deserts")
    add_variant_argument(deserts)
    add_common_args(deserts, suppress=True)

    texture = actions.add_parser(
        "texture",
        help="Paint each body's texture from its climate, heights and water.",
        description="For each body with a DEM and a climate, run shamash-orogen's "
        "texture: a colour per Köppen class, rock on high ground, the sea by depth, "
        "rivers and lakes, relief shading and seeded noise, from map.yml's texture "
        "settings. Experimental and not based on real science. Writes "
        "<id>/texture/ and links it under what is painted in map.svg and map.psd.",
    )
    texture.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_variant_argument(texture)
    add_common_args(texture, suppress=True)

    networks = actions.add_parser(
        "networks",
        help="Place each body's cities by how well their land would feed them.",
        description="For each body with a DEM and a climate, run shamash-orogen's "
        "settlements on a 0.25 deg grid: suitability from a cultivable climate "
        "(growing degree days and moisture, after Ramankutty et al. 2002), the "
        "coast, rivers, lakes and gentle ground; Zipf city sizes (networks.cities, "
        ".largest, .zipf in <id>/map.yml), placed largest first by weighted chance, each "
        "keeping a market radius that grows with its size (networks.spacing km "
        "for the largest). Cities drawn in <id>/networks/cities.gpkg (QGIS's "
        "networks group) are kept. Writes <id>/networks/ and redraws the owned "
        "layers, among them the locked guide layer 'shamash: networks'.",
    )
    networks.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    add_area_argument(networks, "networks")
    add_variant_argument(networks)
    add_common_args(networks, suppress=True)

    set_settings = actions.add_parser(
        "set",
        help="Change a body's settings in its <id>/map.yml.",
        description="Set numbers in a body's camera, observer, tectonics, terrain, "
        "climate, hydrology, erosion, deserts or networks settings in <id>/map.yml (an "
        "area is the fid of a feature in <body>/areas.gpkg, 0 for everywhere), checked as every map action checks "
        "them. Only the keys given change; the rest of the file, comments "
        "included, stays as it was.",
    )
    set_settings.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    set_settings.add_argument(
        "--body",
        metavar="ID",
        help="the body whose settings change (default: the mapped planet)",
    )
    set_settings.add_argument(
        "--set",
        dest="values",
        action="append",
        required=True,
        metavar="SECTION.KEY=VALUE",
        help="a number to set, as in --set terrain.resolution=0.2. Repeatable.",
    )
    add_common_args(set_settings, suppress=True)

    variants = actions.add_parser(
        "variants",
        help="List each body's variants of every map step.",
        description="List the variants of terrain, climate, erosion, hydrology, "
        "deserts and networks in each body's <id>/<step>/v<n>/, the chosen one "
        "marked, what each chosen one was made from, and every chosen variant "
        "made from an upstream variant that is no longer chosen.",
    )
    variants.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    variants.add_argument("--body", metavar="ID", help="only this body")
    add_common_args(variants, suppress=True)

    preview = actions.add_parser(
        "preview",
        help="Preview a map step at a coarse resolution.",
        description="Run tectonics, terrain or climate at a fixed coarse "
        "resolution into <id>/<step>/preview/, running the steps before it as "
        "previews too where they are not built. Variants, map.yml and the "
        "Inkscape template are left alone.",
    )
    preview.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    preview.add_argument("step", metavar="STEP", choices=sh.services.previews.STEPS)
    preview.add_argument("--body", metavar="ID", help="the body (default: the planet)")
    add_common_args(preview, suppress=True)

    choose = actions.add_parser(
        "choose",
        help="Choose the variant of a map step that a body uses.",
        description="Save the choice in the body's <id>/map.yml and link the "
        "chosen variants into its map.svg's channels. Every later step, QGIS and "
        "Blender read the chosen variant.",
    )
    choose.add_argument(
        "directory",
        metavar="DIRECTORY",
        type=Path,
        nargs="?",
        default=Path("."),
        help="the map project (default: the current directory)",
    )
    choose.add_argument("step", metavar="STEP", choices=sh.services.variants.STEPS)
    choose.add_argument(
        "number", metavar="N", type=int, help="the variant, as in 2 for v2"
    )
    choose.add_argument(
        "--body",
        metavar="ID",
        help="the body whose choice changes (default: the mapped planet)",
    )
    add_common_args(choose, suppress=True)
    args = parser.parse_args(argv)
    args.helped = args.verb is None and not (
        args.export or args.print_world or args.worldfile
    )
    if args.helped:
        parser.print_help()
    return args


def add_variant_argument(parser) -> None:
    parser.add_argument(
        "--new-variant",
        action="store_true",
        help="first copy each body's chosen variant of this step to the next "
        "number, choose it, and run there",
    )


def add_area_argument(parser, section: str) -> None:
    parser.add_argument(
        "--area",
        action="append",
        metavar="[BODY=]FID",
        help="work only inside the feature FID of <body>/areas.gpkg (QGIS's areas "
        "layer), 0 for everywhere, for this run instead of <id>/map.yml's "
        "{}.area; a bare FID is for the mapped planet. Repeatable.".format(section),
    )


def area_overrides(args: argparse.Namespace) -> dict:
    manifest = sh.services.cartography.read_manifest(args.directory)
    overrides = {}
    for value in args.area or []:
        body_id, equals, fid = value.rpartition("=")
        body_id = body_id if equals else sh.services.cartography.mapped_planet(manifest)
        if body_id not in manifest["bodies"]:
            raise ValueError(
                "--area {}: the project maps {}, not {!r}".format(
                    value, ", ".join(manifest["bodies"]), body_id
                )
            )
        if not fid.isdigit():
            raise ValueError(
                "--area takes a whole-number fid, 0 for everywhere (got {!r})".format(
                    value
                )
            )
        overrides[body_id] = int(fid)
    return overrides


def with_new_variant(step: str, action):

    def run_step(args: argparse.Namespace) -> None:
        if args.new_variant:
            for body_id in sh.services.cartography.read_manifest(args.directory)[
                "bodies"
            ]:
                if sh.services.variants.folder(args.directory, body_id, step).is_dir():
                    sh.services.variants.branch(args.directory, body_id, step)
        action(args)

    return run_step


def with_areas(service):
    return lambda args: in_project_world(
        lambda directory: service().build(directory, area_overrides(args))
    )(args)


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
        print_world=args.print_world,
        fmt=args.format,
    )


def new_world(args: argparse.Namespace) -> None:
    flags = world_output_flags(args) + (["-w"] if args.worldfile else [])
    if flags:
        raise ValueError(
            "new writes a world to PATH and takes no {}".format(", ".join(flags))
        )
    confirm_overwrite(args.path, args.yes, sh.services.InteractionService({}))
    sh.services.BaseService.new_world(args.path, args.empty)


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
        if args.format == "yaml":
            world_file = sh.services.WorldFile(input_path)
            world_file.sync(sh.god.world)
            world_file.check()
            text = world_file.text
        else:
            text = loader.dumps(fmt=args.format)

    confirm_overwrite(destination, args.yes, interaction)
    Path(destination).write_text(text, encoding="utf-8")
    sh.logger.info("Wrote %s", destination)
    if args.print_world:
        sh.utils.helpers.print_highlighted(text, args.format)


def edit_in_place(args: argparse.Namespace, edit) -> None:
    flags = world_output_flags(args)
    if flags:
        raise ValueError(
            "{} edits -w in place and takes no {}".format(args.verb, ", ".join(flags))
        )
    if not args.worldfile:
        raise ValueError("{} needs -w, the world file to change".format(args.verb))
    with sh.god.scope():
        sh.services.Worldloader().load(args.worldfile)
        edit(sh.services.EditService())
        world_file = sh.services.WorldFile(args.worldfile)
        world_file.sync(sh.god.world)
        world_file.save()


def set_fields(args: argparse.Namespace) -> None:
    values = parse_values(args.values)
    edit_in_place(args, lambda service: service.set_fields(args.entity_id, values))


def delete_entity(args: argparse.Namespace) -> None:
    def delete(service) -> None:
        deleted = service.delete(args.entity_id, cascade=args.cascade)
        sh.logger.info("Deleted %s", ", ".join(deleted))

    edit_in_place(args, delete)


def temperature(text: str) -> float:
    number, _, symbol = text.partition(":")
    unit = sh.utils.units.unit_from_symbol(symbol or "K")
    if not isinstance(unit, sh.utils.units.TemperatureUnit):
        raise ValueError(
            "--mean-temperature takes a temperature unit, not {!r}".format(symbol)
        )
    return sh.utils.units.to_si(float(number), unit)


def solve(args: argparse.Namespace) -> None:
    target = temperature(args.mean_temperature)
    bounds = tuple(float(x) for x in args.between.split(":")) if args.between else None

    def change(service) -> None:
        sh.services.SolveService().solve(args.entity_id, target, args.free, bounds)

    if not args.dry_run:
        edit_in_place(args, change)
        return
    with sh.god.scope():
        sh.services.Worldloader().load(
            args.worldfile or sh.services.BaseService.default_world_path()
        )
        change(None)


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
                "map {} takes no -w: a project's world is its world.yml".format(
                    args.map_action
                )
            )
        world = sh.services.cartography.project_world(args.directory)
        with sh.god.scope():
            sh.services.Worldloader().load(world)
            action(args.directory)

    return run_action


def number(text: str):
    try:
        return int(text)
    except ValueError:
        return float(text)


def project_planet(directory: Path) -> str:
    world = sh.services.cartography.project_world(directory)
    with sh.god.scope():
        sh.services.Worldloader().load(world)
        return sh.services.cartography.mapped_planet(
            sh.services.cartography.read_manifest(directory)
        )


def map_set(args: argparse.Namespace) -> None:
    body_id = args.body or project_planet(args.directory)
    sections = {}
    for name, value in parse_values(args.values).items():
        section, dot, key = name.partition(".")
        if not dot:
            raise ValueError("--set expects SECTION.KEY=VALUE, got {!r}".format(name))
        sections.setdefault(section, {})[key] = number(value)
    for section, values in sections.items():
        sh.services.cartography.set_body_settings(
            args.directory, body_id, section, values
        )


def list_variants(args: argparse.Namespace) -> None:
    bodies = sh.services.cartography.read_manifest(args.directory)["bodies"]
    for body_id in [args.body] if args.body else bodies:
        for step in sh.services.variants.STEPS:
            existing = sh.services.variants.numbers(args.directory, body_id, step)
            if not existing:
                continue
            chosen = sh.services.variants.chosen(args.directory, body_id, step)
            made = sh.services.variants.made_from(args.directory, body_id, step)
            print(
                "{} {}: {}{}".format(
                    body_id,
                    step,
                    ", ".join(
                        "v{}{}".format(n, " (chosen)" if n == chosen else "")
                        for n in existing
                    ),
                    (
                        ""
                        if made is None
                        else "; made from "
                        + (
                            ", ".join("{} v{}".format(k, v) for k, v in made.items())
                            or "no variant"
                        )
                    ),
                )
            )
        for mismatch in sh.services.variants.mismatches(args.directory, body_id):
            print("! " + mismatch)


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
    "terrain": with_new_variant(
        "terrain", with_areas(lambda: sh.services.TerrainService())
    ),
    "climate": with_new_variant(
        "climate",
        in_project_world(
            lambda directory: sh.services.ClimateService().build(directory)
        ),
    ),
    "erosion": with_new_variant(
        "erosion", with_areas(lambda: sh.services.ErosionService())
    ),
    "hydrology": with_new_variant(
        "hydrology", with_areas(lambda: sh.services.HydrologyService())
    ),
    "deserts": with_new_variant(
        "deserts", with_areas(lambda: sh.services.DesertService())
    ),
    "networks": with_new_variant(
        "networks", with_areas(lambda: sh.services.NetworkService())
    ),
    "texture": with_new_variant(
        "texture",
        in_project_world(
            lambda directory: sh.services.TextureService().build(directory)
        ),
    ),
    "plates": lambda args: in_project_world(
        lambda directory: sh.services.TectonicsService().generate(
            directory, args.overwrite
        )
    )(args),
    "next-phase": in_project_world(
        lambda directory: sh.services.TectonicsService().next_phase(directory)
    ),
    "build": lambda args: in_project_world(
        lambda directory: sh.services.BuildService().build(
            directory, sh.services.build.LAYERS if args.layers else args.steps
        )
    )(args),
    "set": map_set,
    "variants": list_variants,
    "preview": lambda args: in_project_world(
        lambda directory: sh.services.previews.preview(
            directory,
            args.body
            or sh.services.cartography.mapped_planet(
                sh.services.cartography.read_manifest(directory)
            ),
            args.step,
        )
    )(args),
    "choose": lambda args: sh.services.variants.choose(
        args.directory,
        args.body or project_planet(args.directory),
        args.step,
        args.number,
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


VERBS = {
    "new": new_world,
    "create": create,
    "set": set_fields,
    "delete": delete_entity,
    "solve": solve,
    "crs": crs,
    "map": map_verb,
}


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
        sh.logger.exception("EXIT FAILED")
        return 1
