from __future__ import annotations

import hashlib
import io
import json
import math
import shutil
import struct
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

import orogen.relief
import ruamel.yaml
import yaml
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import atmospheric

import shamash as sh

from shamash.services.cartography import placements, samples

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
WORLD_FILE = "world.yml"
MANIFEST_WIDTH = 4096
VIEW = {
    "ocean": True,
    "merged": False,
    "live": False,
    "render": {"start": None, "end": None, "frames": None},
}
EXPORT_SCRIPT = "export.sh"
BUILD_SCRIPT = "build.sh"
OLD_BUILD_SCRIPT = "setup.sh"
SCRIPT_HEADER = (
    "# Written by `shamash map init` and `map refresh`; rerun either to regenerate."
)

ELEVATION_RANGE = (-11200.0, 9200.0)

PLACEMENTS = {
    name: placements.defaults(section) for name, section in placements.SECTIONS.items()
}
CAMERA = PLACEMENTS["camera"]
OBSERVER = PLACEMENTS["observer"]
TECTONICS = PLACEMENTS["tectonics"]
TERRAIN = PLACEMENTS["terrain"]
CLIMATE = PLACEMENTS["climate"]
HYDROLOGY = PLACEMENTS["hydrology"]
DESERTS = PLACEMENTS["deserts"]
EROSION = PLACEMENTS["erosion"]
NEW_PROJECT_EROSION_MYR = 2.0
NETWORKS = PLACEMENTS["networks"]
TEXTURE = PLACEMENTS["texture"]
TEXTURE_LAYER = "shamash-texture"
TEXTURE_IMAGE = "shamash-texture-image"

WHOLE_CELL_RESOLUTIONS = tuple(n / 100 for n in range(1, 501) if 18000 % n == 0)

CITY_RADIUS = (0.12, 0.6)
OBJECT_SIZE = 0.15

ROAD_STYLES = (
    ("lane", "fill:none;stroke:#2a5a9a;stroke-width:0.05;stroke-dasharray:0.3,0.2"),
    ("track", "fill:none;stroke:#8a6a4a;stroke-width:0.04"),
    ("road", "fill:none;stroke:#a0522d;stroke-width:0.08"),
    ("highway", "fill:none;stroke:#8a2a1a;stroke-width:0.14"),
)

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
        samples_of: dict[str, str] | None = None,
        settings: dict | None = None,
    ) -> None:
        world = directory / WORLD_FILE
        own_world = (
            [world.resolve()]
            if world_path and Path(world_path).resolve() == world.resolve()
            else []
        )
        if directory.exists() and [
            entry.resolve() for entry in directory.iterdir()
        ] not in ([], own_world):
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "not empty; map init only starts a new project (a folder may hold "
                "nothing but its {})".format(WORLD_FILE),
            )
        body = self._surface(entity_id)
        widths = {entity_id: width}
        if sh.utils.provides(type(body), "moons"):
            widths.update({moon: moon_width for moon in body.moons})
        for body_id, body_width in widths.items():
            _check_template(body_id, body_width, major, minor)
        sample_names = (
            {body_id: body_id for body_id in widths}
            if world_path is None
            else {body_id: name for body_id, name in (samples_of or {}).items() if body_id in widths}
        )
        sample_root = samples.directory() if sample_names else None
        sampled = {
            body_id: sample_root / name
            for body_id, name in sample_names.items()
            if (sample_root / name).is_dir()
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
                "ocean": stored_ocean(body_id, {}),
                "camera": dict(CAMERA),
                "observer": dict(OBSERVER),
                "tectonics": dict(TECTONICS),
                "terrain": dict(TERRAIN),
                "climate": dict(CLIMATE),
                "hydrology": dict(HYDROLOGY),
                "erosion": {**EROSION, "duration": NEW_PROJECT_EROSION_MYR},
                "deserts": dict(DESERTS),
                "networks": dict(NETWORKS),
                "texture": dict(TEXTURE),
                "objects": {},
            }
            for body_id, body_width in widths.items()
        }
        for section, values in (settings or {}).items():
            unknown = set(values) - set(bodies[entity_id].get(section, {}))
            if section not in bodies[entity_id] or unknown:
                raise sh.core.exceptions.MapProjectError(
                    str(directory),
                    "{} has no setting {}".format(
                        section, ", ".join(sorted(unknown)) or "section"
                    ),
                )
            bodies[entity_id][section].update(values)

        directory.mkdir(parents=True, exist_ok=True)
        if world_path is None:
            sh.services.BaseService.new_world(world)
        elif not own_world:
            shutil.copyfile(world_path, world)
        shared = {
            "shamash_core": sh.__version__,
            "grid": {"major": major, "minor": minor},
            "refreshed": {"world": world_digest(world)},
        }
        for body_id, body_width in widths.items():
            (directory / body_id).mkdir(parents=True)
            template_path(directory, body_id).parent.mkdir()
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
            sh.services.svg.write(document, template_path(directory, body_id))
            sh.logger.info("Wrote %s", template_path(directory, body_id))
        if sampled:
            shutil.copy2(samples.ATTRIBUTION, directory / "ATTRIBUTION.md")
        for body_id, entry in bodies.items():
            path = manifest_path(directory, body_id)
            path.write_text(
                yaml.safe_dump({**shared, **entry}, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )
            sh.logger.info("Wrote %s", path)
        self._remove_scripts(directory)

    def refresh(self, directory: Path) -> None:
        manifest = read_manifest(directory)
        gone = [body_id for body_id in manifest["bodies"] if body_id not in sh.god.world]
        if gone:
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "maps {}, which the world no longer has: unmap them".format(", ".join(gone)),
            )
        for body_id, body in manifest["bodies"].items():
            path = self._template(directory, body_id)
            document = sh.services.svg.read(path)
            added = sh.services.svg.add_channels(document)
            for layer in self._owned_layers(
                body_id, body["width"], body["grid"]["major"], body["grid"]["minor"], directory
            ):
                sh.services.svg.put_layer(document, layer)
            texture = self._texture(directory, body_id, body["width"])
            if texture is not None:
                sh.services.svg.put_layer(document, texture, index=0)
            if sh.services.svg.write(document, path, backup=path.with_name("map.svg.bak")):
                sh.logger.info(
                    "Refreshed %s%s",
                    path,
                    " (added {})".format(", ".join(added)) if added else "",
                )
            if sh.services.photoshop.painter(body) == "photoshop":
                sh.services.photoshop.template(directory, body_id, body)
        for body_id in manifest["bodies"]:
            for path in sh.services.climate.write_maps(
                sh.services.climate.climate_directory(directory, body_id)
            ):
                sh.logger.info("Drew %s", path)
        self._remove_scripts(directory)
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
                    "than %s",
                    body_id,
                    template_path(Path(), body_id).as_posix(),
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
        for body_id, entry in manifest["bodies"].items():
            qgis = qgis_folder(directory, body_id)
            qgis.mkdir(exist_ok=True)
            sh.utils.write_if_changed(
                qgis / "project.json",
                json.dumps(
                    {
                        "shamash_core": sh.__version__,
                        "bodies": [self._qgis_body(directory, body_id, entry)],
                    },
                    indent=2,
                )
                + "\n",
            )
            sh.utils.write_if_changed(
                qgis / "build_project.py",
                (APPS / "qgis" / "build_project.py").read_text(encoding="utf-8"),
            )
            sh.logger.info(
                "Wrote %s. Build the project with QGIS's Python: "
                "QT_QPA_PLATFORM=offscreen python3 %s -- or in QGIS's Python console: "
                "exec(open(%r).read(), {'__file__': %r})",
                qgis / "project.json",
                qgis / "build_project.py",
                str((qgis / "build_project.py").resolve()),
                str((qgis / "build_project.py").resolve()),
            )

    def _qgis_body(self, directory: Path, body_id: str, entry: dict) -> dict:
        folder = directory / body_id

        def seen_from_qgis(path: Path) -> str:
            return "../" + path.relative_to(folder).as_posix()

        return {
            "id": body_id,
            "name": self._surface(body_id).name or body_id,
            "raster": seen_from_qgis(folder / "map.png"),
            "tectonics": [
                _qgis_tectonics(seen_from_qgis(folder), folder.name)
                for folder in sh.services.tectonics.tectonic_folders(directory, body_id)
            ],
            "terrain": seen_from_qgis(
                sh.services.terrain.current_dem(directory, body_id, entry)
            ),
            "erosion": seen_from_qgis(sh.services.erosion.erosion_directory(directory, body_id)),
            "continents": seen_from_qgis(
                sh.services.terrain.continents_path(directory, body_id)
            ),
            "areas": seen_from_qgis(sh.services.areas.areas_path(directory, body_id)),
            "deserts": seen_from_qgis(sh.services.deserts.deserts_directory(directory, body_id)),
            "networks": seen_from_qgis(sh.services.networks.networks_directory(directory, body_id)),
            "fixed_cities": seen_from_qgis(
                sh.services.networks.fixed_cities_path(directory, body_id)
            ),
            "climate": seen_from_qgis(sh.services.climate.climate_directory(directory, body_id)),
            "hydrology": seen_from_qgis(sh.services.hydrology.hydrology_directory(directory, body_id)),
            "convection": seen_from_qgis(folder / "tectonics" / "convection"),
            "elevation": snapped_elevation(body_id, entry["elevation"])[0],
            "ramp": [list(stop) for stop in orogen.relief.RAMP],
            "crs": {
                **{projection: self.crs(body_id, projection) for projection in PROJECTIONS},
                "equirectangular-180": self.crs(body_id, "equirectangular", 180.0),
            },
        }

    def _template(self, directory: Path, body_id: str) -> Path:
        path = template_path(directory, body_id)
        if not path.is_file():
            raise sh.core.exceptions.MapProjectError(
                str(path), "missing; {} maps {}".format(manifest_path(directory, body_id), body_id)
            )
        return path

    def _remove_scripts(self, directory: Path) -> None:
        for name in (BUILD_SCRIPT, EXPORT_SCRIPT, OLD_BUILD_SCRIPT):
            old = directory / name
            if not old.is_file():
                continue
            if old.read_text(encoding="utf-8").splitlines()[1:2] == [SCRIPT_HEADER]:
                old.unlink()
                sh.logger.info("Removed %s: `shamash map build` replaces it", old)
            else:
                sh.logger.warning(
                    "%s is not one shamash wrote, so it was left; `shamash map build` is the build now",
                    old,
                )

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
                folder / "reconstructed"
                for folder in reversed(sh.services.tectonics.tectonic_folders(directory, body_id))
                if any((folder / "reconstructed").glob("*_0Ma.geojson"))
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

    def _texture(self, directory: Path, body_id: str, width: int):
        path = sh.services.texture.output(directory, body_id)
        if not path.is_file():
            return None
        layer = sh.services.svg.base_layer(TEXTURE_LAYER, "shamash: texture")
        sh.services.svg.image(
            layer, TEXTURE_IMAGE, sh.services.snapshots.href(directory, body_id, path), width
        )
        return layer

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

        rings = self._auroral_rings(body_id)
        if rings:
            sublayer = sh.services.svg.owned_layer(
                "shamash-grid-aurora", "auroral ovals"
            )
            sh.services.svg.lines(
                sublayer,
                " ".join(sh.services.svg.track(ring, width) for ring in rings),
                "#30a050",
                3.0 * scale,
            )
            grid.append(sublayer)
        return grid

    def _auroral_rings(self, body_id: str) -> list:
        magnetosphere = sh.god.summons_companion(body_id, sh.models.Magnetosphere)
        if magnetosphere is None:
            return []
        try:
            oval = magnetosphere.auroral_oval
        except sh.core.exceptions.MissingModelDataError as error:
            sh.logger.warning(
                "%s's map is drawn without auroral ovals: %s", body_id, error.message
            )
            return []
        if oval is None:
            return []
        return [
            _small_circle(*pole, math.pi / 2 - edge)
            for pole in (
                magnetosphere.north_magnetic_pole,
                magnetosphere.south_magnetic_pole,
            )
            for edge in oval
        ]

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


def _small_circle(lat, lon, radius, step=math.radians(1.0)) -> list:
    points = []
    for k in range(round(2 * math.pi / step) + 1):
        bearing = k * step
        point_lat = math.asin(
            math.sin(lat) * math.cos(radius)
            + math.cos(lat) * math.sin(radius) * math.cos(bearing)
        )
        point_lon = lon + math.atan2(
            math.sin(bearing) * math.sin(radius) * math.cos(lat),
            math.cos(radius) - math.sin(lat) * math.sin(point_lat),
        )
        points.append(
            (
                math.degrees(point_lat),
                (math.degrees(point_lon) + 180) % 360 - 180,
            )
        )
    return points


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
                "../assets/" + name,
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
    sh.utils.write_if_changed(
        png.with_suffix(".pgw"), "\n".join(map(repr, world_file(radius, width))) + "\n"
    )
    sh.utils.write_if_changed(
        png.with_name(png.name + ".aux.xml"),
        '<PAMDataset>\n  <SRS dataAxisToSRSAxisMapping="1,2">{}</SRS>\n{}'
        "</PAMDataset>\n".format(escape(wkt), band),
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


def _qgis_tectonics(base: str, name: str) -> dict:
    return {
        "name": name,
        "gpkg": base + "/plates.gpkg",
        "seed": base + "/seed",
        "reconstructed": base + "/reconstructed",
    }


def project_world(directory: Path) -> Path:
    read_manifest(directory)
    world = directory / WORLD_FILE
    if not world.is_file():
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "no {}: a project's world lives beside its body folders".format(WORLD_FILE),
        )
    return world


def manifest_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / MANIFEST


def mapped_bodies(directory: Path) -> list:
    if not directory.is_dir():
        return []
    return sorted(
        entry.name for entry in directory.iterdir() if (entry / MANIFEST).is_file()
    )


def template_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / "inkscape" / "map.svg"


def qgis_folder(directory: Path, body_id: str) -> Path:
    return directory / body_id / "qgis"


def read_manifest(directory: Path) -> dict:
    if (directory / MANIFEST).is_file():
        convert_single_manifest(directory)
    bodies = mapped_bodies(directory)
    if not bodies:
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "no <body>/{}; start a project with `shamash map init`".format(MANIFEST),
        )
    moved = [body_id for body_id in bodies if move_into_app_folders(directory, body_id)]
    if moved and (directory / "qgis").is_dir():
        sh.logger.warning(
            "%s is no longer read: each body's QGIS project is built in <body>/qgis/ "
            "now, so you can delete it",
            directory / "qgis",
        )
    return {
        "bodies": {
            body_id: read_body(manifest_path(directory, body_id), body_id)
            for body_id in bodies
        }
    }


def move_into_app_folders(directory: Path, body_id: str) -> bool:
    old = directory / body_id / "map.svg"
    new = template_path(directory, body_id)
    if not old.is_file():
        return False
    if new.is_file():
        raise sh.core.exceptions.MapProjectError(
            str(old),
            "and {} both exist; delete one or the other, then run again".format(new),
        )
    new.parent.mkdir(exist_ok=True)
    for name in ("map.svg.bak", "map.svg"):
        if (old.parent / name).is_file():
            document = sh.services.svg.read(old.parent / name)
            sh.services.svg.link_one_folder_up(document)
            sh.services.svg.write(document, new.parent / name)
            (old.parent / name).unlink()
    sh.logger.warning(
        "Moved %s into %s; its image links now point one folder up", old, new.parent
    )
    return True


def read_body(path: Path, body_id: str) -> dict:
    body = yaml.safe_load(path.read_text(encoding="utf-8"))
    return checked_body(path, body_id, body if isinstance(body, dict) else {})


def mapped_planet(manifest: dict) -> str:
    planets = [
        body_id
        for body_id in manifest["bodies"]
        if sh.utils.provides(type(sh.god.summons(body_id)), "moons")
    ]
    if len(planets) != 1:
        raise sh.core.exceptions.MapProjectError(
            ", ".join(manifest["bodies"]),
            "the project maps {} planets ({}); the Blender orbit scene and a "
            "command without --body need exactly one".format(
                len(planets), ", ".join(planets) or "none"
            ),
        )
    return planets[0]


def convert_single_manifest(directory: Path) -> None:
    root = directory / MANIFEST
    round_trip = _round_trip()
    document = round_trip.load(root.read_text(encoding="utf-8"))
    _check_world_entry(root, dict(document))
    already = mapped_bodies(directory)
    if already:
        raise sh.core.exceptions.MapProjectError(
            str(root),
            "is a single-file map, but {} already have their own {}; delete one "
            "or the other (an interrupted conversion leaves both: delete the "
            "body files and open the project again)".format(", ".join(already), MANIFEST),
        )
    if "bodies" not in document or "grid" not in document:
        raise sh.core.exceptions.MapProjectError(str(root), "missing bodies or grid")
    shared = {
        key: document[key]
        for key in ("shamash_core", "grid", "refreshed")
        if key in document
    }
    bodies = {}
    for body_id, entry in document["bodies"].items():
        body = ruamel.yaml.comments.CommentedMap(shared)
        body.update(entry)
        bodies[body_id] = checked_body(root, body_id, body)
    for body_id, body in bodies.items():
        path = manifest_path(directory, body_id)
        path.parent.mkdir(exist_ok=True)
        _write_body(path, body_id, round_trip, body)
    root.replace(root.with_name(MANIFEST + ".bak"))
    sh.logger.warning(
        "Converted %s into one %s per body (%s); the old file is %s",
        root,
        MANIFEST,
        ", ".join(bodies),
        root.with_name(MANIFEST + ".bak"),
    )


def checked_body(path: Path, body_id: str, body: dict) -> dict:
    if not {"width", "elevation", "grid"} <= set(body):
        raise sh.core.exceptions.MapProjectError(
            str(path), "needs width, elevation and grid (got {!r})".format(body)
        )
    grid = body["grid"]
    if (
        not isinstance(grid, dict)
        or set(grid) != {"major", "minor"}
        or not all(isinstance(v, (int, float)) and v > 0 for v in grid.values())
    ):
        raise sh.core.exceptions.MapProjectError(
            str(path), "grid takes major and minor, in degrees > 0 (got {!r})".format(grid)
        )
    if not isinstance(body.get("ocean", False), bool):
        raise sh.core.exceptions.MapProjectError(str(path), "ocean must be true or false")
    _check_wells(path, body.get("wells", []))
    if body.get("painter", "inkscape") not in sh.services.photoshop.PAINTERS:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "painter is {} (got {!r})".format(
                " or ".join(sh.services.photoshop.PAINTERS), body["painter"]
            ),
        )
    view = body.get("view", {})
    switches = [key for key in VIEW if key != "render"]
    if (
        not isinstance(view, dict)
        or set(view) - set(VIEW)
        or not all(isinstance(view.get(key, VIEW[key]), bool) for key in switches)
    ):
        raise sh.core.exceptions.MapProjectError(
            str(path), "view takes ocean, merged and live, true or false (got {!r})".format(view)
        )
    render = view.get("render", VIEW["render"])
    if (
        not isinstance(render, dict)
        or set(render) - set(VIEW["render"])
        or not all(_whole_or_none(render.get(key), 0) for key in ("start", "end"))
        or not _whole_or_none(render.get("frames"), 1)
    ):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "view.render takes start and end (whole Myr before the present, 0 or "
            "more) and frames (1 or more), each a number or empty (got {!r})".format(render),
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
    _check_placement(path, body_id, body, "texture", TEXTURE)
    for section in AREA_SECTIONS:
        fid = placement(body, section, PLACEMENTS[section])["area"]
        if fid < 0 or fid != int(fid):
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "{}.area is the fid of a feature in {}/areas.gpkg, or 0 "
                "for everywhere (got {!r})".format(section, body_id, fid),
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
            "networks takes a whole number of cities >= 1, the largest "
            "city's population > 0, a zipf exponent > 0, spacing >= 0 (km around "
            "the largest city), a whole-number seed, navigable > 0 (m3/s from "
            "which a river carries boats) and sea_lanes 0 or 1 (got {!r})".format(networks),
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
            "erosion takes duration >= 0 (Myr, 0 is off), erodibility > 0, "
            "deposition >= 0, glacial >= 0 and a whole number of steps >= 1 "
            "(got {!r})".format(erosion),
        )
    if placement(body, "hydrology", HYDROLOGY)["river_discharge"] <= 0:
        raise sh.core.exceptions.MapProjectError(
            str(path), "hydrology.river_discharge is in m3/s and must be more than 0"
        )
    if not 0 < placement(body, "climate", CLIMATE)["resolution"] <= 5:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "climate.resolution is in degrees per cell, more than 0 and at most 5",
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
            "climate takes itcz_reach, dry_damping and humidity in "
            "0 to 1 (how far the rain belt follows the sun, how much hotter dry "
            "land runs, the assumed relative humidity), rainfall > 0 (mm/day), "
            "inland_scale > 0 (km moisture reaches inland) and mixed_layer > 0 "
            "(m of ocean) (got {!r})".format(climate),
        )
    if not 0 < placement(body, "terrain", TERRAIN)["resolution"] <= 1:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "terrain.resolution is in degrees per pixel, more than 0 and at most 1",
        )
    _check_whole_cells(path, body_id, body, "terrain", TERRAIN)
    if placement(body, "terrain", TERRAIN)["continents"] not in (0, 1):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "terrain.continents is 0 for the reconstructed continents "
            "at 0 Ma or 1 for those drawn in {}/continents.gpkg".format(body_id),
        )
    terrain = placement(body, "terrain", TERRAIN)
    if terrain["fresh"] not in (0, 1) or terrain["clip"] not in (0, 1):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "terrain.fresh is 0 to build on the existing DEM or 1 for a "
            "new one, and terrain.clip 1 to clip a new one to the area or 0 to "
            "build it over the whole globe",
        )
    timeline = placement(body, "tectonics", TECTONICS)
    if not 0 < timeline["resolution"] <= 5:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "tectonics.resolution is in degrees per cell, more than 0 and at most 5",
        )
    _check_whole_cells(path, body_id, body, "tectonics", TECTONICS)
    if timeline["drawn"] not in (0, 1):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "tectonics.drawn is 0 for a drawing at the start of the snapshot or 1 "
            "for one at its end (a reverse run)",
        )
    if not 0 < timeline["step"] <= timeline["duration"]:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "tectonics needs 0 < step <= duration, in Myr (got {!r})".format(timeline),
        )
    if placement(body, "camera", CAMERA)["distance"] <= 1:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "camera.distance is in body radii from its centre, so it must be more than 1",
        )
    return body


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
    if body_id not in read_manifest(directory)["bodies"]:
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "maps no body {!r} (no {})".format(body_id, manifest_path(directory, body_id)),
        )
    path = manifest_path(directory, body_id)
    round_trip = _round_trip()
    body = round_trip.load(path.read_text(encoding="utf-8"))
    if section not in body:
        body[section] = {}
    body[section].update(values)
    _write_body(path, body_id, round_trip, body)
    sh.logger.info("Set %s %s in %s", section, values, path)


def remove_body_key(directory: Path, body_id: str, key: str) -> None:
    path = manifest_path(directory, body_id)
    round_trip = _round_trip()
    body = round_trip.load(path.read_text(encoding="utf-8"))
    if key not in body:
        return
    del body[key]
    _write_body(path, body_id, round_trip, body)
    sh.logger.info("Removed %s from %s", key, path)


def set_body_painter(directory: Path, body_id: str, painter: str) -> None:
    if body_id not in read_manifest(directory)["bodies"]:
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "maps no body {!r} (no {})".format(body_id, manifest_path(directory, body_id)),
        )
    path = manifest_path(directory, body_id)
    round_trip = _round_trip()
    body = round_trip.load(path.read_text(encoding="utf-8"))
    body["painter"] = painter
    checked_body(path, body_id, dict(body))
    _write_body(path, body_id, round_trip, body)
    sh.logger.info("%s paints in %s now", body_id, painter)


def set_body_view(directory: Path, body_id: str, view: dict) -> None:
    if body_id not in read_manifest(directory)["bodies"]:
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "maps no body {!r} (no {})".format(body_id, manifest_path(directory, body_id)),
        )
    path = manifest_path(directory, body_id)
    round_trip = _round_trip()
    body = round_trip.load(path.read_text(encoding="utf-8"))
    body.setdefault("view", {}).update(view)
    checked_body(path, body_id, dict(body))
    _write_body(path, body_id, round_trip, body)
    sh.logger.info("%s's map view: %s", body_id, view)


def painting_path(directory: Path, body_id: str) -> Path:
    entry = read_body(manifest_path(directory, body_id), body_id)
    if sh.services.photoshop.painter(entry) == "photoshop":
        return sh.services.photoshop.psd_path(directory, body_id)
    return template_path(directory, body_id)


def set_body_wells(directory: Path, body_id: str, wells: list) -> None:
    if body_id not in read_manifest(directory)["bodies"]:
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "maps no body {!r} (no {})".format(body_id, manifest_path(directory, body_id)),
        )
    path = manifest_path(directory, body_id)
    round_trip = _round_trip()
    body = round_trip.load(path.read_text(encoding="utf-8"))
    body["wells"] = wells
    _write_body(path, body_id, round_trip, body)
    sh.logger.info("Set %d convection wells in %s", len(wells), path)


def unmap_bodies(directory: Path, body_ids: list) -> None:
    mapped = [body_id for body_id in body_ids if body_id in read_manifest(directory)["bodies"]]
    for body_id in mapped:
        path = manifest_path(directory, body_id)
        path.replace(path.with_name(MANIFEST + ".bak"))
    if mapped:
        sh.logger.info(
            "Unmapped %s; their folders stay, each %s renamed to %s.bak",
            ", ".join(mapped),
            MANIFEST,
            MANIFEST,
        )


def _check_world_entry(path: Path, manifest: dict) -> None:
    if "world" not in manifest:
        return
    own = path.parent / WORLD_FILE
    named = manifest["world"]
    if named is not None and (path.parent / named).resolve() == own.resolve():
        return
    fix = (
        "write the seed world there with `shamash new {}`".format(own)
        if named is None
        else "move {} to {}".format(named, own)
    )
    raise sh.core.exceptions.MapProjectError(
        str(path),
        "world: {!r} is outside the project; a project's world is always its {}: "
        "{}, then delete the world: line".format(named, WORLD_FILE, fix),
    )


def world_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_refresh(directory: Path) -> None:
    digest = world_digest(project_world(directory))
    round_trip = _round_trip()
    for body_id in mapped_bodies(directory):
        path = manifest_path(directory, body_id)
        body = round_trip.load(path.read_text(encoding="utf-8"))
        body["refreshed"] = {"world": digest}
        _write_body(path, body_id, round_trip, body)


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


def _write_body(path: Path, body_id: str, round_trip: ruamel.yaml.YAML, body) -> None:
    checked_body(path, body_id, body)
    stream = io.StringIO()
    round_trip.dump(body, stream)
    text = stream.getvalue()
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    sh.utils.replace_file(temporary, path)


def _check_wells(path: Path, wells) -> None:
    def fine(well) -> bool:
        return (
            isinstance(well, dict)
            and set(well) == {"lon", "lat", "kind"}
            and well["kind"] in ("up", "down")
            and all(
                isinstance(well[key], (int, float)) and not isinstance(well[key], bool)
                for key in ("lon", "lat")
            )
            and -180 <= well["lon"] <= 180
            and -90 <= well["lat"] <= 90
        )

    if not isinstance(wells, list) or not all(fine(well) for well in wells):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "wells is a list of {{lon, lat, kind}}, lon -180..180, lat -90..90, "
            "kind up or down (got {!r})".format(wells),
        )


def placement(entry: dict, key: str, defaults: dict) -> dict:
    settings = {**defaults, **entry.get(key, {})}
    if sh.services.previews.previewed(key) and key in sh.services.previews.DEGREE_STEPS:
        settings["resolution"] = sh.services.previews.resolution()
    return settings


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
            "{} takes numbers for {} (got {!r})".format(key, ", ".join(defaults), given),
        )


def _check_whole_cells(path: Path, body_id: str, body: dict, key: str, defaults: dict):
    resolution = placement(body, key, defaults)["resolution"]
    cells = 180 / resolution
    if abs(cells - round(cells)) > 1e-6:
        nearest = sorted(WHOLE_CELL_RESOLUTIONS, key=lambda r: abs(r - resolution))
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "{}.resolution must divide 180 degrees into whole cells, "
            "like {:g} or {:g} (got {!r})".format(key, nearest[0], nearest[1], resolution),
        )


def _check_objects(path: Path, body_id: str, recipes) -> None:
    import orogen.suitability

    def refuse(problem: str):
        raise sh.core.exceptions.MapProjectError(
            str(path), "objects: {}".format(problem)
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


def _whole_or_none(value, least: int) -> bool:
    return value is None or (type(value) is int and value >= least)


def view_of(entry: dict) -> dict:
    return {**VIEW, **entry.get("view", {})}


def has_ocean(body_id: str, entry: dict) -> bool:
    return stored_ocean(body_id, entry) and boiled_off(body_id) is None


def stored_ocean(body_id: str, entry: dict) -> bool:
    if "ocean" in entry:
        return entry["ocean"]
    return sh.god.summons_companion(body_id, sh.models.Atmosphere) is not None


def boiled_off(body_id: str) -> dict | None:
    atmosphere = sh.god.summons_companion(body_id, sh.models.Atmosphere)
    if atmosphere is None:
        return None
    surface = sum(sh.god.summons(body_id).surface_temperature) / 2
    boiling = atmospheric.water_boiling_point(atmosphere.atmospheric_pressure)
    critical = surface >= nd_constants.WATER_CRITICAL_TEMPERATURE
    if surface < boiling and not critical:
        return None
    return {
        "surface_c": surface - 273.15,
        "boiling_c": boiling - 273.15,
        "pressure_bar": atmosphere.atmospheric_pressure / 1e5,
        "critical": critical,
        "critical_c": nd_constants.WATER_CRITICAL_TEMPERATURE - 273.15,
    }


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
