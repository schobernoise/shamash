import contextlib
import io
import json
import logging
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from unittest import mock

import pyproj
import yaml

import shamash as sh
from shamash import cli
from tests.worlds import clean_process_world, computed, quiet_logging, seed_entry, seed_world


def single_file(project: Path, **extra) -> Path:
    bodies = {}
    for body_id in sh.services.cartography.mapped_bodies(project):
        path = sh.services.cartography.manifest_path(project, body_id)
        body = yaml.safe_load(path.read_text())
        shared = {key: body.pop(key) for key in ("shamash_core", "grid", "refreshed")}
        bodies[body_id] = body
        path.unlink()
    root = project / sh.services.cartography.MANIFEST
    root.write_text(
        yaml.safe_dump({**shared, "body": "earth", **extra, "bodies": bodies}, sort_keys=False)
    )
    return root

BODIES = ("sol", "earth", "earth_moon_1")


def crs_of(entity_id, projection="geographic", central_meridian=0.0):
    with computed():
        wkt = sh.services.CartographyService().crs(
            entity_id, projection, central_meridian
        )
        radius = sh.god.summons(entity_id).radius
    return pyproj.CRS.from_wkt(wkt), radius


def project(entity_id, projection, lon, lat, central_meridian=0.0):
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
                    "Types that do: Asteroid, Moon, Planet, Star.", str(caught.exception)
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


def write_png(path, width, height, depth=8, colour=0, last_pixel=b""):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row = width * {0: 1, 2: 3, 6: 4}[colour] * depth // 8
    rows = b"".join(b"\x00" + bytes(row) for _ in range(height))
    rows = rows[: len(rows) - len(last_pixel)] + last_pixel
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


class Georeference(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with computed():
            sh.services.CartographyService().init_project("earth", self.tmp / "m")
        self.project = self.tmp / "m"

    def test_the_png_header_gives_its_size(self):
        write_png(self.tmp / "a.png", 64, 32)
        self.assertEqual(sh.services.cartography.png_size(self.tmp / "a.png"), (64, 32))
        (self.tmp / "b.png").write_bytes(b"GIF89a" + bytes(30))
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "not a PNG"):
            sh.services.cartography.png_size(self.tmp / "b.png")

    def test_blank_means_every_pixel_transparent(self):
        blank = sh.services.cartography.png_is_blank
        write_png(
            self.tmp / "empty.png", 64, 32, colour=6, last_pixel=b"\xff\xff\xff\0"
        )
        write_png(self.tmp / "dot.png", 64, 32, colour=6, last_pixel=b"\0\0\0\1")
        write_png(self.tmp / "black.png", 64, 32, colour=2)
        self.assertTrue(blank(self.tmp / "empty.png"))
        self.assertFalse(blank(self.tmp / "dot.png"))
        self.assertFalse(blank(self.tmp / "black.png"), "no alpha: black, not empty")

    def test_a_blank_map_is_georeferenced_with_a_warning(self):
        write_png(self.project / "earth" / "map.png", 200, 100, colour=6)
        logging.disable(logging.NOTSET)
        with computed(), self.assertLogs(sh.logger, "WARNING") as logged:
            sh.services.CartographyService().georeference_exports(self.project)
        self.assertIn("earth/map.png is blank", logged.output[0])
        self.assertTrue((self.project / "earth" / "map.pgw").exists())

    def test_the_world_file_spans_the_globe_at_pixel_centres(self):
        radius, width = 1000.0, 360
        a, d, b, e, c, f = sh.services.cartography.world_file(radius, width)
        pixel = 2 * math.pi * radius / width
        self.assertEqual((a, d, b, e), (pixel, 0.0, 0.0, -pixel))
        self.assertAlmostEqual(c - pixel / 2, -math.pi * radius)
        self.assertAlmostEqual(f + pixel / 2, math.pi * radius / 2)
        self.assertAlmostEqual(c + (width - 0.5) * pixel, math.pi * radius)

    def test_it_georeferences_what_is_exported_and_names_the_rest(self):
        write_png(self.project / "earth" / "map.png", 200, 100)
        logging.disable(logging.NOTSET)
        with computed(), self.assertLogs(sh.logger, "WARNING") as logged:
            sh.services.CartographyService().georeference_exports(self.project)
            radius = sh.god.summons("earth").radius
        self.assertIn("earth_moon_1", logged.output[-1])
        lines = (self.project / "earth" / "map.pgw").read_text().split()
        self.assertEqual(
            [float(v) for v in lines],
            list(sh.services.cartography.world_file(radius, 200)),
        )
        srs = ET.parse(self.project / "earth" / "map.png.aux.xml").find("SRS").text
        self.assertTrue(pyproj.CRS.from_wkt(srs).is_projected)
        self.assertFalse((self.project / "earth_moon_1" / "map.pgw").exists())

    def test_height_reads_as_metres_at_its_own_bit_depth(self):
        write_png(self.project / "earth" / "map.png", 200, 100)
        for depth in (16, 8):
            with self.subTest(depth=depth):
                write_png(self.project / "earth" / "height.png", 200, 100, depth)
                with computed():
                    sh.services.CartographyService().georeference_exports(self.project)
                band = ET.parse(self.project / "earth" / "height.png.aux.xml").find(
                    "PAMRasterBand"
                )
                low, high = sh.services.cartography.ELEVATION_RANGE
                offset = float(band.find("Offset").text)
                scale = float(band.find("Scale").text)
                self.assertEqual(offset, low)
                self.assertAlmostEqual(offset + scale * (2**depth - 1), high)
                sea = 140 * (2**depth - 1) // 255
                self.assertAlmostEqual(offset + scale * sea, 0.0, places=6)
        self.assertTrue((self.project / "earth" / "height.pgw").is_file())
        write_png(self.project / "earth" / "height.png", 200, 100, 8, colour=2)
        with (
            computed(),
            self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "greyscale"),
        ):
            sh.services.CartographyService().georeference_exports(self.project)

    def test_refusals(self):
        with (
            computed(),
            self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "no map.png"),
        ):
            sh.services.CartographyService().georeference_exports(self.project)
        write_png(self.project / "earth" / "map.png", 200, 120)
        with (
            computed(),
            self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "not 2:1"),
        ):
            sh.services.CartographyService().georeference_exports(self.project)

    def test_qgis_gets_every_projection_of_every_body_and_the_script(self):
        with computed():
            sh.services.CartographyService().write_qgis(self.project)
        for body_id in ("earth", "earth_moon_1"):
            qgis = sh.services.cartography.qgis_folder(self.project, body_id)
            (body,) = json.loads((qgis / "project.json").read_text())["bodies"]
            with self.subTest(body=body_id):
                self.assertEqual(body["id"], body_id)
                self.assertEqual(
                    tuple(body["crs"]),
                    sh.services.cartography.PROJECTIONS + ("equirectangular-180",),
                )
                self.assertIn("clon = 180", body["crs"]["equirectangular-180"])
                self.assertEqual((qgis / body["raster"]).resolve(), (self.project / body_id / "map.png").resolve())
                self.assertTrue((qgis / body["areas"]).parent.is_dir())
                self.assertIn("QgsProject", (qgis / "build_project.py").read_text())


class ExportOrder(unittest.TestCase):
    def test_the_module_export_survives_the_class_being_touched_first(self):
        probe = (
            "import shamash as sh; sh.services.CartographyService; "
            "print(sh.services.cartography.PROJECTIONS[0])"
        )
        result = subprocess.run(
            [sys.executable, "-c", probe], capture_output=True, text=True
        )
        self.assertEqual(result.stdout.strip(), "geographic", result.stderr)


def run(*argv):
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
        self.assertNotIn("world", sh.services.cartography.read_manifest(project))
        self.assertEqual(
            (project / sh.services.cartography.WORLD_FILE).read_bytes(),
            world.read_bytes(),
        )
        svg = project / "earth" / "inkscape" / "map.svg"
        written = svg.stat().st_mtime_ns
        self.assertEqual(run("map", "refresh", str(project)), (0, ""))
        self.assertEqual(svg.stat().st_mtime_ns, written, "an unchanged map is not rewritten")
        self.assertFalse((project / "earth" / "inkscape" / "map.svg.bak").exists())

    def test_a_moved_project_keeps_its_world(self):
        world = self.tmp / "world.yml"
        world.write_text(yaml.safe_dump(seed_world()))
        project = self.tmp / "earth-map"
        run("map", "init", "earth", str(project), "-w", str(world))
        world.unlink()
        moved = self.tmp / "moved"
        project.rename(moved)
        self.assertEqual(run("map", "refresh", str(moved)), (0, ""))

    def test_a_world_entry_must_name_the_projects_own_world(self):
        cases = ((True, None), ("world.yml", None), (str(self.tmp / "elsewhere.yml"), "move"), (None, "shamash new"))
        for index, (named, fix) in enumerate(cases):
            project = self.tmp / "earth-map-{}".format(index)
            run("map", "init", "earth", str(project))
            own = project / sh.services.cartography.WORLD_FILE
            named = str(own.resolve()) if named is True else named
            with self.subTest(world=named):
                single_file(project, world=named)
                if fix is None:
                    self.assertEqual(sh.services.cartography.project_world(project), own)
                    continue
                with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, fix):
                    sh.services.cartography.read_manifest(project)
                self.assertEqual(sh.services.cartography.mapped_bodies(project), [])

    def test_a_project_without_its_world_is_refused(self):
        project = self.tmp / "earth-map"
        run("map", "init", "earth", str(project))
        (project / sh.services.cartography.WORLD_FILE).unlink()
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "no world.yml"):
            sh.services.cartography.project_world(project)

    def test_map_refuses_flags_it_has_no_use_for(self):
        project = self.tmp / "earth-map"
        self.assertEqual(run("map", "init", "earth", str(project), "-p"), (1, ""))
        self.assertFalse(project.exists())
        run("map", "init", "earth", str(project))
        self.assertEqual(
            run("map", "refresh", str(project), "-w", "other.yml"), (1, "")
        )


SVG = "{http://www.w3.org/2000/svg}"
INKSCAPE = "{http://www.inkscape.org/namespaces/inkscape}"
SODIPODI = "{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}"
OWNER = "{https://shamash.fabianschober.com/ns}owner"
CHANNEL = "{https://shamash.fabianschober.com/ns}channel"


def layers(path):
    root = ET.parse(path).getroot()
    return {
        g.get("id"): g
        for g in root.iter(SVG + "g")
        if g.get(INKSCAPE + "groupmode") == "layer"
    }


def line_offsets(layer, axis):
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

    def test_unmapping_drops_a_body_and_keeps_its_folder(self):
        project = self.init()
        sh.services.cartography.unmap_bodies(project, ["earth_moon_1"])
        manifest = sh.services.cartography.read_manifest(project)
        self.assertEqual(list(manifest["bodies"]), ["earth"])
        self.assertTrue((project / "earth_moon_1" / "inkscape" / "map.svg").is_file())
        self.assertTrue((project / "earth_moon_1" / "map.yml.bak").is_file())

    def test_unmapping_every_body_leaves_no_map(self):
        project = self.init()
        sh.services.cartography.unmap_bodies(project, ["earth", "earth_moon_1"])
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "no <body>/map.yml"):
            sh.services.cartography.read_manifest(project)

    def test_init_writes_one_map_per_body_and_none_at_the_root(self):
        project = self.init(major=45.0, minor=15.0)
        self.assertFalse((project / "map.yml").exists())
        self.assertEqual(sh.services.cartography.mapped_bodies(project), ["earth", "earth_moon_1"])
        for body_id in ("earth", "earth_moon_1"):
            body = yaml.safe_load((project / body_id / "map.yml").read_text())
            self.assertEqual(body["grid"], {"major": 45.0, "minor": 15.0})
            self.assertEqual(body["shamash_core"], sh.__version__)
            self.assertIn("world", body["refreshed"])
            self.assertNotIn("body", body)

    def test_a_single_file_map_is_converted_once(self):
        project = self.init()
        before = sh.services.cartography.read_manifest(project)
        root = single_file(project)
        root.write_text(root.read_text().replace("    terrain:\n", "    # drawn by hand\n    terrain:\n", 1))
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logged:
            self.assertEqual(sh.services.cartography.read_manifest(project), before)
        self.assertIn("map.yml.bak", logged.output[0])
        self.assertFalse(root.exists())
        self.assertTrue(root.with_name("map.yml.bak").is_file())
        earth = (project / "earth" / "map.yml").read_text()
        self.assertIn("# drawn by hand", earth)
        self.assertNotIn("body:", earth)
        self.assertEqual(sh.services.cartography.read_manifest(project), before)

    def test_a_single_file_map_beside_body_maps_is_refused_and_changes_nothing(self):
        project = self.init()
        moon = (project / "earth_moon_1" / "map.yml").read_bytes()
        root = single_file(project)
        (project / "earth_moon_1" / "map.yml").write_bytes(moon)
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "earth_moon_1 already"):
            sh.services.cartography.read_manifest(project)
        self.assertTrue(root.is_file())
        self.assertFalse((project / "earth" / "map.yml").exists())
        self.assertEqual((project / "earth_moon_1" / "map.yml").read_bytes(), moon)

    def test_a_bad_body_in_a_single_file_map_converts_nothing(self):
        project = self.init()
        root = single_file(project)
        root.write_text(root.read_text().replace("distance: 3.0", "distance: 0.5"))
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "camera.distance"):
            sh.services.cartography.read_manifest(project)
        self.assertTrue(root.is_file())
        self.assertEqual(sh.services.cartography.mapped_bodies(project), [])

    def test_a_template_beside_its_map_yml_moves_into_inkscape_with_its_links(self):
        project = self.init()
        template = sh.services.cartography.template_path(project, "earth")
        drawn = template.read_text()
        self.assertIn('"../assets/surface.jpg"', drawn)
        old = project / "earth" / "map.svg"
        for name in ("map.svg", "map.svg.bak"):
            old.with_name(name).write_text(drawn.replace('"../', '"'))
        template.unlink()
        (project / "qgis").mkdir()
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logged:
            sh.services.cartography.read_manifest(project)
        self.assertEqual(len(logged.output), 2)
        self.assertIn("qgis is no longer read", logged.output[1])
        for name in ("map.svg", "map.svg.bak"):
            self.assertFalse(old.with_name(name).exists())
            self.assertEqual(template.with_name(name).read_text(), drawn)
        self.assertTrue((project / "qgis").is_dir())

    def test_a_template_in_both_places_is_refused_and_moves_nothing(self):
        project = self.init()
        template = sh.services.cartography.template_path(project, "earth")
        old = project / "earth" / "map.svg"
        old.write_bytes(template.read_bytes())
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "both exist"):
            sh.services.cartography.read_manifest(project)
        self.assertTrue(old.is_file())

    def test_setting_a_value_changes_only_that_bodys_map(self):
        project = self.init()
        moon = (project / "earth_moon_1" / "map.yml").read_bytes()
        sh.services.cartography.set_body_settings(project, "earth", "terrain", {"seed": 7})
        self.assertEqual((project / "earth_moon_1" / "map.yml").read_bytes(), moon)
        self.assertIn("seed: 7", (project / "earth" / "map.yml").read_text())

    def test_recording_an_unchanged_world_rewrites_no_map(self):
        project = self.init()
        sh.services.cartography.record_refresh(project)
        paths = [project / body_id / "map.yml" for body_id in ("earth", "earth_moon_1")]
        for path in paths:
            os.utime(path, ns=(10**9, 10**9))
        sh.services.cartography.record_refresh(project)
        self.assertEqual([path.stat().st_mtime_ns for path in paths], [10**9, 10**9])

    def test_refresh_draws_each_body_with_its_own_grid(self):
        project = self.init()
        drawn = (project / "earth_moon_1" / "inkscape" / "map.svg").read_text()
        path = sh.services.cartography.manifest_path(project, "earth_moon_1")
        path.write_text(path.read_text().replace("major: 30.0", "major: 45.0"))
        with computed():
            sh.services.CartographyService().refresh(project)
        self.assertNotEqual((project / "earth_moon_1" / "inkscape" / "map.svg").read_text(), drawn)

    def test_the_mapped_planet_is_the_one_body_with_moons(self):
        project = self.init()
        manifest = sh.services.cartography.read_manifest(project)
        with computed():
            self.assertEqual(sh.services.cartography.mapped_planet(manifest), "earth")
            with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "maps 0 planets"):
                sh.services.cartography.mapped_planet({"bodies": {"earth_moon_1": {}}})
        second = seed_entry("Planet")
        second["id"] = "mars"
        data = seed_world()
        data["world"]["entities"].append(second)
        with computed(data), self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "maps 2 planets"):
            sh.services.cartography.mapped_planet({"bodies": {"earth": {}, "mars": {}}})

    def test_refresh_names_a_mapped_body_the_world_no_longer_has(self):
        project = self.init()
        with computed():
            sh.services.EditService().delete("earth_moon_1", cascade=True)
            with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "maps earth_moon_1, which the world no longer has"):
                sh.services.CartographyService().refresh(project)

    def test_one_template_per_body_and_a_manifest(self):
        project = self.init()
        manifest = sh.services.cartography.read_manifest(project)
        self.assertEqual(
            {body_id: body["width"] for body_id, body in manifest["bodies"].items()},
            {"earth": 10000, "earth_moon_1": 4096},
        )
        self.assertNotIn("world", manifest)
        self.assertEqual(
            (project / sh.services.cartography.WORLD_FILE).read_bytes(),
            sh.services.BaseService.default_world_path().read_bytes(),
        )
        for body_id, body in manifest["bodies"].items():
            width = body["width"]
            with self.subTest(body=body_id):
                root = ET.parse(project / body_id / "inkscape" / "map.svg").getroot()
                self.assertEqual(root.get("width"), "{}px".format(width))
                self.assertEqual(root.get("height"), "{}px".format(width // 2))
                self.assertEqual(root.get(INKSCAPE + "export-filename"), "../map.png")

    def test_bodies_with_an_atmosphere_get_an_ocean(self):
        project = self.init()
        manifest = sh.services.cartography.read_manifest(project)
        self.assertEqual(
            {body_id: body["ocean"] for body_id, body in manifest["bodies"].items()},
            {"earth": True, "earth_moon_1": False},
        )
        path = sh.services.cartography.manifest_path(project, "earth")
        path.write_text(path.read_text().replace("ocean: true", "ocean: maybe"))
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, r"earth[/\\]map\.yml: ocean must be true or false"
        ):
            sh.services.cartography.read_manifest(project)

    def test_the_seed_world_starts_from_the_sample_earth_and_moon(self):
        project = self.init()
        self.assertTrue((project / "ATTRIBUTION.md").is_file())
        manifest = sh.services.cartography.read_manifest(project)
        self.assertEqual(
            manifest["bodies"]["earth_moon_1"]["elevation"], [-9200.0, 11200.0]
        )
        linked = {}
        for body in ("earth", "earth_moon_1"):
            root = ET.parse(project / body / "inkscape" / "map.svg").getroot()
            for image in root.iter(SVG + "image"):
                href = image.get("{http://www.w3.org/1999/xlink}href")
                self.assertTrue((project / body / "inkscape" / href).is_file(), href)
                linked.setdefault(body, []).append(href)
        self.assertEqual(
            sorted(linked["earth"]),
            [
                "../assets/clouds.png",
                "../assets/height.png",
                "../assets/night.png",
                "../assets/surface.jpg",
            ],
        )
        self.assertEqual(
            sorted(linked["earth_moon_1"]), ["../assets/height.png", "../assets/surface.jpg"]
        )
        land = layers(project / "earth" / "inkscape" / "map.svg")["land"]
        self.assertEqual(land.get("style"), "display:none")
        self.assertIsNone(land.get(SODIPODI + "insensitive"))

    def test_any_other_world_starts_blank(self):
        world = self.tmp / "world.yml"
        world.write_text(yaml.safe_dump(seed_world()))
        project = self.init(world_path=world)
        self.assertFalse((project / "ATTRIBUTION.md").exists())
        self.assertFalse((project / "earth" / "assets").exists())
        root = ET.parse(project / "earth" / "inkscape" / "map.svg").getroot()
        self.assertEqual(list(root.iter(SVG + "image")), [])

    def test_cameras_default_to_three_radii_above_zero_zero_and_refuse_nonsense(self):
        project = self.init()
        manifest = sh.services.cartography.read_manifest(project)
        for body in manifest["bodies"].values():
            self.assertEqual(body["camera"], {"lat": 0.0, "lon": 0.0, "distance": 3.0})
            self.assertEqual(
                body["observer"], {"lat": 0.0, "lon": 0.0, "azimuth": 90.0}
            )
        path = sh.services.cartography.manifest_path(project, "earth")
        original = path.read_text()
        for good, bad, message in (
            ("distance: 3.0", "distance: 1.0", "must be more than 1"),
            ("distance: 3.0", "distance: far", "takes numbers for lat, lon, distance"),
            ("azimuth: 90.0", "azimuth: east", "takes numbers for lat, lon, azimuth"),
        ):
            path.write_text(original.replace(good, bad, 1))
            with (
                self.subTest(bad=bad),
                self.assertRaisesRegex(sh.core.exceptions.MapProjectError, message),
            ):
                sh.services.cartography.read_manifest(project)

    def test_shamash_layers_are_locked_and_owned_and_yours_are_not(self):
        path = self.init() / "earth" / "inkscape" / "map.svg"
        found = layers(path)
        channels = ["channel-" + n for n in sh.services.svg.CHANNELS]
        grid = ["shamash-grid", "shamash-grid-minor", "shamash-grid-major"]
        orbits = ["shamash-orbits", "shamash-orbits-earth_moon_1"]
        self.assertEqual(
            sorted(found),
            sorted(
                [
                    "surface",
                    "land",
                    *channels,
                    *grid,
                    "shamash-grid-tropics",
                    "shamash-grid-aurora",
                    *orbits,
                ]
            ),
        )
        for layer_id, layer in found.items():
            with self.subTest(layer=layer_id):
                owned = layer_id.startswith("shamash-")
                self.assertEqual(layer.get(OWNER) == "shamash", owned)
                self.assertEqual(layer.get(SODIPODI + "insensitive") == "true", owned)
        for name in sh.services.svg.CHANNELS:
            with self.subTest(channel=name):
                layer = found["channel-" + name]
                self.assertEqual(layer.get(CHANNEL), name)
                self.assertEqual(layer.get("style"), "display:none")
        stack = [g.get("id") for g in ET.parse(path).getroot()]
        self.assertEqual(
            stack, ["surface", "land", *channels, "shamash-grid", "shamash-orbits"]
        )

    def test_layers_adds_only_what_is_missing_and_keeps_paint(self):
        project = self.init()
        path = project / "earth" / "inkscape" / "map.svg"
        tree = sh.services.svg.read(path)
        root = tree.getroot()
        clouds = next(g for g in root if g.get("id") == "channel-clouds")
        ET.SubElement(clouds, SVG + "circle", {"id": "storm", "r": "40"})
        root.remove(next(g for g in root if g.get("id") == "channel-night"))
        sh.services.svg.write(tree, path)
        with computed():
            sh.services.CartographyService().refresh(project)
        found = layers(path)
        self.assertIn("channel-night", found)
        self.assertIsNotNone(found["channel-clouds"].find(SVG + "circle"))
        self.assertTrue((project / "earth" / "inkscape" / "map.svg.bak").is_file())
        stack = [g.get("id") for g in ET.parse(path).getroot()]
        self.assertEqual(stack[-2:], ["shamash-grid", "shamash-orbits"])

    def test_a_planet_map_carries_each_moons_ground_track_unbroken_by_the_seam(self):
        project = self.init()
        planet, moon = layers(project / "earth" / "inkscape" / "map.svg"), layers(
            project / "earth_moon_1" / "inkscape" / "map.svg"
        )
        self.assertNotIn("shamash-orbits", moon)
        d = planet["shamash-orbits-earth_moon_1"].find(SVG + "path").get("d")
        segments = re.findall(r"([ML])([-\d.]+),([-\d.]+)", d)
        self.assertGreater(len(segments), 1000)
        for (_, x0, _), (command, x1, _) in zip(segments, segments[1:]):
            if command == "L":
                self.assertLess(abs(float(x1) - float(x0)), 10000 / 2)

    def test_the_old_scripts_shamash_wrote_are_removed_and_a_foreign_one_kept(self):
        project = self.init()
        header = sh.services.cartography.SCRIPT_HEADER
        for name in ("setup.sh", "build.sh", "export.sh"):
            with self.subTest(script=name):
                old = project / name
                old.write_text("#!/usr/bin/env bash\n{}\necho old\n".format(header))
                with computed():
                    sh.services.CartographyService().refresh(project)
                self.assertFalse(old.exists())
                old.write_text("#!/usr/bin/env bash\necho mine\n")
                with computed():
                    sh.services.CartographyService().refresh(project)
                self.assertEqual(old.read_text(), "#!/usr/bin/env bash\necho mine\n")
                old.unlink()

    def test_a_new_project_holds_no_scripts(self):
        project = self.init()
        self.assertEqual(sorted(p.name for p in project.glob("*.sh")), [])

    def test_a_map_may_start_beside_its_own_world_file_and_nothing_else(self):
        folder = self.tmp / "vesta"
        folder.mkdir()
        world = folder / "world.yml"
        sh.services.BaseService.new_world(world)
        with computed():
            sh.services.CartographyService().init_project(
                "earth", folder, world_path=world
            )
        self.assertTrue(sh.services.cartography.manifest_path(folder, "earth").is_file())
        other = self.tmp / "other"
        other.mkdir()
        (other / "notes.txt").write_text("mine")
        sh.services.BaseService.new_world(other / "world.yml")
        with (
            computed(),
            self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "not empty"),
        ):
            sh.services.CartographyService().init_project(
                "earth", other, world_path=other / "world.yml"
            )

    def test_sea_level_falls_on_a_grey_step(self):
        snap = sh.services.cartography.snapped_elevation
        self.assertEqual(
            snap("x", sh.services.cartography.ELEVATION_RANGE),
            ((-11200.0, 9200.0), 140),
        )
        (low, high), grey = snap("x", [-11000, 9000])
        self.assertAlmostEqual(low + grey / 255 * (high - low), 0.0, places=9)
        self.assertAlmostEqual(high - low, 20000.0)
        self.assertEqual(snap("x", [100, 5000]), ((100.0, 5000.0), 0))
        with self.assertRaises(ValueError):
            snap("x", [10, 10])

    def test_lines_sit_where_the_projection_puts_them(self):
        width, height = 10000, 5000
        found = layers(self.init() / "earth" / "inkscape" / "map.svg")
        major_lon = [(lon + 180) / 360 * width for lon in range(-180, 181, 30)]
        major_lat = sorted((90 - lat) / 180 * height for lat in range(-90, 91, 30))
        self.assertOffsets(line_offsets(found["shamash-grid-major"], "V"), major_lon)
        self.assertOffsets(line_offsets(found["shamash-grid-major"], "H"), major_lat)
        minor = line_offsets(found["shamash-grid-minor"], "V")
        self.assertEqual(len(minor), 24)
        tropic, polar = 23.44, 90 - 23.44
        expected = sorted(
            (90 - lat) / 180 * height for lat in (tropic, -tropic, polar, -polar)
        )
        self.assertOffsets(line_offsets(found["shamash-grid-tropics"], "H"), expected)

    def test_auroral_ovals_ring_the_magnetic_poles(self):
        width, height = 10000, 5000
        project = self.init()
        found = layers(project / "earth" / "inkscape" / "map.svg")
        d = found["shamash-grid-aurora"].find(SVG + "path").get("d")
        points = [
            (
                math.radians(90 - float(y) / height * 180),
                math.radians(float(x) / width * 360 - 180),
            )
            for x, y in re.findall(r"[ML]([\d.]+),([\d.]+)", d)
        ]
        north = (math.radians(80.59), math.radians(-72.68))
        south = (-north[0], math.radians(107.32))
        rings = [points[k * 361 : (k + 1) * 361] for k in range(4)]
        self.assertEqual(len(points), 4 * 361)
        for ring, pole, radius in zip(
            rings, (north, north, south, south), (23.91, 18.91, 23.91, 18.91)
        ):
            for lat, lon in ring:
                angle = math.degrees(
                    math.acos(
                        math.sin(lat) * math.sin(pole[0])
                        + math.cos(lat) * math.cos(pole[0]) * math.cos(lon - pole[1])
                    )
                )
                self.assertAlmostEqual(angle, radius, delta=0.02)
        self.assertNotIn(
            "shamash-grid-aurora", layers(project / "earth_moon_1" / "inkscape" / "map.svg")
        )

    def assertOffsets(self, actual, expected):
        self.assertEqual(len(actual), len(expected))
        for got, wanted in zip(actual, expected):
            self.assertAlmostEqual(got, wanted, delta=0.0005)

    def test_north_is_up_and_east_is_right(self):
        self.assertEqual(sh.services.svg.parallels([60], 10000), "M0,833.333H10000")
        self.assertEqual(sh.services.svg.meridians([90], 10000), "M7500,0V5000")

    def test_strokes_scale_with_the_width(self):
        found = layers(self.init() / "earth_moon_1" / "inkscape" / "map.svg")
        style = found["shamash-grid-minor"].find(SVG + "path").get("style")
        self.assertIn("stroke-width:0.41", style)
        self.assertNotIn("shamash-grid-tropics", found)

    def test_no_tilt_draws_the_rest_and_says_so(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logged:
            project = self.init(seed_world(Planet={"axial_tilt": None}))
        self.assertIn("axial_tilt", logged.output[0])
        found = layers(project / "earth" / "inkscape" / "map.svg")
        self.assertNotIn("shamash-grid-tropics", found)
        self.assertIn("shamash-grid-major", found)

    def test_redrawing_keeps_what_is_yours(self):
        project = self.init()
        path = project / "earth" / "inkscape" / "map.svg"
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
            sh.services.CartographyService().refresh(project)

        found = layers(path)
        self.assertEqual(ET.tostring(found["surface"]), mine)
        self.assertEqual(found["shamash-grid-minor"].get("style"), "display:none")
        self.assertAlmostEqual(
            line_offsets(found["shamash-grid-tropics"], "H")[0],
            (90 - 50) / 180 * 5000,
            delta=0.001,
        )
        self.assertEqual((project / "earth" / "inkscape" / "map.svg.bak").read_bytes(), before)

    def test_redrawing_keeps_a_plugins_namespace_prefix(self):
        project = self.init()
        path = project / "earth" / "inkscape" / "map.svg"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            "<svg ", '<svg xmlns:someplugin="https://example.org/someplugin" ', 1
        ).replace('id="surface"', 'id="surface" someplugin:mark="x"', 1)
        path.write_text(text, encoding="utf-8")
        with computed():
            sh.services.CartographyService().refresh(project)
        redrawn = path.read_text(encoding="utf-8")
        self.assertIn('someplugin:mark="x"', redrawn)
        self.assertNotIn("ns0", redrawn)

    def test_refusals(self):
        project = self.init()
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "not empty"):
            self.init()
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "no <body>/map.yml"):
            sh.services.cartography.read_manifest(self.tmp)
        (project / "earth_moon_1" / "inkscape" / "map.svg").unlink()
        with (
            computed(),
            self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "earth_moon_1"),
        ):
            sh.services.CartographyService().refresh(project)
        with computed(), self.assertRaises(sh.core.exceptions.NoSurfaceError):
            sh.services.CartographyService().init_project(
                "earth_atmosphere", self.tmp / "nothing"
            )
        with computed(), self.assertRaisesRegex(ValueError, "even"):
            sh.services.CartographyService().init_project(
                "earth", self.tmp / "odd", width=9999
            )
        self.assertFalse((self.tmp / "odd").exists())


@unittest.skipUnless(
    sys.platform == "win32", "only Windows refuses to replace an open file"
)
class ManifestHeldOpen(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        with computed():
            sh.services.CartographyService().init_project("earth", self.project)
        self.manifest = self.project / "earth" / "map.yml"

    def set_seed_while_held(self, seconds: float) -> None:
        held = open(self.manifest, encoding="utf-8")
        timer = threading.Timer(seconds, held.close)
        timer.start()
        self.addCleanup(timer.cancel)
        self.addCleanup(held.close)
        sh.services.cartography.set_body_settings(
            self.project, "earth", "terrain", {"seed": 7}
        )

    def test_a_manifest_held_for_a_moment_is_written_once_it_is_free(self):
        self.set_seed_while_held(0.3)
        manifest = sh.services.cartography.read_manifest(self.project)
        self.assertEqual(manifest["bodies"]["earth"]["terrain"]["seed"], 7)

    def test_a_manifest_held_for_good_fails_and_leaves_no_temporary(self):
        before = self.manifest.read_bytes()
        with self.assertRaises(PermissionError):
            self.set_seed_while_held(30)
        self.assertFalse(self.manifest.with_name("map.yml.tmp").exists())
        self.assertEqual(self.manifest.read_bytes(), before)
