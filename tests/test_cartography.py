"""The CRS generator, checked against PROJ itself rather than against text.

A WKT string that merely looks right proves nothing; every CRS here is
parsed by pyproj, and the projected ones are made to move real points, so a
wrong parameter or a swapped axis fails on geometry instead of slipping past
a string comparison.
"""

import contextlib
import io
import logging
import math
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import pyproj
import yaml

import shamash as sh
from shamash import cli
from tests.worlds import clean_process_world, computed, quiet_logging, seed_world

BODIES = ("sol", "earth", "earth_moon_1")


def crs_of(entity_id, projection="geographic", central_meridian=0.0):
    """(pyproj CRS, body radius) for an entity of the seed world."""
    with computed():
        wkt = sh.services.CartographyService().crs(
            entity_id, projection, central_meridian
        )
        radius = sh.god.summons(entity_id).radius
    return pyproj.CRS.from_wkt(wkt), radius


def project(entity_id, projection, lon, lat, central_meridian=0.0):
    """(x, y) of a lon/lat on the body, through its own geographic CRS."""
    target, radius = crs_of(entity_id, projection, central_meridian)
    source, _ = crs_of(entity_id)
    transformer = pyproj.Transformer.from_crs(source, target, always_xy=True)
    return transformer.transform(lon, lat), radius


class EveryBodyEveryProjection(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_proj_reads_a_sphere_of_the_bodys_radius(self):
        for entity_id in BODIES:
            for projection in sh.services.cartography.PROJECTIONS:
                with self.subTest(entity=entity_id, projection=projection):
                    crs, radius = crs_of(entity_id, projection)
                    self.assertEqual(crs.is_geographic, projection == "geographic")
                    self.assertEqual(crs.is_projected, projection != "geographic")
                    self.assertEqual(crs.ellipsoid.semi_major_metre, radius)
                    self.assertEqual(crs.ellipsoid.semi_minor_metre, radius)


class Axes(unittest.TestCase):
    """Axis order and direction as IAU defines them. The geometry tests go
    through the body's own geographic CRS with always_xy, which normalises
    the axes on both sides, so a swapped axis would pass every one of them.
    A GIS reading the CRS does not normalise anything.
    """

    EXPECTED = {
        "geographic": ["north", "east"],
        "north-polar": ["south", "south"],
        "south-polar": ["north", "north"],
    }

    def setUp(self):
        quiet_logging(self)

    def test_axes_match_iau(self):
        for projection in sh.services.cartography.PROJECTIONS:
            with self.subTest(projection=projection):
                crs, _ = crs_of("earth", projection)
                directions = [axis.direction for axis in crs.axis_info]
                self.assertEqual(
                    directions, self.EXPECTED.get(projection, ["east", "north"])
                )


class Geometry(unittest.TestCase):
    """Closed-form positions on a sphere of radius R, to the millimetre."""

    def setUp(self):
        quiet_logging(self)

    def assertProjects(self, projection, lon, lat, expected_x, expected_y, **kw):
        (x, y), radius = project("earth", projection, lon, lat, **kw)
        self.assertAlmostEqual(x, expected_x(radius), delta=1e-3)
        self.assertAlmostEqual(y, expected_y(radius), delta=1e-3)

    def test_equirectangular_is_arc_length_along_the_equator(self):
        self.assertProjects(
            "equirectangular", 90, 0, lambda r: r * math.pi / 2, lambda r: 0
        )

    def test_sinusoidal_reaches_half_the_circumference_at_180(self):
        self.assertProjects("sinusoidal", 180, 0, lambda r: r * math.pi, lambda r: 0)

    def test_mollweide_reaches_2_root_2_r_at_180(self):
        self.assertProjects(
            "mollweide", 180, 0, lambda r: 2 * math.sqrt(2) * r, lambda r: 0
        )

    def test_each_polar_projection_is_centred_on_its_pole(self):
        self.assertProjects("north-polar", 0, 90, lambda r: 0, lambda r: 0)
        self.assertProjects("south-polar", 0, -90, lambda r: 0, lambda r: 0)

    def test_transverse_mercator_follows_its_central_meridian(self):
        self.assertProjects(
            "transverse-mercator",
            30,
            45,
            lambda r: 0,
            lambda r: r * math.pi / 4,
            central_meridian=30,
        )

    def test_the_central_meridian_moves_the_origin(self):
        self.assertProjects(
            "equirectangular", 90, 0, lambda r: 0, lambda r: 0, central_meridian=90
        )


class Refusals(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_an_entity_without_a_surface_is_refused_naming_those_with_one(self):
        for entity_id in ("earth_atmosphere", "solar_stable_habitable_orbit"):
            with self.subTest(entity=entity_id), computed():
                with self.assertRaises(sh.core.exceptions.NoSurfaceError) as caught:
                    sh.services.CartographyService().crs(entity_id)
                self.assertIn(
                    "Types that do: Moon, Planet, Star.", str(caught.exception)
                )

    def test_an_unknown_id_is_a_missing_entity(self):
        with computed(), self.assertRaises(sh.core.exceptions.EntityDoesNotExistError):
            sh.services.CartographyService().crs("vulcan")

    def test_a_polar_projection_refuses_a_central_meridian_rather_than_ignoring_it(
        self,
    ):
        with computed(), self.assertRaises(sh.core.exceptions.InvalidProjectionError):
            sh.services.CartographyService().crs("earth", "north-polar", 45)

    def test_an_unknown_projection_names_the_known_ones(self):
        with (
            computed(),
            self.assertRaisesRegex(
                sh.core.exceptions.InvalidProjectionError, "mollweide"
            ),
        ):
            sh.services.CartographyService().crs("earth", "winkel-tripel")


def run(*argv):
    """cli.main with stdout captured. Returns (exit code, stdout)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class Verb(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        clean_process_world(self)
        self.enterContext(mock.patch("sys.stdin.isatty", return_value=False))
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_it_prints_wkt_that_proj_reads(self):
        code, out = run("crs", "earth", "--projection", "mollweide")
        self.assertEqual(code, 0)
        self.assertTrue(pyproj.CRS.from_wkt(out).is_projected)

    def test_a_body_without_a_surface_exits_1(self):
        self.assertEqual(run("crs", "earth_atmosphere"), (1, ""))

    def test_it_reads_the_world_named_by_w(self):
        denser = self.tmp / "denser.yml"
        denser.write_text(yaml.safe_dump(seed_world(Planet={"density": 8000.0})))
        _, seed = run("crs", "earth")
        _, dense = run("crs", "earth", "-w", str(denser))
        seed_radius = pyproj.CRS.from_wkt(seed).ellipsoid.semi_major_metre
        dense_radius = pyproj.CRS.from_wkt(dense).ellipsoid.semi_major_metre
        self.assertLess(dense_radius, seed_radius)

    def test_w_means_the_same_on_either_side_of_the_verb(self):
        before = cli.parse_args(["-w", "w.yml", "crs", "earth"])
        after = cli.parse_args(["crs", "earth", "-w", "w.yml"])
        self.assertEqual(before.worldfile, after.worldfile)

    def test_world_output_flags_are_refused_not_ignored(self):
        for flags in (["-p"], ["-e", str(self.tmp / "x.wkt")], ["-f", "json"]):
            with self.subTest(flags=flags):
                self.assertEqual(run("crs", "earth", *flags), (1, ""))
        self.assertFalse((self.tmp / "x.wkt").exists())

    def test_map_init_then_grid_from_the_world_it_names(self):
        world = self.tmp / "world.yml"
        world.write_text(yaml.safe_dump(seed_world()))
        project = self.tmp / "earth-map"
        self.assertEqual(
            run("map", "init", "earth", str(project), "-w", str(world)), (0, "")
        )
        self.assertEqual(
            sh.services.cartography.read_manifest(project)["world"],
            str(world.resolve()),
        )
        self.assertEqual(run("map", "grid", str(project)), (0, ""))
        self.assertTrue((project / "earth" / "map.svg.bak").is_file())

    def test_map_refuses_flags_it_has_no_use_for(self):
        project = self.tmp / "earth-map"
        self.assertEqual(run("map", "init", "earth", str(project), "-p"), (1, ""))
        self.assertFalse(project.exists())
        run("map", "init", "earth", str(project))
        self.assertEqual(run("map", "grid", str(project), "-w", "other.yml"), (1, ""))


SVG = "{http://www.w3.org/2000/svg}"
INKSCAPE = "{http://www.inkscape.org/namespaces/inkscape}"
SODIPODI = "{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}"
OWNER = "{https://shamash.fabianschober.com/ns}owner"


def layers(path):
    """{id: element} of every layer in an SVG, nested ones included."""
    root = ET.parse(path).getroot()
    return {
        g.get("id"): g
        for g in root.iter(SVG + "g")
        if g.get(INKSCAPE + "groupmode") == "layer"
    }


def line_offsets(layer, axis):
    """The x of every vertical (axis "V") or y of every horizontal ("H")
    line in a sublayer's path, read back from its `M x,y V/H n` segments."""
    d = layer.find(SVG + "path").get("d")
    starts = re.findall(r"M([-\d.]+),([-\d.]+)" + axis, d)
    return sorted(float(x if axis == "V" else y) for x, y in starts)


class MapProject(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def init(self, world=None, **options):
        with computed(world):
            sh.services.CartographyService().init_project(
                "earth", self.tmp / "earth-map", **options
            )
        return self.tmp / "earth-map"

    def test_one_template_per_body_and_a_manifest(self):
        project = self.init()
        manifest = sh.services.cartography.read_manifest(project)
        self.assertEqual(manifest["bodies"], {"earth": 10000, "earth_moon_1": 4096})
        self.assertIsNone(manifest["world"])
        for body_id, width in manifest["bodies"].items():
            with self.subTest(body=body_id):
                root = ET.parse(project / body_id / "map.svg").getroot()
                self.assertEqual(root.get("width"), "{}px".format(width))
                self.assertEqual(root.get("height"), "{}px".format(width // 2))
                self.assertEqual(root.get(INKSCAPE + "export-filename"), "map.png")

    def test_shamash_layers_are_locked_and_owned_and_yours_are_not(self):
        found = layers(self.init() / "earth" / "map.svg")
        self.assertEqual(
            sorted(found),
            sorted(
                [
                    "surface",
                    "shamash-grid",
                    "shamash-grid-minor",
                    "shamash-grid-major",
                    "shamash-grid-tropics",
                ]
            ),
        )
        for layer_id, layer in found.items():
            with self.subTest(layer=layer_id):
                owned = layer_id.startswith("shamash-")
                self.assertEqual(layer.get(OWNER) == "shamash", owned)
                self.assertEqual(layer.get(SODIPODI + "insensitive") == "true", owned)

    def test_lines_sit_where_the_projection_puts_them(self):
        width, height = 10000, 5000
        found = layers(self.init() / "earth" / "map.svg")
        major_lon = [(lon + 180) / 360 * width for lon in range(-180, 181, 30)]
        major_lat = sorted((90 - lat) / 180 * height for lat in range(-90, 91, 30))
        self.assertOffsets(line_offsets(found["shamash-grid-major"], "V"), major_lon)
        self.assertOffsets(line_offsets(found["shamash-grid-major"], "H"), major_lat)
        minor = line_offsets(found["shamash-grid-minor"], "V")
        self.assertEqual(len(minor), 24)  # 36 ten-degree meridians, 12 of them major
        tropic, polar = 23.44, 90 - 23.44
        expected = sorted(
            (90 - lat) / 180 * height for lat in (tropic, -tropic, polar, -polar)
        )
        self.assertOffsets(line_offsets(found["shamash-grid-tropics"], "H"), expected)

    def assertOffsets(self, actual, expected):
        """Coordinates are written to a thousandth of a pixel."""
        self.assertEqual(len(actual), len(expected))
        for got, wanted in zip(actual, expected):
            self.assertAlmostEqual(got, wanted, delta=0.0005)

    def test_north_is_up_and_east_is_right(self):
        """The grid is symmetric about both axes, so it cannot catch a flipped
        map on its own; one line each way can."""
        self.assertEqual(
            sh.services.cartography.svg.parallels([60], 10000), "M0,833.333H10000"
        )
        self.assertEqual(
            sh.services.cartography.svg.meridians([90], 10000), "M7500,0V5000"
        )

    def test_strokes_scale_with_the_width(self):
        found = layers(self.init() / "earth_moon_1" / "map.svg")
        style = found["shamash-grid-minor"].find(SVG + "path").get("style")
        self.assertIn("stroke-width:0.41", style)
        self.assertNotIn("shamash-grid-tropics", found)  # a moon carries no tilt

    def test_no_tilt_draws_the_rest_and_says_so(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logged:
            project = self.init(seed_world(Planet={"axial_tilt": None}))
        self.assertIn("axial_tilt", logged.output[0])
        found = layers(project / "earth" / "map.svg")
        self.assertNotIn("shamash-grid-tropics", found)
        self.assertIn("shamash-grid-major", found)

    def test_redrawing_keeps_what_is_yours(self):
        project = self.init()
        path = project / "earth" / "map.svg"
        tree = ET.parse(path)
        surface = next(g for g in tree.getroot() if g.get("id") == "surface")
        ET.SubElement(surface, SVG + "path", {"id": "continent", "d": "M1,1h5v5z"})
        hidden = next(
            g
            for g in tree.getroot().iter(SVG + "g")
            if g.get("id") == "shamash-grid-minor"
        )
        hidden.set("style", "display:none")
        tree.write(path, encoding="utf-8", xml_declaration=True)
        before = path.read_bytes()
        mine = ET.tostring(layers(path)["surface"])

        with computed(
            seed_world(Planet={"axial_tilt": {"value": 40.0, "unit": "deg"}})
        ):
            sh.services.CartographyService().update_grids(project)

        found = layers(path)
        self.assertEqual(ET.tostring(found["surface"]), mine)
        self.assertEqual(found["shamash-grid-minor"].get("style"), "display:none")
        self.assertAlmostEqual(
            line_offsets(found["shamash-grid-tropics"], "H")[0],
            (90 - 50) / 180 * 5000,
            delta=0.001,
        )
        self.assertEqual((project / "earth" / "map.svg.bak").read_bytes(), before)

    def test_redrawing_keeps_a_plugins_namespace_prefix(self):
        """ElementTree renames any prefix it was not told about to ns0."""
        project = self.init()
        path = project / "earth" / "map.svg"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            "<svg ", '<svg xmlns:someplugin="https://example.org/someplugin" ', 1
        ).replace('id="surface"', 'id="surface" someplugin:mark="x"', 1)
        path.write_text(text, encoding="utf-8")
        with computed():
            sh.services.CartographyService().update_grids(project)
        redrawn = path.read_text(encoding="utf-8")
        self.assertIn('someplugin:mark="x"', redrawn)
        self.assertNotIn("ns0", redrawn)

    def test_refusals(self):
        project = self.init()
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "not empty"):
            self.init()
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "no map.yml"):
            sh.services.cartography.read_manifest(self.tmp)
        (project / "earth_moon_1" / "map.svg").unlink()
        with (
            computed(),
            self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "earth_moon_1"),
        ):
            sh.services.CartographyService().update_grids(project)
        with computed(), self.assertRaises(sh.core.exceptions.NoSurfaceError):
            sh.services.CartographyService().init_project(
                "earth_atmosphere", self.tmp / "nothing"
            )
        with computed(), self.assertRaisesRegex(ValueError, "even"):
            sh.services.CartographyService().init_project(
                "earth", self.tmp / "odd", width=9999
            )
        self.assertFalse((self.tmp / "odd").exists())
