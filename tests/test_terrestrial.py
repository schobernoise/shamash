"""The CRS generator, checked against PROJ itself rather than against text.

A WKT string that merely looks right proves nothing; every CRS here is
parsed by pyproj, and the projected ones are made to move real points, so a
wrong parameter or a swapped axis fails on geometry instead of slipping past
a string comparison.
"""

import contextlib
import io
import math
import tempfile
import unittest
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
        wkt = sh.services.TerrestrialService().crs(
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
            for projection in sh.services.terrestrial.PROJECTIONS:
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
        for projection in sh.services.terrestrial.PROJECTIONS:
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
                    sh.services.TerrestrialService().crs(entity_id)
                self.assertIn(
                    "Types that do: Moon, Planet, Star.", str(caught.exception)
                )

    def test_an_unknown_id_is_a_missing_entity(self):
        with computed(), self.assertRaises(sh.core.exceptions.EntityDoesNotExistError):
            sh.services.TerrestrialService().crs("vulcan")

    def test_a_polar_projection_refuses_a_central_meridian_rather_than_ignoring_it(
        self,
    ):
        with computed(), self.assertRaises(sh.core.exceptions.InvalidProjectionError):
            sh.services.TerrestrialService().crs("earth", "north-polar", 45)

    def test_an_unknown_projection_names_the_known_ones(self):
        with (
            computed(),
            self.assertRaisesRegex(
                sh.core.exceptions.InvalidProjectionError, "mollweide"
            ),
        ):
            sh.services.TerrestrialService().crs("earth", "winkel-tripel")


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
