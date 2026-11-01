from __future__ import annotations

import hashlib
import json
import math
import os
import shlex
import shutil
import struct
import sys
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

import ruamel.yaml
import yaml

import shamash as sh

from shamash.services.cartography import samples

PROJECTIONS = (
    "geographic",
    "equirectangular",
    "north-polar",
    "south-polar",
    "sinusoidal",
    "mollweide",
    "transverse-mercator",
)

MANIFEST = "map.yml"
MANIFEST_WIDTH = 4096
EXPORT_SCRIPT = "export.sh"
BUILD_SCRIPT = "build.sh"
OLD_BUILD_SCRIPT = "setup.sh"
SCRIPT_HEADER = (
    "# Written by `shamash map init` and `map refresh`; rerun either to regenerate."
)

ELEVATION_RANGE = (-11200.0, 9200.0)

CAMERA = {"lat": 0.0, "lon": 0.0, "distance": 3.0}

OBSERVER = {"lat": 0.0, "lon": 0.0, "azimuth": 90.0}

TECTONICS = {"duration": 200.0, "step": 10.0, "seed": 0, "resolution": 1.0}

TERRAIN = {"resolution": 0.1, "seed": 0, "area": 0, "continents": 0}

CLIMATE = {
    "resolution": 1.0,
    "itcz_reach": 1.0,
    "dry_damping": 0.5,
    "rainfall": 3.7,
    "humidity": 0.8,
    "inland_scale": 3000.0,
    "mixed_layer": 50.0,
}

WHOLE_CELL_RESOLUTIONS = tuple(n / 100 for n in range(1, 501) if 18000 % n == 0)

HYDROLOGY = {"river_discharge": 50.0, "area": 0}

DESERTS = {"area": 0}

EROSION = {
    "duration": 0.0,
    "erodibility": 1.0,
    "deposition": 1.0,
    "glacial": 2.0,
    "steps": 10,
    "area": 0,
}

CITY_RADIUS = (0.12, 0.6)
OBJECT_SIZE = 0.15

ROAD_STYLES = (
    ("lane", "fill:none;stroke:#2a5a9a;stroke-width:0.05;stroke-dasharray:0.3,0.2"),
    ("track", "fill:none;stroke:#8a6a4a;stroke-width:0.04"),
    ("road", "fill:none;stroke:#a0522d;stroke-width:0.08"),
    ("highway", "fill:none;stroke:#8a2a1a;stroke-width:0.14"),
)

NETWORKS = {
    "cities": 100,
    "largest": 1000000.0,
    "zipf": 1.0,
    "spacing": 300.0,
    "seed": 0,
    "navigable": 500.0,
    "sea_lanes": 1,
    "area": 0,
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_ALPHA_CHANNELS = {4: 2, 6: 4}

APPS = Path(sh.__file__).resolve().parent / "apps"


class _Bare(str):
    pass


_DEGREE = ("ANGLEUNIT", "degree", 0.0174532925199433)
_METRE = ("LENGTHUNIT", "metre", 1)
_UNITY = ("SCALEUNIT", "unity", 1)


def _parameter(name, value, unit, epsg_code):
    return ("PARAMETER", name, value, unit, ("ID", "EPSG", epsg_code))


def _conversion(projection: str, central_meridian: float):
    clon = _parameter("Longitude of natural origin", central_meridian, _DEGREE, 8802)
    false_origin = (
        _parameter("False easting", 0, _METRE, 8806),
        _parameter("False northing", 0, _METRE, 8807),
    )
    epsg, proj = ("ID", "EPSG"), ("ID", "PROJ")
    method_and_parameters = {
        "equirectangular": (
            "Equirectangular, clon = {:g}",
            ("METHOD", "Equidistant Cylindrical", (*epsg, 1028)),
            (_parameter("Latitude of 1st standard parallel", 0, _DEGREE, 8823), clon),
        ),
        "north-polar": (
            "North Polar",
            ("METHOD", "Polar Stereographic (variant A)", (*epsg, 9810)),
            (
                _parameter("Latitude of natural origin", 90, _DEGREE, 8801),
                clon,
                _parameter("Scale factor at natural origin", 1, _UNITY, 8805),
            ),
        ),
        "south-polar": (
            "South Polar",
            ("METHOD", "Polar Stereographic (variant A)", (*epsg, 9810)),
            (
                _parameter("Latitude of natural origin", -90, _DEGREE, 8801),
                clon,
                _parameter("Scale factor at natural origin", 1, _UNITY, 8805),
            ),
        ),
        "sinusoidal": (
            "Sinusoidal, clon = {:g}",
            ("METHOD", "Sinusoidal", (*proj, "SINUSOIDAL")),
            (clon,),
        ),
        "mollweide": (
            "Mollweide, clon = {:g}",
            ("METHOD", "Mollweide", (*proj, "MOLLWEIDE")),
            (clon,),
        ),
        "transverse-mercator": (
            "Transverse Mercator, clon = {:g}",
            ("METHOD", "Transverse Mercator", (*epsg, 9807)),
            (
                _parameter("Latitude of natural origin", 0, _DEGREE, 8801),
                clon,
                _parameter("Scale factor at natural origin", 1, _UNITY, 8805),
            ),
        ),
    }
    name, method, parameters = method_and_parameters[projection]
    return (
        "CONVERSION",
        name.format(central_meridian),
        method,
        *parameters,
        *false_origin,
    )


def _axis(name, direction, order, unit, meridian=None):
    qualifier = () if meridian is None else (("MERIDIAN", meridian, _DEGREE),)
    return ("AXIS", name, _Bare(direction), *qualifier, ("ORDER", order), unit)


def _projected_axes(projection: str):
    if projection == "north-polar":
        return (
            _axis("easting (X)", "south", 1, _METRE, meridian=90),
            _axis("northing (Y)", "south", 2, _METRE, meridian=180),
        )
    if projection == "south-polar":
        return (
            _axis("(E)", "north", 1, _METRE, meridian=90),
            _axis("(N)", "north", 2, _METRE, meridian=0),
        )
    return (_axis("(E)", "east", 1, _METRE), _axis("(N)", "north", 2, _METRE))


def _wkt(node, indent: int = 0) -> str:
    keyword, *args = node
    pad = "\n" + " " * (indent + 4)
    parts = []
    for arg in args:
        if isinstance(arg, tuple):
            parts.append(pad + _wkt(arg, indent + 4))
        elif isinstance(arg, _Bare):
            parts.append(arg)
        elif isinstance(arg, str):
            parts.append('"{}"'.format(arg.replace('"', '""')))
        else:
            parts.append(repr(arg))
    return "{}[{}]".format(keyword, ",".join(parts))


def surface_types() -> list:
    return sorted(
        name
        for name, cls in sh.models.ENTITY_TYPES.items()
        if sh.utils.provides(cls, "radius")
    )


class CartographyService:

    def crs(
        self,
        entity_id: str,
        projection: str = "geographic",
        central_meridian: float = 0.0,
    ) -> str:
        if projection not in PROJECTIONS:
            raise sh.core.exceptions.InvalidProjectionError(
                "unknown projection {!r}, expected one of {}".format(
                    projection, PROJECTIONS
                ),
                projection,
                central_meridian,
                PROJECTIONS,
            )
        if projection.endswith("-polar") and central_meridian != 0:
            raise sh.core.exceptions.InvalidProjectionError(
                "{} is centred on the pole; it takes no central meridian "
                "(got {:g})".format(projection, central_meridian),
                projection,
                central_meridian,
                PROJECTIONS,
            )

        body = sh.god.summons(entity_id)
        cls = type(body)
        if not sh.utils.provides(cls, "radius"):
            raise sh.core.exceptions.NoSurfaceError(
                entity_id, cls.__name__, "put a CRS on", surface_types()
            )

        name = body.name or entity_id
        sphere = "{} - Sphere".format(name)
        datum = ("DATUM", sphere, ("ELLIPSOID", sphere, body.radius, 0, _METRE))
        meridian = ("PRIMEM", "Reference Meridian", 0, _DEGREE)
        geographic_name = "{} / Ocentric".format(sphere)
        remark = (
            "REMARK",
            "Sphere of the radius of {} '{}', generated by shamash-core {}. "
            "Not an IAU CRS.".format(cls.__name__, entity_id, sh.__version__),
        )

        if projection == "geographic":
            node = (
                "GEOGCRS",
                geographic_name,
                datum,
                meridian,
                ("CS", _Bare("ellipsoidal"), 2),
                _axis("geodetic latitude (Lat)", "north", 1, _DEGREE),
                _axis("geodetic longitude (Lon)", "east", 2, _DEGREE),
                remark,
            )
        else:
            conversion = _conversion(projection, central_meridian)
            node = (
                "PROJCRS",
                "{} / {}".format(geographic_name, conversion[1]),
                ("BASEGEOGCRS", geographic_name, datum, meridian),
                conversion,
                ("CS", _Bare("Cartesian"), 2),
                *_projected_axes(projection),
                remark,
            )
        return _wkt(node)

    def init_project(
        self,
        entity_id: str,
        directory: Path,
        world_path: Path | None = None,
        width: int = 10000,
        moon_width: int = 4096,
        major: float = 30.0,
        minor: float = 10.0,
    ) -> None:
        own_world = [Path(world_path).resolve()] if world_path else []
        if directory.exists() and [
            entry.resolve() for entry in directory.iterdir()
        ] not in ([], own_world):
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "not empty; map init only starts a new project (a folder may hold "
                "nothing but the world file it maps)",
            )
        body = self._surface(entity_id)
        widths = {entity_id: width}
        if sh.utils.provides(type(body), "moons"):
            widths.update({moon: moon_width for moon in body.moons})
        for body_id, body_width in widths.items():
            _check_template(body_id, body_width, major, minor)
        sample_root = samples.directory() if world_path is None else None
        sampled = {
            body_id: sample_root / body_id
            for body_id in widths
            if sample_root is not None and (sample_root / body_id).is_dir()
        }
        bodies = {
            body_id: {
                "width": body_width,
                "elevation": (
                    yaml.safe_load((sampled[body_id] / "sample.yml").read_text())[
                        "elevation"
                    ]
                    if body_id in sampled
                    else list(ELEVATION_RANGE)
                ),
                "ocean": has_ocean(body_id, {}),
                "camera": dict(CAMERA),
                "observer": dict(OBSERVER),
                "tectonics": dict(TECTONICS),
                "terrain": dict(TERRAIN),
                "climate": dict(CLIMATE),
                "hydrology": dict(HYDROLOGY),
                "erosion": dict(EROSION),
                "deserts": dict(DESERTS),
                "networks": dict(NETWORKS),
                "objects": {},
            }
            for body_id, body_width in widths.items()
        }

        manifest = {
            "shamash_core": sh.__version__,
            "world": None if world_path is None else str(Path(world_path).resolve()),
            "body": entity_id,
            "grid": {"major": major, "minor": minor},
            "refreshed": (
                None
                if world_path is None
                else {"world": world_digest(Path(world_path))}
            ),
            "bodies": bodies,
        }
        for body_id, body_width in widths.items():
            (directory / body_id).mkdir(parents=True)
            document = sh.services.svg.document(body_width)
            sh.services.svg.add_channels(document)
            for layer in self._owned_layers(
                body_id, body_width, major, minor, directory
            ):
                sh.services.svg.put_layer(document, layer)
            if body_id in sampled:
                _fill_from_sample(
                    document, sampled[body_id], directory / body_id, body_width
                )
            sh.services.svg.write(document, directory / body_id / "map.svg")
            sh.logger.info("Wrote %s", directory / body_id / "map.svg")
        if sampled:
            shutil.copy2(samples.ATTRIBUTION, directory / "ATTRIBUTION.md")
        (directory / MANIFEST).write_text(
            yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        sh.logger.info("Wrote %s", directory / MANIFEST)
        self._write_scripts(directory, manifest)

    def refresh(self, directory: Path) -> None:
        manifest = read_manifest(directory)
        grid = manifest["grid"]
        for body_id, body in manifest["bodies"].items():
            path = self._template(directory, body_id)
            document = sh.services.svg.read(path)
            added = sh.services.svg.add_channels(document)
            for layer in self._owned_layers(
                body_id, body["width"], grid["major"], grid["minor"], directory
            ):
                sh.services.svg.put_layer(document, layer)
            shutil.copy2(path, path.with_name("map.svg.bak"))
            sh.services.svg.write(document, path)
            sh.logger.info(
                "Refreshed %s%s",
                path,
                " (added {})".format(", ".join(added)) if added else "",
            )
        self._write_scripts(directory, manifest)
        record_refresh(directory)

    def georeference_exports(self, directory: Path) -> None:
        manifest = read_manifest(directory)
        missing = []
        for body_id, body in manifest["bodies"].items():
            if not (directory / body_id / "map.png").is_file():
                missing.append(body_id)
                continue
            if png_is_blank(directory / body_id / "map.png"):
                sh.logger.warning(
                    "%s/map.png is blank: nothing is painted outside the grid and "
                    "the channels, or it was exported from a different map.svg "
                    "than %s/map.svg",
                    body_id,
                    body_id,
                )
            radius = self._surface(body_id).radius
            wkt = self.crs(body_id, "equirectangular")
            for name in ("map",) + sh.services.svg.CHANNELS:
                png = directory / body_id / (name + ".png")
                if png.is_file():
                    elevation = (
                        snapped_elevation(body_id, body["elevation"])[0]
                        if name == "height"
                        else None
                    )
                    georeference(png, radius, wkt, elevation)
        if len(missing) == len(manifest["bodies"]):
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "no map.png to georeference; export one from a body's map.svg first",
            )
        if missing:
            sh.logger.warning(
                "Not exported yet, so not georeferenced: %s", ", ".join(missing)
            )

    def write_qgis(self, directory: Path) -> None:
        manifest = read_manifest(directory)
        bodies = []
        for body_id in manifest["bodies"]:
            body = self._surface(body_id)
            bodies.append(
                {
                    "id": body_id,
                    "name": body.name or body_id,
                    "raster": "../{}/map.png".format(body_id),
                    "tectonics": [
                        _qgis_phase(directory, phase)
                        for phase in sh.services.tectonics.phases(directory, body_id)
                    ],
                    "terrain": "../{}".format(
                        sh.services.terrain.current_dem(
                            directory, body_id, manifest["bodies"][body_id]
                        )
                        .relative_to(directory)
                        .as_posix()
                    ),
                    "erosion": "../{}/erosion".format(body_id),
                    "continents": "../{}".format(
                        sh.services.terrain.continents_path(directory, body_id)
                        .relative_to(directory)
                        .as_posix()
                    ),
                    "areas": "../{}".format(
                        sh.services.areas.areas_path(directory, body_id)
                        .relative_to(directory)
                        .as_posix()
                    ),
                    "deserts": "../{}/deserts".format(body_id),
                    "networks": "../{}/networks".format(body_id),
                    "fixed_cities": "../{}".format(
                        sh.services.networks.fixed_cities_path(directory, body_id)
                        .relative_to(directory)
                        .as_posix()
                    ),
                    "climate": "../{}/climate".format(body_id),
                    "hydrology": "../{}/hydrology".format(body_id),
                    "convection": "../{}/tectonics/convection".format(body_id),
                    "elevation": snapped_elevation(
                        body_id, manifest["bodies"][body_id]["elevation"]
                    )[0],
                    "crs": {
                        **{
                            projection: self.crs(body_id, projection)
                            for projection in PROJECTIONS
                        },
                        "equirectangular-180": self.crs(
                            body_id, "equirectangular", 180.0
                        ),
                    },
                }
            )
        qgis = directory / "qgis"
        qgis.mkdir(exist_ok=True)
        (qgis / "project.json").write_text(
            json.dumps({"shamash_core": sh.__version__, "bodies": bodies}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        shutil.copyfile(APPS / "qgis" / "build_project.py", qgis / "build_project.py")
        sh.logger.info(
            "Wrote %s. Build the projects with QGIS's Python: "
            "QT_QPA_PLATFORM=offscreen python3 %s -- or in QGIS's Python console: "
            "exec(open(%r).read(), {'__file__': %r})",
            qgis / "project.json",
            qgis / "build_project.py",
            str((qgis / "build_project.py").resolve()),
            str((qgis / "build_project.py").resolve()),
        )

    def _template(self, directory: Path, body_id: str) -> Path:
        path = directory / body_id / "map.svg"
        if not path.is_file():
            raise sh.core.exceptions.MapProjectError(
                str(path), "missing; map.yml lists {} as a body".format(body_id)
            )
        return path

    def _write_scripts(self, directory: Path, manifest: dict) -> None:
        self._write_export_script(directory, manifest)
        self._write_build_script(directory)

    def _write_build_script(self, directory: Path) -> None:
        shamash = shlex.quote(os.environ.get("SHAMASH_EXECUTABLE") or sys.executable)
        if "SHAMASH_EXECUTABLE" not in os.environ and not getattr(sys, "frozen", False):
            shamash += " -m shamash"
        steps = [
            ("reconstruct the tectonics", '"${SHAMASH[@]}" map tectonics .'),
            ("redraw shamash's layers", '"${SHAMASH[@]}" map refresh .'),
            ("build the terrain", '"${SHAMASH[@]}" map terrain .'),
            ("simulate the climate", '"${SHAMASH[@]}" map climate .'),
            ("erode", '"${SHAMASH[@]}" map erosion .'),
            ("route rivers and lakes", '"${SHAMASH[@]}" map hydrology .'),
            ("find sand seas", '"${SHAMASH[@]}" map deserts .'),
            ("place cities and roads", '"${SHAMASH[@]}" map networks .'),
            ("export the PNGs from Inkscape", "./{}".format(EXPORT_SCRIPT)),
            ("georeference the PNGs", '"${SHAMASH[@]}" map georeference .'),
            ("write the QGIS inputs", '"${SHAMASH[@]}" map qgis .'),
            (
                "build the QGIS projects",
                'QT_QPA_PLATFORM=offscreen "$QGIS_PYTHON" qgis/build_project.py '
                "--overwrite",
            ),
            ("write the Blender inputs", '"${SHAMASH[@]}" map blender .'),
            (
                "build the Blender scene",
                '"$BLENDER" -b --python-exit-code 1 -P blender/build_scene.py -- '
                "--overwrite",
            ),
        ]
        _write_script(
            directory / BUILD_SCRIPT,
            [
                "#!/usr/bin/env bash",
                SCRIPT_HEADER,
                "# Regenerates everything derived from the world, map.yml and the SVGs:",
                "# the tectonics, terrain, climate, rivers, sand seas and cities, export.sh,",
                "# the PNGs, their georeferencing, the QGIS projects and the Blender scene.",
                "# Save and close the SVGs in Inkscape first. The .qgz and scene.blend are",
                "# rebuilt from scratch: keep your own work in separate files. Every step",
                "# first prints [step/steps] and what it does.",
                "set -euo pipefail",
                'cd "$(dirname "$0")"',
                "SHAMASH=({})".format(shamash),
                'QGIS_PYTHON="${QGIS_PYTHON:-python3}"',
                'BLENDER="${BLENDER:-blender}"',
                "",
            ]
            + [
                line
                for number, (label, command) in enumerate(steps, 1)
                for line in (
                    'echo "[{}/{}] {}"'.format(number, len(steps), label),
                    command,
                )
            ],
        )
        old = directory / OLD_BUILD_SCRIPT
        if not old.is_file():
            return
        if old.read_text(encoding="utf-8").splitlines()[1:2] == [SCRIPT_HEADER]:
            old.unlink()
            sh.logger.info("Removed %s: %s replaces it", old, BUILD_SCRIPT)
        else:
            sh.logger.warning(
                "%s is not one shamash wrote, so it was left; %s is the build script now",
                old,
                BUILD_SCRIPT,
            )

    def _write_export_script(self, directory: Path, manifest: dict) -> None:
        channels = sh.services.svg.CHANNELS
        lines = [
            "#!/usr/bin/env bash",
            SCRIPT_HEADER,
            "# Exports each body's map.png (no grid, no channels) and one PNG per",
            "# channel, from Inkscape. Then: shamash map georeference, map qgis, map blender.",
            "set -euo pipefail",
            'cd "$(dirname "$0")"',
            'command -v inkscape >/dev/null || { echo "inkscape not found" >&2; exit 1; }',
            "",
        ]
        for body_id, body in manifest["bodies"].items():
            grey = snapped_elevation(body_id, body["elevation"])[1]
            svg = "{}/map.svg".format(body_id)
            hide = ",".join(
                sh.services.svg.generated_layers(
                    sh.services.svg.read(self._template(directory, body_id))
                )
            )
            lines.append(
                'inkscape {} --actions="select-by-id:{};object-set-attribute:style,'
                "display:none;select-clear;export-area-page;"
                'export-filename:{}/map.png;export-do"'.format(svg, hide, body_id)
            )
            for name in channels:
                extra = (
                    "export-png-color-mode:Gray_16;export-background:#{0:02X}{0:02X}{0:02X};"
                    "export-background-opacity:1;".format(grey)
                    if name == "height"
                    else ""
                )
                lines.append(
                    'inkscape {svg} --actions="select-by-id:channel-{n};'
                    "object-set-attribute:style,display:inline;select-clear;"
                    "export-id:channel-{n};export-id-only;export-area-page;{extra}"
                    'export-filename:{body}/{n}.png;export-do"'.format(
                        svg=svg, n=name, extra=extra, body=body_id
                    )
                )
        _write_script(directory / EXPORT_SCRIPT, lines)

    def _surface(self, entity_id: str):
        body = sh.god.summons(entity_id)
        if not sh.utils.provides(type(body), "radius"):
            raise sh.core.exceptions.NoSurfaceError(
                entity_id, type(body).__name__, "map", surface_types()
            )
        return body

    def _owned_layers(
        self, body_id: str, width: int, major: float, minor: float, directory: Path
    ):
        tracks = self._ground_tracks(body_id, width)
        tectonics = self._tectonics(directory, body_id, width)
        deserts = self._deserts(directory, body_id, width)
        networks = self._networks(directory, body_id, width)
        return (
            [self._grid(body_id, width, major, minor)]
            + ([tracks] if tracks else [])
            + ([tectonics] if tectonics else [])
            + ([deserts] if deserts else [])
            + ([networks] if networks else [])
        )

    def _tectonics(self, directory: Path, body_id: str, width: int):
        reconstructed = next(
            (
                phase / "reconstructed"
                for phase in reversed(sh.services.tectonics.phases(directory, body_id))
                if any((phase / "reconstructed").glob("*_0Ma.geojson"))
            ),
            None,
        )
        if reconstructed is None:
            return None
        layer = sh.services.svg.owned_layer("shamash-tectonics", "shamash: tectonics")
        for kind, style in (
            (
                "continents",
                "fill:#8a7a4a;fill-opacity:0.5;stroke:#5a4a2a;stroke-width:0.05",
            ),
            ("plates", "fill:none;stroke:#c02828;stroke-width:0.1"),
        ):
            path = reconstructed / "{}_0Ma.geojson".format(kind)
            if not path.is_file():
                continue
            polygons = [
                polygon
                for feature in json.loads(path.read_text(encoding="utf-8"))["features"]
                for polygon in sh.services.tectonics.gpkg.polygons(feature["geometry"])
            ]
            sublayer = sh.services.svg.owned_layer(
                "shamash-tectonics-" + kind, "{} at 0 Ma".format(kind)
            )
            sh.services.svg.degree_path(
                sublayer,
                "shamash-tectonics-{}-path".format(kind),
                sh.services.svg.polygon_path(polygons),
                width,
                style,
            )
            layer.append(sublayer)
        return layer if len(layer) else None

    def _deserts(self, directory: Path, body_id: str, width: int):
        found = sh.services.deserts.deserts_directory(directory, body_id)
        if not (found / "ergs.geojson").is_file():
            return None
        layer = sh.services.svg.owned_layer("shamash-deserts", "shamash: deserts")
        for kind, style, path_data in (
            (
                "ergs",
                "fill:#e0b860;fill-opacity:0.35;stroke:#a07830;stroke-width:0.05",
                sh.services.svg.polygon_path,
            ),
            (
                "crests",
                "fill:none;stroke:#7a5520;stroke-width:0.04",
                sh.services.svg.line_path,
            ),
        ):
            features = json.loads(
                (found / "{}.geojson".format(kind)).read_text(encoding="utf-8")
            )["features"]
            parts = [
                part
                for feature in features
                for part in (
                    sh.services.tectonics.gpkg.polygons(feature["geometry"])
                    if kind == "ergs"
                    else feature["geometry"]["coordinates"]
                )
            ]
            sublayer = sh.services.svg.owned_layer(
                "shamash-deserts-" + kind,
                "sand seas" if kind == "ergs" else "dune crests",
            )
            sh.services.svg.degree_path(
                sublayer,
                "shamash-deserts-{}-path".format(kind),
                path_data(parts),
                width,
                style,
            )
            layer.append(sublayer)
        return layer

    def _networks(self, directory: Path, body_id: str, width: int):
        path = sh.services.networks.networks_directory(directory, body_id) / (
            "cities.geojson"
        )
        if not path.is_file():
            return None
        features = json.loads(path.read_text(encoding="utf-8"))["features"]
        largest = max((f["properties"]["population"] for f in features), default=1)
        layer = sh.services.svg.owned_layer("shamash-networks", "shamash: networks")
        roads = path.with_name("roads.geojson")
        found = (
            json.loads(roads.read_text(encoding="utf-8"))["features"]
            if roads.is_file()
            else []
        )
        for name, style in ROAD_STYLES:
            lines = [
                line
                for feature in found
                if feature["properties"]["class"] == name
                for line in (
                    [feature["geometry"]["coordinates"]]
                    if feature["geometry"]["type"] == "LineString"
                    else feature["geometry"]["coordinates"]
                )
            ]
            if not lines:
                continue
            roads_layer = sh.services.svg.owned_layer(
                "shamash-networks-" + name, name + "s"
            )
            sh.services.svg.degree_path(
                roads_layer,
                "shamash-networks-{}-path".format(name),
                sh.services.svg.line_path(lines),
                width,
                style,
            )
            layer.append(roads_layer)
        sublayer = sh.services.svg.owned_layer("shamash-networks-cities", "cities")
        sh.services.svg.degree_path(
            sublayer,
            "shamash-networks-cities-path",
            sh.services.svg.circle_path(
                (
                    *f["geometry"]["coordinates"],
                    CITY_RADIUS[0]
                    + (CITY_RADIUS[1] - CITY_RADIUS[0])
                    * (f["properties"]["population"] / largest) ** 0.5,
                )
                for f in features
            ),
            width,
            "fill:#f0e0c0;fill-opacity:0.8;stroke:#402010;stroke-width:0.04",
        )
        layer.append(sublayer)
        placed = path.with_name("objects.geojson")
        points = (
            [
                feature["geometry"]["coordinates"]
                for feature in json.loads(placed.read_text(encoding="utf-8"))[
                    "features"
                ]
            ]
            if placed.is_file()
            else []
        )
        if points:
            marks = sh.services.svg.owned_layer("shamash-networks-objects", "objects")
            size = OBJECT_SIZE
            sh.services.svg.degree_path(
                marks,
                "shamash-networks-objects-path",
                sh.services.svg.line_path(
                    line
                    for lon, lat in points
                    for line in (
                        [(lon - size, lat - size), (lon + size, lat + size)],
                        [(lon - size, lat + size), (lon + size, lat - size)],
                    )
                ),
                width,
                "fill:none;stroke:#402010;stroke-width:0.05",
            )
            layer.append(marks)
        return layer

    def _ground_tracks(self, body_id: str, width: int):
        body = sh.god.summons(body_id)
        if not sh.utils.provides(type(body), "moons") or not body.moons:
            return None
        scene = sh.services.SceneService()
        tilt = scene.tilt(body)
        scale = width / sh.services.svg.REFERENCE_WIDTH
        layer = sh.services.svg.owned_layer("shamash-orbits", "shamash: orbits")
        for moon_id in body.moons:
            moon = sh.god.summons(moon_id)
            sublayer = sh.services.svg.owned_layer(
                "shamash-orbits-" + moon_id,
                "{} ground track".format(moon.name or moon_id),
            )
            points = [
                (math.degrees(lat), math.degrees(lon))
                for lat, lon in scene.ground_track(moon, body, tilt)
            ]
            sh.services.svg.lines(
                sublayer, sh.services.svg.track(points, width), "#3060c0", 2.0 * scale
            )
            layer.append(sublayer)
        return layer

    def _grid(self, body_id: str, width: int, major: float, minor: float):
        scale = width / sh.services.svg.REFERENCE_WIDTH
        grid = sh.services.svg.owned_layer("shamash-grid", "shamash: grid")
        for name, step, skip, stroke, stroke_width in (
            ("minor", minor, major, "#bbbbbb", 1.0),
            ("major", major, None, "#555555", 3.0),
        ):
            sublayer = sh.services.svg.owned_layer("shamash-grid-" + name, name)
            path = " ".join(
                (
                    sh.services.svg.meridians(_multiples(step, 180, skip), width),
                    sh.services.svg.parallels(_multiples(step, 90, skip), width),
                )
            ).strip()
            if path:
                sh.services.svg.lines(sublayer, path, stroke, stroke_width * scale)
            grid.append(sublayer)

        latitudes = self._circles_of_latitude(body_id)
        if latitudes:
            sublayer = sh.services.svg.owned_layer(
                "shamash-grid-tropics", "tropics & polar circles"
            )
            sh.services.svg.lines(
                sublayer,
                sh.services.svg.parallels(latitudes, width),
                "#c04040",
                3.0 * scale,
                dash=(24 * scale, 12 * scale),
            )
            grid.append(sublayer)
        return grid

    def _circles_of_latitude(self, body_id: str) -> tuple:
        body = sh.god.summons(body_id)
        if not sh.utils.provides(type(body), "tropic_latitude"):
            return ()
        try:
            tropic = math.degrees(body.tropic_latitude)
        except sh.core.exceptions.MissingModelDataError:
            sh.logger.warning(
                "%s has no axial_tilt; its map is drawn without tropics and "
                "polar circles. Set one and run `shamash map refresh` to add them.",
                body_id,
            )
            return ()
        polar = 90.0 - tropic
        return (tropic, -tropic, polar, -polar)


def _fill_from_sample(document, source: Path, body_dir: Path, width: int) -> None:
    assets = body_dir / "assets"
    assets.mkdir()
    layers = {g.get("id"): g for g in document.getroot()}
    for layer_id, name in (
        ("surface", "surface.jpg"),
        ("channel-height", "height.png"),
        ("channel-night", "night.png"),
        ("channel-clouds", "clouds.png"),
    ):
        if (source / name).is_file():
            shutil.copy2(source / name, assets / name)
            sh.services.svg.image(
                layers[layer_id],
                "sample-" + name.split(".")[0],
                "assets/" + name,
                width,
            )
    if (source / "lakes.path").is_file():
        sh.services.svg.degree_path(
            layers["channel-water"],
            "sample-lakes",
            (source / "lakes.path").read_text().strip(),
            width,
            "fill:#2a5c8a;stroke:none",
        )
    if (source / "land.path").is_file():
        land = sh.services.svg.user_layer("land", "land (Natural Earth)", hidden=True)
        sh.services.svg.degree_path(
            land,
            "sample-land",
            (source / "land.path").read_text().strip(),
            width,
            "fill:#7a8a5a;stroke:#3a4a2a;stroke-width:0.05",
        )
        root = document.getroot()
        root.insert(list(root).index(layers["surface"]) + 1, land)


def _write_script(path: Path, lines: list) -> None:
    text = "\n".join(lines) + "\n"
    if path.is_file() and path.read_bytes() == text.encode("utf-8"):
        sh.logger.debug("%s is unchanged", path)
        return
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    try:
        temporary.chmod(0o755)
        os.replace(temporary, path)
    except OSError:
        temporary.unlink()
        raise
    sh.logger.info("Wrote %s", path)


def png_header(path: Path) -> tuple:
    with open(path, "rb") as file:
        head = file.read(26)
    if head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise sh.core.exceptions.MapProjectError(str(path), "not a PNG")
    return struct.unpack(">IIBB", head[16:26])


def png_is_blank(path: Path) -> bool:
    # PNG filters predict a byte only from the same byte of earlier pixels
    # (https://www.w3.org/TR/png-3/#9Filters), so alpha is all zero iff its
    # filtered bytes are.
    width, _, depth, colour = png_header(path)
    if colour not in PNG_ALPHA_CHANNELS:
        return False
    sample = depth // 8
    pixel = PNG_ALPHA_CHANNELS[colour] * sample
    stride = 1 + width * pixel
    alpha = range(1 + pixel - sample, 1 + pixel)
    inflate, rows = zlib.decompressobj(), bytearray()
    with open(path, "rb") as file:
        file.seek(len(PNG_SIGNATURE))
        while header := file.read(8):
            length, kind = struct.unpack(">I4s", header)
            data = file.read(length + 4)[:length]
            if kind == b"IHDR" and data[12]:
                return False
            if kind != b"IDAT":
                continue
            rows += inflate.decompress(data)
            while len(rows) >= stride:
                if any(rows[i:stride:pixel].count(0) != width for i in alpha):
                    return False
                del rows[:stride]
    return True


def png_size(path: Path) -> tuple:
    return png_header(path)[:2]


def snapped_elevation(body_id: str, elevation) -> tuple:
    low, high = (float(v) for v in elevation)
    span = high - low
    if span <= 0:
        raise ValueError(
            "{}: elevation range {} has no height; give [low, high] in metres".format(
                body_id, list(elevation)
            )
        )
    if not low < 0 < high:
        return (low, high), 0 if low >= 0 else 255
    grey = round(-low / span * 255)
    snapped = (-grey * span / 255, -grey * span / 255 + span)
    if not math.isclose(snapped[0], low, abs_tol=1e-9):
        sh.logger.warning(
            "%s: elevation range %s moved to [%g, %g] so that sea level is grey %d",
            body_id,
            [low, high],
            *snapped,
            grey,
        )
    return snapped, grey


def georeference(png: Path, radius: float, wkt: str, elevation=None) -> None:
    width, height, depth, colour = png_header(png)
    if width != 2 * height:
        raise sh.core.exceptions.MapProjectError(
            str(png),
            "{} x {} px is not 2:1, so it cannot be a whole equirectangular "
            "map; export the page, not the drawing".format(width, height),
        )
    band = ""
    if elevation is not None:
        if colour != 0:
            raise sh.core.exceptions.MapProjectError(
                str(png), "a height map must be greyscale; export it with export.sh"
            )
        low, high = elevation
        band = (
            '  <PAMRasterBand band="1">\n    <Description>elevation</Description>\n'
            "    <UnitType>m</UnitType>\n    <Offset>{!r}</Offset>\n"
            "    <Scale>{!r}</Scale>\n  </PAMRasterBand>\n".format(
                low, (high - low) / (2**depth - 1)
            )
        )
    png.with_suffix(".pgw").write_text(
        "\n".join(map(repr, world_file(radius, width))) + "\n", encoding="utf-8"
    )
    png.with_name(png.name + ".aux.xml").write_text(
        '<PAMDataset>\n  <SRS dataAxisToSRSAxisMapping="1,2">{}</SRS>\n{}'
        "</PAMDataset>\n".format(escape(wkt), band),
        encoding="utf-8",
    )
    sh.logger.info("Georeferenced %s (%d x %d px)", png, width, height)


def world_file(radius: float, width: int) -> tuple:
    pixel = 2 * math.pi * radius / width
    return (
        pixel,
        0.0,
        0.0,
        -pixel,
        -math.pi * radius + pixel / 2,
        math.pi * radius / 2 - pixel / 2,
    )


def _qgis_phase(directory: Path, phase: Path) -> dict:
    base = "../" + phase.relative_to(directory).as_posix()
    return {
        "name": phase.name,
        "gpkg": base + "/plates.gpkg",
        "seed": base + "/seed",
        "reconstructed": base + "/reconstructed",
    }


def project_world(directory: Path) -> Path | None:
    world = read_manifest(directory)["world"]
    return None if world is None else directory / world


def read_manifest(directory: Path) -> dict:
    path = directory / MANIFEST
    if not path.is_file():
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "no {}; start a project with `shamash map init`".format(MANIFEST),
        )
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        manifest = {}
    return checked_manifest(path, manifest)


def checked_manifest(path: Path, manifest: dict) -> dict:
    missing = [
        key for key in ("world", "body", "grid", "bodies") if key not in manifest
    ]
    if missing:
        raise sh.core.exceptions.MapProjectError(
            str(path), "missing {}".format(", ".join(missing))
        )
    for body_id, body in manifest["bodies"].items():
        if not isinstance(body, dict) or not {"width", "elevation"} <= set(body):
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{} needs width and elevation (got {!r})".format(body_id, body),
            )
        if not isinstance(body.get("ocean", False), bool):
            raise sh.core.exceptions.MapProjectError(
                str(path), "bodies.{}.ocean must be true or false".format(body_id)
            )
        _check_placement(path, body_id, body, "camera", CAMERA)
        _check_placement(path, body_id, body, "observer", OBSERVER)
        _check_placement(path, body_id, body, "tectonics", TECTONICS)
        _check_placement(path, body_id, body, "terrain", TERRAIN)
        _check_placement(path, body_id, body, "climate", CLIMATE)
        _check_placement(path, body_id, body, "hydrology", HYDROLOGY)
        _check_placement(path, body_id, body, "erosion", EROSION)
        _check_placement(path, body_id, body, "deserts", DESERTS)
        _check_placement(path, body_id, body, "networks", NETWORKS)
        for section in AREA_SECTIONS:
            fid = placement(body, section, PLACEMENTS[section])["area"]
            if fid < 0 or fid != int(fid):
                raise sh.core.exceptions.MapProjectError(
                    str(path),
                    "bodies.{}.{}.area is the fid of a feature in {}/areas.gpkg, or 0 "
                    "for everywhere (got {!r})".format(body_id, section, body_id, fid),
                )
        _check_objects(path, body_id, body.get("objects") or {})
        networks = placement(body, "networks", NETWORKS)
        if (
            networks["cities"] < 1
            or networks["cities"] != int(networks["cities"])
            or networks["largest"] <= 0
            or networks["zipf"] <= 0
            or networks["spacing"] < 0
            or networks["seed"] != int(networks["seed"])
            or networks["navigable"] <= 0
            or networks["sea_lanes"] not in (0, 1)
        ):
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.networks takes a whole number of cities >= 1, the largest "
                "city's population > 0, a zipf exponent > 0, spacing >= 0 (km around "
                "the largest city), a whole-number seed, navigable > 0 (m3/s from "
                "which a river carries boats) and sea_lanes 0 or 1 (got {!r})".format(
                    body_id, networks
                ),
            )
        erosion = placement(body, "erosion", EROSION)
        if (
            erosion["duration"] < 0
            or erosion["erodibility"] <= 0
            or erosion["deposition"] < 0
            or erosion["glacial"] < 0
            or erosion["steps"] < 1
            or erosion["steps"] != int(erosion["steps"])
        ):
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.erosion takes duration >= 0 (Myr, 0 is off), erodibility > 0, "
                "deposition >= 0, glacial >= 0 and a whole number of steps >= 1 "
                "(got {!r})".format(body_id, erosion),
            )
        if placement(body, "hydrology", HYDROLOGY)["river_discharge"] <= 0:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.hydrology.river_discharge is in m3/s and must be more "
                "than 0".format(body_id),
            )
        if not 0 < placement(body, "climate", CLIMATE)["resolution"] <= 5:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.climate.resolution is in degrees per cell, more than 0 "
                "and at most 5".format(body_id),
            )
        _check_whole_cells(path, body_id, body, "climate", CLIMATE)
        climate = placement(body, "climate", CLIMATE)
        if (
            not 0 < climate["itcz_reach"] <= 1
            or not 0 < climate["dry_damping"] <= 1
            or not 0 < climate["humidity"] <= 1
            or climate["rainfall"] <= 0
            or climate["inland_scale"] <= 0
            or climate["mixed_layer"] <= 0
        ):
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.climate takes itcz_reach, dry_damping and humidity in "
                "0 to 1 (how far the rain belt follows the sun, how much hotter dry "
                "land runs, the assumed relative humidity), rainfall > 0 (mm/day), "
                "inland_scale > 0 (km moisture reaches inland) and mixed_layer > 0 "
                "(m of ocean) (got {!r})".format(body_id, climate),
            )
        if not 0 < placement(body, "terrain", TERRAIN)["resolution"] <= 1:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.terrain.resolution is in degrees per pixel, more than 0 "
                "and at most 1".format(body_id),
            )
        _check_whole_cells(path, body_id, body, "terrain", TERRAIN)
        if placement(body, "terrain", TERRAIN)["continents"] not in (0, 1):
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.terrain.continents is 0 for the reconstructed continents "
                "at 0 Ma or 1 for those drawn in {}/continents.gpkg".format(
                    body_id, body_id
                ),
            )
        timeline = placement(body, "tectonics", TECTONICS)
        if not 0 < timeline["resolution"] <= 5:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.tectonics.resolution is in degrees per cell, more than 0 "
                "and at most 5".format(body_id),
            )
        _check_whole_cells(path, body_id, body, "tectonics", TECTONICS)
        if not 0 < timeline["step"] <= timeline["duration"]:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.tectonics needs 0 < step <= duration, in Myr "
                "(got {!r})".format(body_id, timeline),
            )
        if placement(body, "camera", CAMERA)["distance"] <= 1:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.camera.distance is in body radii from its centre, so it "
                "must be more than 1".format(body_id),
            )
    return manifest


PLACEMENTS = {
    "camera": CAMERA,
    "observer": OBSERVER,
    "tectonics": TECTONICS,
    "terrain": TERRAIN,
    "climate": CLIMATE,
    "hydrology": HYDROLOGY,
    "erosion": EROSION,
    "deserts": DESERTS,
    "networks": NETWORKS,
}

AREA_SECTIONS = tuple(
    name for name, defaults in PLACEMENTS.items() if "area" in defaults
)


def set_body_settings(
    directory: Path, body_id: str, section: str, values: dict
) -> None:
    if section not in PLACEMENTS:
        raise ValueError(
            "map set takes {}, not {!r}".format(", ".join(PLACEMENTS), section)
        )
    path = directory / MANIFEST
    read_manifest(directory)
    round_trip = _round_trip()
    document = round_trip.load(path.read_text(encoding="utf-8"))
    if body_id not in document["bodies"]:
        raise sh.core.exceptions.MapProjectError(
            str(path), "lists no body {!r}".format(body_id)
        )
    body = document["bodies"][body_id]
    if section not in body:
        body[section] = {}
    body[section].update(values)
    _write_manifest(path, round_trip, document)
    sh.logger.info("Set bodies.%s.%s %s in %s", body_id, section, values, path)


def world_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_refresh(directory: Path) -> None:
    world = project_world(directory)
    if world is None or not world.is_file():
        return
    path = directory / MANIFEST
    round_trip = _round_trip()
    document = round_trip.load(path.read_text(encoding="utf-8"))
    document["refreshed"] = {"world": world_digest(world)}
    _write_manifest(path, round_trip, document)


def _round_trip() -> ruamel.yaml.YAML:
    round_trip = ruamel.yaml.YAML()
    round_trip.width = MANIFEST_WIDTH
    round_trip.representer.add_representer(
        type(None),
        lambda representer, _: representer.represent_scalar(
            "tag:yaml.org,2002:null", "null"
        ),
    )
    return round_trip


def _write_manifest(path: Path, round_trip: ruamel.yaml.YAML, document) -> None:
    checked_manifest(path, document)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        round_trip.dump(document, stream)
    os.replace(temporary, path)


def placement(entry: dict, key: str, defaults: dict) -> dict:
    return {**defaults, **entry.get(key, {})}


def _check_placement(path: Path, body_id: str, body: dict, key: str, defaults: dict):
    given = body.get(key, {})
    if (
        not isinstance(given, dict)
        or not set(given) <= set(defaults)
        or any(
            isinstance(v, bool) or not isinstance(v, (int, float))
            for v in given.values()
        )
    ):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "bodies.{}.{} takes numbers for {} (got {!r})".format(
                body_id, key, ", ".join(defaults), given
            ),
        )


def _check_whole_cells(path: Path, body_id: str, body: dict, key: str, defaults: dict):
    resolution = placement(body, key, defaults)["resolution"]
    cells = 180 / resolution
    if abs(cells - round(cells)) > 1e-6:
        nearest = sorted(WHOLE_CELL_RESOLUTIONS, key=lambda r: abs(r - resolution))
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "bodies.{}.{}.resolution must divide 180 degrees into whole cells, "
            "like {:g} or {:g} (got {!r})".format(
                body_id, key, nearest[0], nearest[1], resolution
            ),
        )


def _check_objects(path: Path, body_id: str, recipes) -> None:
    import orogen.suitability

    def refuse(problem: str):
        raise sh.core.exceptions.MapProjectError(
            str(path), "bodies.{}.objects: {}".format(body_id, problem)
        )

    if not isinstance(recipes, dict):
        refuse(
            "needs a mapping of kinds, e.g. mines: {count: 30, spacing: 150, weights: {steep: 1}}"
        )
    for kind, recipe in recipes.items():
        if not isinstance(recipe, dict) or set(recipe) != {
            "count",
            "spacing",
            "weights",
        }:
            refuse("{} needs exactly count, spacing (km) and weights".format(kind))
        count, spacing, weights = recipe["count"], recipe["spacing"], recipe["weights"]
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            refuse("{}.count must be a whole number of at least 1".format(kind))
        if (
            not isinstance(spacing, (int, float))
            or isinstance(spacing, bool)
            or spacing < 0
        ):
            refuse("{}.spacing is in km and must be at least 0".format(kind))
        if not isinstance(weights, dict) or not weights:
            refuse("{}.weights needs at least one factor".format(kind))
        unknown = set(weights) - set(orogen.suitability.FACTORS)
        if unknown:
            refuse(
                "{} weighs unknown factors {}; known: {}".format(
                    kind,
                    ", ".join(sorted(unknown)),
                    ", ".join(orogen.suitability.FACTORS),
                )
            )
        if not all(
            isinstance(w, (int, float)) and not isinstance(w, bool)
            for w in weights.values()
        ):
            refuse("{}.weights must be numbers".format(kind))


def has_ocean(body_id: str, entry: dict) -> bool:
    if "ocean" in entry:
        return entry["ocean"]
    return sh.god.summons_companion(body_id, sh.models.Atmosphere) is not None


def _check_template(body_id: str, width: int, major: float, minor: float) -> None:
    if Path(body_id).name != body_id or body_id in (".", ".."):
        raise sh.core.exceptions.MapProjectError(
            body_id, "this id cannot name a directory, and each body gets one"
        )
    if width <= 0 or width % 2:
        raise ValueError(
            "{}: a template's width must be a positive even number of pixels "
            "(equirectangular is width x width/2), got {}".format(body_id, width)
        )
    if major <= 0 or minor <= 0:
        raise ValueError(
            "grid spacing must be positive degrees, got major {:g}, minor {:g}".format(
                major, minor
            )
        )


def _multiples(step: float, limit: float, skip: float | None = None) -> list:
    count = math.floor(limit / step + 1e-9)
    values = [k * step for k in range(-count, count + 1)]
    if skip is None:
        return values
    return [
        v for v in values if not math.isclose(v / skip, round(v / skip), abs_tol=1e-9)
    ]
