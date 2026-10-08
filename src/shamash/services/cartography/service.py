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
import shutil
import struct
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
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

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
        bodies = {entity_id: width}
        if sh.utils.provides(type(body), "moons"):
            bodies.update({moon: moon_width for moon in body.moons})
        for body_id, body_width in bodies.items():
            _check_template(body_id, body_width, major, minor)

        manifest = {
            "shamash_core": sh.__version__,
            "world": None if world_path is None else str(Path(world_path).resolve()),
            "body": entity_id,
            "grid": {"major": major, "minor": minor},
            "bodies": bodies,
        }
        for body_id, body_width in bodies.items():
            (directory / body_id).mkdir(parents=True)
            document = sh.services.svg.document(body_width)
            sh.services.svg.put_layer(
                document, self._grid(body_id, body_width, major, minor)
            )
            sh.services.svg.write(document, directory / body_id / "map.svg")
            sh.logger.info("Wrote %s", directory / body_id / "map.svg")
        (directory / MANIFEST).write_text(
            yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        sh.logger.info("Wrote %s", directory / MANIFEST)

    def update_grids(self, directory: Path) -> None:
        """Redraw the grid layer of every template in a project, e.g. after
        the world's axial_tilt changed. Each SVG is copied to map.svg.bak
        first; every layer that is not shamash's is left as it is.
        """
        manifest = read_manifest(directory)
        grid = manifest["grid"]
        for body_id, width in manifest["bodies"].items():
            path = directory / body_id / "map.svg"
            if not path.is_file():
                raise sh.core.exceptions.MapProjectError(
                    str(path), "missing; map.yml lists {} as a body".format(body_id)
                )
            document = sh.services.svg.read(path)
            sh.services.svg.put_layer(
                document, self._grid(body_id, width, grid["major"], grid["minor"])
            )
            shutil.copy2(path, path.with_name("map.svg.bak"))
            sh.services.svg.write(document, path)
            sh.logger.info("Redrew the grid of %s", path)

    def georef(self, directory: Path) -> None:
        """Georeference every exported map.png in a project for GDAL/QGIS: a
        world file (map.pgw) for its placement and map.png.aux.xml for its
        CRS, the body's equirectangular sphere.

        The size is read from the PNG itself, so an export at any resolution
        is placed correctly. Bodies not exported yet are named in a warning;
        a project with no export at all is refused.
        """
        manifest = read_manifest(directory)
        missing = []
        for body_id in manifest["bodies"]:
            png = directory / body_id / "map.png"
            if not png.is_file():
                missing.append(body_id)
                continue
            width, height = png_size(png)
            if width != 2 * height:
                raise sh.core.exceptions.MapProjectError(
                    str(png),
                    "{} x {} px is not 2:1, so it cannot be a whole equirectangular "
                    "map; export the page, not the drawing".format(width, height),
                )
            radius = self._surface(body_id).radius
            png.with_suffix(".pgw").write_text(
                "\n".join(map(repr, world_file(radius, width))) + "\n", encoding="utf-8"
            )
            png.with_name("map.png.aux.xml").write_text(
                '<PAMDataset>\n  <SRS dataAxisToSRSAxisMapping="1,2">{}</SRS>\n'
                "</PAMDataset>\n".format(escape(self.crs(body_id, "equirectangular"))),
                encoding="utf-8",
            )
            sh.logger.info("Georeferenced %s (%d x %d px)", png, width, height)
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
                    "crs": {
                        projection: self.crs(body_id, projection)
                        for projection in PROJECTIONS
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

    def _surface(self, entity_id: str):
        body = sh.god.summons(entity_id)
        if not sh.utils.provides(type(body), "radius"):
            raise sh.core.exceptions.NoSurfaceError(
                entity_id, type(body).__name__, "map", surface_types()
            )
        return body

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


def png_size(path: Path) -> tuple:
    """(width, height) in pixels, from the IHDR chunk every PNG opens with:
    8 signature bytes, a 4-byte length, b"IHDR", then two big-endian uint32s.
    """
    with open(path, "rb") as file:
        head = file.read(24)
    if head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise sh.core.exceptions.MapProjectError(str(path), "not a PNG")
    return struct.unpack(">II", head[16:24])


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
    return manifest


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
