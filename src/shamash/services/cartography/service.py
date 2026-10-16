"""Mapping a body's surface: its coordinate reference system, and map
projects -- a directory of equirectangular Inkscape templates, one per body,
whose grid layers shamash draws and may redraw (`sh.services.svg` holds the layer
mechanics).

A CRS here is WKT2:2019 for a sphere the size of the body, in the shape PROJ
prints for the IAU 2015 planetary catalogue (`projinfo IAU_2015:49900`,
`:49910`, ...): "<Body> - Sphere / Ocentric", a "Reference Meridian" at 0,
planetocentric latitude, east-positive longitude, and the same METHOD and
PARAMETER names and ids for each projection. Copying that shape is what makes
the output read as any other planetary CRS to QGIS, GDAL and pyproj.

Two things it deliberately does not do:

- Carry an authority ID. An `ID["IAU",...]` would claim a code the IAU never
  issued; the REMARK says where the CRS came from instead.
- Tell PROJ which body this is. Neither WKT2 nor PROJJSON can, so PROJ guesses
  from the radius, and treats a sphere of roughly 6,330-6,423 km as Earth
  (PROJ 9.8.1): it will build a "ballpark" transform to WGS 84 for a fictional
  world that size. A world further from Earth's size is refused, as it should be.
"""

from __future__ import annotations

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

import yaml

import shamash as sh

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
EXPORT_SCRIPT = "export.sh"
SETUP_SCRIPT = "setup.sh"

#: Default elevation range of a height map, metres, black to white. The span
#: is 255 x 80 m, so each 8-bit grey is 80 m and sea level (0 m) falls
#: exactly on grey 140 (#8C8C8C), which is what unpainted ground exports as.
ELEVATION_RANGE = (-11200.0, 9200.0)

#: Where each body's rotation-locked Blender camera sits unless map.yml says
#: otherwise: above lat/lon in degrees, `distance` body radii from its centre.
CAMERA = {"lat": 0.0, "lon": 0.0, "distance": 3.0}

#: Where the observer on each body stands (degrees) and which way they look
#: (azimuth, degrees clockwise from north: 90 faces east, towards sunrise).
OBSERVER = {"lat": 0.0, "lon": 0.0, "azimuth": 90.0}

#: The timeline of each body's plate reconstruction (`map tectonics`), in
#: millions of years: the plates are drawn as they are `duration` Myr before
#: the present, and the reconstruction is written every `step` Myr.
TECTONICS = {"duration": 200.0, "step": 10.0}

#: Each body's DEM (`map terrain`): its resolution in degrees (0.1 is
#: 3600 x 1800 px) and the seed of its fractal detail.
TERRAIN = {"resolution": 0.1, "seed": 0}

#: Each body's climate (`map climate`): the resolution of its grid in degrees.
CLIMATE = {"resolution": 1.0}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
#: Samples per pixel of the PNG colour types that carry alpha.
PNG_ALPHA_CHANNELS = {4: 2, 6: 4}

#: The sample Earth and Moon a seed-world project starts from, one directory
#: per body id, built by scripts/build_sample_data.sh; ATTRIBUTION.md there
#: credits every source.
SAMPLE = Path(sh.__file__).resolve().parent / "data" / "sample"

#: Scripts that run inside another application (QGIS, later Blender), shipped
#: with the package and copied into a map project. shamash never imports them.
APPS = Path(sh.__file__).resolve().parent / "apps"


class _Bare(str):
    """A WKT enumeration value -- north, ellipsoidal -- written unquoted."""


_DEGREE = ("ANGLEUNIT", "degree", 0.0174532925199433)
_METRE = ("LENGTHUNIT", "metre", 1)
_UNITY = ("SCALEUNIT", "unity", 1)


def _parameter(name, value, unit, epsg_code):
    return ("PARAMETER", name, value, unit, ("ID", "EPSG", epsg_code))


def _conversion(projection: str, central_meridian: float):
    """CONVERSION for a projection, parameters as IAU 2015 has them in PROJ."""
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
    """Plain east/north, except at the poles, where IAU (like EPSG) points
    both axes along a meridian: south from the north pole, north from the
    south pole.
    """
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
    """Render a (KEYWORD, *args) tuple as WKT, laid out the way PROJ prints it.

    Scalars stay on the keyword's line; every nested node goes on a line of
    its own, one level deeper. Strings are quoted with WKT's doubled-quote
    escape; numbers go through repr(), so a radius keeps every digit.
    """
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
    """Entity types with a surface to map, i.e. that provide radius."""
    return sorted(
        name
        for name, cls in sh.models.ENTITY_TYPES.items()
        if sh.utils.provides(cls, "radius")
    )


class CartographyService:
    """Maps of a body's surface. Read-only: it adds nothing to the world."""

    def crs(
        self,
        entity_id: str,
        projection: str = "geographic",
        central_meridian: float = 0.0,
    ) -> str:
        """WKT2:2019 for a sphere of the entity's radius.

        projection: one of PROJECTIONS; "geographic" is latitude/longitude.
        central_meridian: degrees, the projection's longitude of origin. The
            polar projections are centred on the pole and refuse anything
            but 0, rather than ignoring it.
        """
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
        """Start a map project: a template for the body and for each of its
        moons, and a manifest naming the world they were drawn from.

        world_path: recorded so later actions reload the same world; None
            means the seed world shipped with shamash-core.
        """
        if directory.exists() and any(directory.iterdir()):
            raise sh.core.exceptions.MapProjectError(
                str(directory), "not empty; map init only starts a new project"
            )
        body = self._surface(entity_id)
        widths = {entity_id: width}
        if sh.utils.provides(type(body), "moons"):
            widths.update({moon: moon_width for moon in body.moons})
        for body_id, body_width in widths.items():
            _check_template(body_id, body_width, major, minor)
        samples = {
            body_id: SAMPLE / body_id
            for body_id in widths
            if world_path is None and (SAMPLE / body_id).is_dir()
        }
        bodies = {
            body_id: {
                "width": body_width,
                "elevation": (
                    yaml.safe_load((samples[body_id] / "sample.yml").read_text())[
                        "elevation"
                    ]
                    if body_id in samples
                    else list(ELEVATION_RANGE)
                ),
                "ocean": has_ocean(body_id, {}),
                "camera": dict(CAMERA),
                "observer": dict(OBSERVER),
                "tectonics": dict(TECTONICS),
                "terrain": dict(TERRAIN),
                "climate": dict(CLIMATE),
            }
            for body_id, body_width in widths.items()
        }

        manifest = {
            "shamash_core": sh.__version__,
            "world": None if world_path is None else str(Path(world_path).resolve()),
            "body": entity_id,
            "grid": {"major": major, "minor": minor},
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
            if body_id in samples:
                _fill_from_sample(
                    document, samples[body_id], directory / body_id, body_width
                )
            sh.services.svg.write(document, directory / body_id / "map.svg")
            sh.logger.info("Wrote %s", directory / body_id / "map.svg")
        if samples:
            shutil.copy2(SAMPLE / "ATTRIBUTION.md", directory / "ATTRIBUTION.md")
        (directory / MANIFEST).write_text(
            yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        sh.logger.info("Wrote %s", directory / MANIFEST)
        self._write_scripts(directory, manifest)

    def add_layers(self, directory: Path) -> None:
        """Give every template in a project the channel layers it lacks, and
        rewrite export.sh. Painted channels are left exactly as they are."""
        manifest = read_manifest(directory)
        for body_id in manifest["bodies"]:
            path = self._template(directory, body_id)
            document = sh.services.svg.read(path)
            added = sh.services.svg.add_channels(document)
            if added:
                shutil.copy2(path, path.with_name("map.svg.bak"))
                sh.services.svg.write(document, path)
                sh.logger.info("Added %s to %s", ", ".join(added), path)
        self._write_scripts(directory, manifest)

    def update_grids(self, directory: Path) -> None:
        """Redraw the grid layer of every template in a project, e.g. after
        the world's axial_tilt changed. Each SVG is copied to map.svg.bak
        first; every layer that is not shamash's is left as it is.
        """
        manifest = read_manifest(directory)
        grid = manifest["grid"]
        for body_id, body in manifest["bodies"].items():
            path = self._template(directory, body_id)
            document = sh.services.svg.read(path)
            for layer in self._owned_layers(
                body_id, body["width"], grid["major"], grid["minor"], directory
            ):
                sh.services.svg.put_layer(document, layer)
            shutil.copy2(path, path.with_name("map.svg.bak"))
            sh.services.svg.write(document, path)
            sh.logger.info("Redrew the grid of %s", path)
        self._write_scripts(directory, manifest)

    def georef(self, directory: Path) -> None:
        """Georeference every exported PNG of a project -- map.png and each
        channel -- for GDAL/QGIS: a world file (.pgw) for its placement and
        .png.aux.xml for its CRS, the body's equirectangular sphere. The
        height channel also gets the Scale/Offset that turn its grey into
        metres, so QGIS reads it as a DEM.

        Sizes are read from each PNG, so an export at any resolution is
        placed correctly. Bodies with no map.png yet are named in a warning;
        a project with no export at all is refused.
        """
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
        """Write qgis/project.json and the PyQGIS script that turns it into one
        .qgz per body. shamash never imports QGIS; the script runs inside it.
        """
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
                    "terrain": "../{}/terrain/dem.png".format(body_id),
                    "climate": "../{}/climate".format(body_id),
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
        self._write_setup_script(directory)

    def _write_setup_script(self, directory: Path) -> None:
        """setup.sh: every derived file of the project, regenerated in order,
        through the same Python that wrote it -- so a project started from a
        development checkout keeps using that checkout."""
        shamash = "{} -m shamash".format(shlex.quote(sys.executable))
        _write_script(
            directory / SETUP_SCRIPT,
            [
                "#!/usr/bin/env bash",
                "# Written by `shamash map init`/`layers`/`grid`; rerun any to regenerate.",
                "# Regenerates everything derived from map.yml and the SVGs: grid layers,",
                "# export.sh, the PNGs, their georeferencing, the QGIS projects and the",
                "# Blender scene. Save and close the SVGs in Inkscape first. The .qgz and",
                "# scene.blend are rebuilt from scratch: keep your own work in separate files.",
                "# Plates drawn in the latest <id>/tectonics/phase-N/plates.gpkg are",
                "# reconstructed first, and the terrain and its climate are built from them.",
                "set -euo pipefail",
                'cd "$(dirname "$0")"',
                "SHAMASH=({})".format(shamash),
                'QGIS_PYTHON="${QGIS_PYTHON:-python3}"',
                'BLENDER="${BLENDER:-blender}"',
                "",
                '"${SHAMASH[@]}" map layers .',
                '"${SHAMASH[@]}" map tectonics .',
                '"${SHAMASH[@]}" map terrain .',
                '"${SHAMASH[@]}" map climate .',
                '"${SHAMASH[@]}" map grid .',
                "./{}".format(EXPORT_SCRIPT),
                '"${SHAMASH[@]}" map georef .',
                '"${SHAMASH[@]}" map qgis .',
                'QT_QPA_PLATFORM=offscreen "$QGIS_PYTHON" qgis/build_project.py --overwrite',
                '"${SHAMASH[@]}" map blender .',
                '"$BLENDER" -b --python-exit-code 1 -P blender/build_scene.py -- --overwrite',
            ],
        )

    def _write_export_script(self, directory: Path, manifest: dict) -> None:
        """export.sh: every PNG Blender and QGIS read, through Inkscape's own
        command line, one file per run. The colour map hides the grid and
        the channels; each channel is exported alone at page size (hidden
        layers are shown in memory first; the SVG on disk is not touched),
        height as 16-bit grey filled with the sea-level grey, so unpainted
        ground is 0 m rather than the white Inkscape would otherwise give it.
        """
        channels = sh.services.svg.CHANNELS
        lines = [
            "#!/usr/bin/env bash",
            "# Written by `shamash map init`/`layers`/`grid`; rerun any to regenerate.",
            "# Exports each body's map.png (no grid, no channels) and one PNG per",
            "# channel, from Inkscape. Then: shamash map georef, map qgis, map blender.",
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
        """Every layer shamash draws in a body's template: the grid, for a
        body with moons their ground tracks, and once its plates have been
        reconstructed (`map tectonics`), the present-day continents and
        plates."""
        tracks = self._ground_tracks(body_id, width)
        tectonics = self._tectonics(directory, body_id, width)
        return (
            [self._grid(body_id, width, major, minor)]
            + ([tracks] if tracks else [])
            + ([tectonics] if tectonics else [])
        )

    def _tectonics(self, directory: Path, body_id: str, width: int):
        """The owned tectonics layer: the latest reconstruction at 0 Ma --
        the continents as a fill to paint over, the plates as outlines. None
        before build_tectonics.py has written one. Owned layers stay out of
        map.png, so this is a guide, never part of the map."""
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

    def _ground_tracks(self, body_id: str, width: int):
        """The owned orbits layer: one sublayer per moon, holding the path of
        the point directly beneath it over the Blender loop. None for a body
        without moons."""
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
        """The owned grid layer: minor and major graticule, and the tropics
        and polar circles for a body that has them."""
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
        """Tropics and polar circles in degrees, both hemispheres; empty for a
        body without them, with a warning when only the tilt is missing."""
        body = sh.god.summons(body_id)
        if not sh.utils.provides(type(body), "tropic_latitude"):
            return ()
        try:
            tropic = math.degrees(body.tropic_latitude)
        except sh.core.exceptions.MissingModelDataError:
            sh.logger.warning(
                "%s has no axial_tilt; its map is drawn without tropics and "
                "polar circles. Set one and run `shamash map grid` to add them.",
                body_id,
            )
            return ()
        polar = 90.0 - tropic
        return (tropic, -tropic, polar, -polar)


def _fill_from_sample(document, source: Path, body_dir: Path, width: int) -> None:
    """Paint a template with a body's shipped sample, linked rather than
    embedded from <body>/assets/: colour in the surface layer, each raster
    channel in its channel, lakes in the water channel, and the coastline
    as a hidden layer of its own -- a vector reference to redraw from, not
    part of the exported map."""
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
    """An executable script, replaced atomically: setup.sh rewrites itself
    (through `map layers`) while bash is still reading it, and a new inode
    keeps the running bash on the old file. Always LF: written on Windows
    with CRLF, bash looks for an interpreter called `bash\\r`."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    temporary.chmod(0o755)
    os.replace(temporary, path)
    sh.logger.info("Wrote %s", path)


def png_header(path: Path) -> tuple:
    """(width, height, bit depth, colour type) from the IHDR chunk every PNG
    opens with: 8 signature bytes, a 4-byte length, b"IHDR", two big-endian
    uint32s, then one byte each. Colour type 0 is greyscale."""
    with open(path, "rb") as file:
        head = file.read(26)
    if head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise sh.core.exceptions.MapProjectError(str(path), "not a PNG")
    return struct.unpack(">IIBB", head[16:26])


def png_is_blank(path: Path) -> bool:
    """Whether every pixel of a PNG with alpha is fully transparent, which is
    what Inkscape exports where nothing is painted (as white at alpha 0).

    It reads the filtered scanlines without unfiltering them. Every PNG
    filter predicts a byte from the same byte of earlier pixels only (PNG
    spec section 9, https://www.w3.org/TR/png-3/#9Filters), so alpha is
    predicted from alpha alone: while all earlier alpha is zero, the
    prediction is zero and the filtered byte is the alpha itself. Hence
    every alpha is zero exactly when every filtered alpha byte is, and those
    are a strided slice of each row. Rows are streamed, so a 10000 px map
    never sits in memory.
    """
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
                return False  # Adam7: rows of seven passes, not `stride` long
            if kind != b"IDAT":
                continue
            rows += inflate.decompress(data)
            while len(rows) >= stride:
                if any(rows[i:stride:pixel].count(0) != width for i in alpha):
                    return False
                del rows[:stride]
    return True


def png_size(path: Path) -> tuple:
    """(width, height) in pixels."""
    return png_header(path)[:2]


def snapped_elevation(body_id: str, elevation) -> tuple:
    """((low, high) metres, sea-level grey 0-255) for a height map's range.

    Unpainted ground exports as one 8-bit grey, so sea level is only exact if
    0 m falls on one. A range straddling 0 is shifted (span kept) until it
    does, with a warning when that moved it; a range not straddling 0 is
    kept, and unpainted ground is its nearer end.
    """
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
    """World file and .aux.xml for one whole-globe PNG; with an elevation
    range, also the band Scale/Offset from its grey to metres."""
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
    """The six lines of an ESRI world file for a whole-globe equirectangular
    raster `width` px wide, in the metres of the body's equirectangular CRS.

    A pixel is 2*pi*R/width on a side; the world file names the *centre* of
    the top-left pixel, half a pixel in from the corner at (-pi*R, pi*R/2).
    """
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
    """A tectonics phase as project.json names it, relative to qgis/."""
    base = "../" + phase.relative_to(directory).as_posix()
    return {
        "name": phase.name,
        "gpkg": base + "/plates.gpkg",
        "seed": base + "/seed",
        "reconstructed": base + "/reconstructed",
    }


def project_world(directory: Path) -> Path | None:
    """The world a project's map.yml names; a relative path is read against
    the project, so one kept beside map.yml survives a move or another OS.
    None for the seed world."""
    world = read_manifest(directory)["world"]
    return None if world is None else directory / world


def read_manifest(directory: Path) -> dict:
    """A project's map.yml, refusing anything that is not one."""
    path = directory / MANIFEST
    if not path.is_file():
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "no {}; start a project with `shamash map init`".format(MANIFEST),
        )
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        manifest = {}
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
        if not 0 < placement(body, "climate", CLIMATE)["resolution"] <= 5:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.climate.resolution is in degrees per cell, more than 0 "
                "and at most 5".format(body_id),
            )
        if not 0 < placement(body, "terrain", TERRAIN)["resolution"] <= 1:
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "bodies.{}.terrain.resolution is in degrees per pixel, more than 0 "
                "and at most 1".format(body_id),
            )
        timeline = placement(body, "tectonics", TECTONICS)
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


def placement(entry: dict, key: str, defaults: dict) -> dict:
    """A body's map.yml mapping under `key`, over its defaults: a project
    from before the key existed, or one that sets only some of it, gets the
    rest from the defaults."""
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


def has_ocean(body_id: str, entry: dict) -> bool:
    """Whether a project's body has an ocean wherever its ground lies at or
    below sea level: its map.yml `ocean` when set, otherwise whether it has
    an atmosphere, since liquid water needs surface pressure. Projects from
    before the key existed get that default too."""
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
    """Every multiple of step within -limit..limit, so 0 is always a line;
    those that are also multiples of skip are left to the coarser grid."""
    count = math.floor(limit / step + 1e-9)
    values = [k * step for k in range(-count, count + 1)]
    if skip is None:
        return values
    return [
        v for v in values if not math.isclose(v / skip, round(v / skip), abs_tol=1e-9)
    ]
