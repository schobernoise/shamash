import contextlib
import io
import json
import logging
import math
import re
import shutil
import sqlite3
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import numpy
import shapely
import yaml
from naturedynamics.geophysics import plate_kinematics as pk
import orogen.boundaries
import orogen.grid
import orogen.seafloor
from orogen import plates as generated
from orogen import motion, rotation, tiling
from orogen.grid import Grid, read_png16, read_png_rows

import shamash as sh
from tests.test_areas import EAST, WEST, draw_areas
from tests.worlds import computed, polygon_wkb, quiet_logging, seed_world, write_gpkg

FIXTURE = Path(__file__).resolve().parent / "data" / "plates.gpkg"


def snapshot(path):
    found = {}
    for feature in json.loads(path.read_text())["features"]:
        found.setdefault(feature["properties"]["PLATEID1"], []).append(
            shapely.geometry.shape(feature["geometry"]).buffer(0)
        )
    return {plate_id: shapely.union_all(parts) for plate_id, parts in found.items()}


def needles(geometry):
    found = 0
    for polygon in getattr(geometry, "geoms", [geometry]):
        for ring in [polygon.exterior, *polygon.interiors]:
            points = numpy.asarray(ring.coords)[:-1]
            steps = numpy.diff(numpy.vstack([points, points[:1]]), axis=0)
            steps = steps[numpy.hypot(*steps.T) > 1e-12]
            before, after = numpy.roll(steps, 1, axis=0), steps
            cosine = (before * after).sum(1) / (
                numpy.hypot(*before.T) * numpy.hypot(*after.T)
            )
            found += int((cosine < -0.99999).sum())
    return found


def ll(lat, lon):
    return pk.unit_vector(math.radians(lat), math.radians(lon))


class Kinematics(unittest.TestCase):
    def test_an_arc_along_the_equator_turns_about_the_north_pole(self):
        pole, angle = pk.euler_pole_from_arc(ll(0, 0), ll(0, 90))
        for got, want in zip(pole, (0, 0, 1)):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(math.degrees(angle), 90)

    def test_the_rotation_carries_the_start_to_the_end(self):
        for start, end in (
            ((10, -30), (10, -10)),
            ((-45, 170), (30, -160)),
            ((89, 0), (-60, 45)),
        ):
            pole, angle = pk.euler_pole_from_arc(ll(*start), ll(*end))
            moved = pk.rotate_about_pole(ll(*start), pole, angle)
            for got, want in zip(moved, ll(*end)):
                self.assertAlmostEqual(got, want)

    def test_no_motion_and_antipodes(self):
        self.assertEqual(pk.euler_pole_from_arc(ll(20, 20), ll(20, 20)), (None, 0.0))
        with self.assertRaises(ValueError):
            pk.euler_pole_from_arc(ll(0, 0), ll(0, 180))

    def test_surface_speed_is_omega_r_at_the_equator_of_the_pole(self):
        v = pk.surface_velocity(ll(0, 0), (0, 0, 1), 2.0, 3.0)
        self.assertAlmostEqual(math.hypot(*v), 6.0)
        self.assertGreater(v[1], 0, "eastwards for a positive turn about north")


class GeoPackage(unittest.TestCase):
    def test_it_reads_what_qgis_wrote(self):
        plates = sh.services.tectonics.gpkg.read_layer(FIXTURE, "plates")
        self.assertEqual(
            [p["properties"]["name"] for p in plates],
            ["Pacifica", "Westland", "Eastland"],
        )
        self.assertEqual(
            [p["properties"]["plate_id"] for p in plates], [None, 201, None]
        )
        pacifica = plates[0]["geometry"]
        self.assertEqual(pacifica["type"], "MultiPolygon")
        self.assertEqual(len(pacifica["coordinates"]), 2)
        self.assertIn([-180.0, -90.0], pacifica["coordinates"][0][0])
        motion = sh.services.tectonics.gpkg.read_layer(FIXTURE, "motion")
        self.assertEqual(
            motion[1]["geometry"]["coordinates"], [[60, 0], [60, 10], [60, 20]]
        )

    def test_a_missing_layer_or_file_is_named(self):
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "no layer 'faults'"
        ):
            sh.services.tectonics.gpkg.read_layer(FIXTURE, "faults")
        with self.assertRaises(sh.core.exceptions.MapProjectError):
            sh.services.tectonics.gpkg.read_layer(
                FIXTURE.with_name("nope.gpkg"), "plates"
            )

    def test_containment_respects_holes(self):
        square = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
        hole = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]
        contains = sh.services.tectonics.gpkg.contains
        self.assertTrue(contains([square, hole], 2, 2))
        self.assertFalse(contains([square, hole], 5, 5))
        self.assertFalse(contains([square], 11, 5))


def longest_edge(ring):
    return max(math.dist(a, b) for a, b in zip(ring, ring[1:]))


def feature(fid, geometry, **properties):
    return {"fid": fid, "geometry": geometry, "properties": properties}


def box(x0, y0, x1, y1):
    return {
        "type": "Polygon",
        "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]],
    }


class Drawing(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.copy = Path(self.enterContext(tempfile.TemporaryDirectory())) / "p.gpkg"
        shutil.copyfile(FIXTURE, self.copy)

    def test_unnumbered_plates_get_free_ids_in_fid_order(self):
        plates = sh.services.tectonics.plate_ids(
            FIXTURE,
            [
                feature(1, box(0, 0, 1, 1)),
                feature(2, box(1, 0, 2, 1), plate_id=101),
                feature(3, box(2, 0, 3, 1)),
            ],
        )
        self.assertEqual(sorted(plates), [101, 102, 103])
        self.assertEqual(plates[101]["fids"], [2])
        self.assertEqual(plates[102]["fids"], [1])

    def test_features_sharing_an_id_are_one_plate(self):
        plates = sh.services.tectonics.plate_ids(
            FIXTURE,
            [
                feature(1, box(0, 0, 1, 1), plate_id=7),
                feature(2, box(5, 0, 6, 1), plate_id=7, name="Seven"),
            ],
        )
        self.assertEqual(list(plates), [7])
        self.assertEqual(len(plates[7]["polygons"]), 2)
        self.assertEqual(plates[7]["name"], "Seven")

    def test_plate_zero_and_an_empty_drawing_are_refused(self):
        with self.assertRaisesRegex(
            sh.core.exceptions.PlateDrawingError, "fixed reference"
        ):
            sh.services.tectonics.plate_ids(
                FIXTURE, [feature(1, box(0, 0, 1, 1), plate_id=0)]
            )
        with self.assertRaisesRegex(
            sh.core.exceptions.PlateDrawingError, "nothing drawn"
        ):
            sh.services.tectonics.plate_ids(FIXTURE, [feature(1, None)])

    def motions(self, *arrows):
        plates = sh.services.tectonics.plate_ids(
            FIXTURE,
            [
                feature(1, box(-10, -10, 0, 10), plate_id=1),
                feature(2, box(0, -10, 10, 10), plate_id=2),
            ],
        )
        return sh.services.tectonics.plate_motions(
            self.copy,
            plates,
            [
                feature(i, {"type": "LineString", "coordinates": a[0]}, **a[1])
                for i, a in enumerate(arrows, 1)
            ],
            6.371e6,
            100.0,
        )

    def test_an_arrow_moves_the_plate_it_starts_on(self):
        motions = self.motions(([[5, 0], [5, 5]], {}))
        self.assertEqual(list(motions), [2])
        pole, angle = motions[2]
        self.assertAlmostEqual(math.degrees(angle), 5)
        lat, lon = map(math.degrees, pk.latitude_longitude(pole))
        self.assertAlmostEqual(lat, 0)
        self.assertAlmostEqual(lon, 5 - 90, msg="north along 5E turns about (0, 85W)")

    def test_an_arrow_names_its_plate_or_starts_on_exactly_one(self):
        self.assertEqual(list(self.motions(([[50, 0], [55, 0]], {"plate_id": 1}))), [1])
        with self.assertRaisesRegex(
            sh.core.exceptions.PlateDrawingError, "lies on no plate"
        ):
            self.motions(([[50, 0], [55, 0]], {}))
        with self.assertRaisesRegex(
            sh.core.exceptions.PlateDrawingError, "no plate has plate_id 9"
        ):
            self.motions(([[5, 0], [5, 5]], {"plate_id": 9}))

    def test_two_arrows_for_one_plate_are_refused(self):
        with self.assertRaisesRegex(
            sh.core.exceptions.PlateDrawingError, "fids 1 and 2 both move plate 2"
        ):
            self.motions(([[5, 0], [5, 5]], {}), ([[6, 0], [6, 5]], {}))

    def test_every_arrow_problem_is_named_in_one_run(self):
        with self.assertRaises(sh.core.exceptions.PlateDrawingError) as caught:
            self.motions(
                ([[50, 50], [55, 50]], {}),
                ([[5, 0], [5, 5]], {}),
                ([[6, 0], [6, 5]], {}),
            )
        message = str(caught.exception)
        self.assertIn("2 problem(s)", message)
        self.assertIn("motion fid 1: its start (50, 50) lies on no plate", message)
        self.assertIn("both move plate 2 (fid 2)", message)

    def test_a_ring_drawn_across_the_antimeridian_is_read_the_short_way(self):
        unwrapped = sh.services.tectonics.unwrapped
        ring = unwrapped([[170, 0], [-170, 0], [-170, 10], [170, 10], [170, 0]])
        self.assertEqual([x for x, _ in ring], [170, 190, 190, 170, 170])
        plates = sh.services.tectonics.plate_ids(
            FIXTURE,
            [feature(1, {"type": "Polygon", "coordinates": [ring]}, plate_id=1)],
        )
        motions = sh.services.tectonics.plate_motions(
            self.copy,
            plates,
            [feature(1, {"type": "LineString", "coordinates": [[-175, 5], [-160, 5]]})],
            6.371e6,
            100.0,
        )
        self.assertEqual(list(motions), [1], "an arrow west of the seam finds it")

    def test_a_ring_around_a_pole_is_closed_through_it(self):
        unwrapped = sh.services.tectonics.unwrapped
        cap = unwrapped([[0, 70], [90, 70], [180, 70], [-90, 70], [0, 70]])
        self.assertEqual(cap[-3:], [[360, 90.0], [0, 90.0], [0, 70]])
        south = unwrapped([[0, -70], [-90, -70], [180, -70], [90, -70], [0, -70]])
        self.assertEqual(south[-3][1], -90.0)

    def test_an_edge_along_the_map_edge_is_kept(self):
        band = [[-180, 70], [180, 70], [180, 90], [-180, 90], [-180, 70]]
        self.assertEqual(sh.services.tectonics.unwrapped(band), band)

    def test_densify_splits_every_edge_and_keeps_off_the_poles(self):
        limit = sh.services.tectonics.POLAR_LIMIT
        ring = sh.services.tectonics.densify(
            [[0, 0], [10, 0], [10, 90], [0, 90], [0, 0]]
        )
        self.assertLessEqual(longest_edge(ring), 1.0 + 1e-9)
        self.assertEqual(max(y for _, y in ring), limit)
        self.assertEqual(sum(1 for _, y in ring if y == limit), 11)
        self.assertEqual(ring[0], ring[-1])


class Rotation(unittest.TestCase):

    def turned(self, shape, pole_lat, pole_lon, angle):
        found = rotation.rotated(
            rotation.pieces(shape), rotation.matrix(pole_lat, pole_lon, angle)
        )
        self.assertAlmostEqual(
            tiling.surface_fraction(shapely.union_all(found)),
            tiling.surface_fraction(shape),
            delta=1e-3 * tiling.surface_fraction(shape),
            msg="a rigid rotation keeps the area",
        )
        return shapely.union_all(found)

    def where(self, lat, lon, pole_lat, pole_lon, angle):
        moved = pk.rotate_about_pole(
            ll(lat, lon), ll(pole_lat, pole_lon), math.radians(angle)
        )
        lat, lon = map(math.degrees, pk.latitude_longitude(moved))
        return shapely.Point(lon, lat)

    def test_a_plate_pushed_across_the_antimeridian_is_cut_there(self):
        moved = self.turned(shapely.box(160, -10, 175, 10), 90, 0, 20)
        self.assertTrue(moved.contains(shapely.Point(-179, 0)))
        self.assertTrue(moved.contains(shapely.Point(-170, 0)))
        self.assertFalse(moved.contains(shapely.Point(170, 0)), "it moved east")
        self.assertTrue(moved.contains(self.where(0, 170, 90, 0, 20)))
        self.assertLessEqual(max(map(abs, moved.bounds)), 180)

    def test_a_plate_turned_over_a_pole_is_closed_through_it(self):
        moved = self.turned(shapely.box(-10, 60, 10, 80), 0, -90, 25)
        for lon in (-135, -45, 45, 135):
            self.assertTrue(moved.contains(shapely.Point(lon, 89.5)))
        self.assertTrue(moved.contains(self.where(70, 5, 0, -90, 25)))
        self.assertFalse(moved.contains(shapely.Point(0, 50)))

    def test_needles_and_cracks_are_cleaned_from_a_drawing(self):
        square = shapely.box(0, 0, 10, 10)
        edge = [(0, 0), (10, 0), (10, 5)]
        back = [(10, 5 + 8e-10), (10, 10), (0, 10)]
        needle = shapely.Polygon(edge + [(20, 5 + 4e-10)] + back)
        crack = shapely.Polygon(edge + [(3, 5 + 4e-10)] + back)
        for drawn in (needle, crack):
            cleaned = tiling.cleaned(drawn.buffer(0), rotation.JOIN_GRID)
            self.assertEqual(needles(cleaned), 0)
            self.assertAlmostEqual(cleaned.area, 100, delta=1e-4)
        self.assertAlmostEqual(
            tiling.cleaned(square, rotation.JOIN_GRID).area, 100, delta=1e-9
        )

    def test_a_ring_reaching_past_its_own_start_round_a_pole_keeps_its_area(self):
        notched = shapely.Polygon(
            [(-155, -27), (-153, -23), (-180, -26), (-180, 0), (-161.2, 0)]
            + [(-156, -4), (-156, -17), (-150, -16), (-150, -30)]
        )
        moved = self.turned(shapely.segmentize(notched, 1.0), -24.279, 65.801, 106.75)
        self.assertGreater(moved.bounds[3], 89.9, "it turned over the North Pole")

    def test_a_polar_cap_tilted_off_its_pole_leaves_it(self):
        moved = self.turned(shapely.box(-180, 80, 180, 89.99), 0, 0, 15)
        self.assertFalse(moved.contains(shapely.Point(0, 89.9)))
        self.assertTrue(moved.contains(self.where(85, 0, 0, 0, 15)))


class SeedProject:

    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.project = self.tmp / "m"
        with computed():
            sh.services.CartographyService().init_project(
                "earth",
                self.project,
                world_path=sh.services.BaseService.default_world_path(),
            )

    def temp(self, body="earth"):
        return self.project / body / "tectonics" / "temp"

    def snapshot_folder(self, years=4_800_000_000, body="earth"):
        return self.project / body / "tectonics" / "{}-{}".format(body, years)

    def draw(self, body="earth"):
        target = self.temp(body) / "plates.gpkg"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE, target)

    def prepare(self):
        with computed(), contextlib.redirect_stdout(io.StringIO()):
            return sh.services.TectonicsService().prepare(self.project)


class Prepare(SeedProject, unittest.TestCase):

    def next_snapshot(self):
        with computed():
            return sh.services.TectonicsService().next_snapshot(self.project)

    def test_init_writes_the_default_timeline(self):
        manifest = sh.services.cartography.read_manifest(self.project)
        self.assertEqual(
            manifest["bodies"]["earth"]["tectonics"], sh.services.cartography.TECTONICS
        )

    def test_a_project_with_nothing_drawn_is_a_warning(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logs:
            self.assertEqual(self.prepare(), [])
        self.assertIn("no body has plates drawn", logs.output[0])

    def test_the_reconstruction_is_rigid_and_starts_from_the_drawing(self):
        self.draw()
        self.prepare()
        drawn = snapshot(self.snapshot_folder() / "gplates" / "plates.geojson")
        then = snapshot(self.snapshot_folder() / "reconstructed" / "plates_200Ma.geojson")
        now = snapshot(self.snapshot_folder() / "reconstructed" / "plates_0Ma.geojson")
        self.assertEqual(sorted(now), [101, 102, 201])
        for plate in (101, 102, 201):
            with self.subTest(plate=plate):
                self.assertLess(
                    tiling.surface_fraction(
                        drawn[plate].symmetric_difference(then[plate])
                    ),
                    1e-4,
                    "the drawing is the state at duration",
                )
                self.assertAlmostEqual(
                    tiling.surface_fraction(now[plate]),
                    tiling.surface_fraction(drawn[plate]),
                    places=4,
                )
        self.assertTrue(now[101].equals_exact(then[101], 1e-9), "Pacifica has no arrow")
        carried = pk.rotate_about_pole(ll(-85, 60), ll(0, -30), math.radians(20))
        lat, lon = map(math.degrees, pk.latitude_longitude(carried))
        self.assertTrue(
            now[102].contains(shapely.Point(lon, lat)), "Eastland moved 20 deg north"
        )
        self.assertFalse(now[102].contains(shapely.Point(60, -85)), "and left there")
        self.assertTrue((self.snapshot_folder() / "next" / "plates.geojson").is_file())

    def test_it_writes_the_rotations_the_arrows_draw(self):
        self.draw()
        self.assertEqual(self.prepare(), ["earth"])
        out = self.snapshot_folder() / "gplates"
        lines = (out / "rotations.rot").read_text().splitlines()
        rows = {
            (int(l.split()[0]), float(l.split()[1])): [float(v) for v in l.split()[2:5]]
            for l in lines
        }
        self.assertEqual(sorted({k[0] for k in rows}), [101, 102, 201])
        for plate in (101, 102, 201):
            self.assertEqual(rows[plate, 0.0][2], 0.0, "identity at the present")
        self.assertEqual(
            rows[101, 200.0][2], 0.0, "Pacifica has no arrow and stands still"
        )
        lat, lon, angle = rows[102, 200.0]
        self.assertAlmostEqual(lat, 0, places=5)
        self.assertAlmostEqual(lon, -30, places=5)
        self.assertAlmostEqual(
            angle, -20, places=5, msg="the arrow reversed: back to the drawing"
        )
        self.assertTrue(
            all(l.split()[5] == "000" for l in lines), "relative to the fixed plate 0"
        )

        plates = json.loads((out / "plates.geojson").read_text())["features"]
        self.assertEqual([p["properties"]["PLATEID1"] for p in plates], [101, 102, 201])
        westland = plates[2]["geometry"]["coordinates"][0][0]
        self.assertLessEqual(longest_edge(westland), 1.0 + 1e-9)
        continents = json.loads((out / "continents.geojson").read_text())["features"]
        self.assertEqual(
            [c["properties"]["NAME"] for c in continents], ["Straddle", "Lone"]
        )
        settings = json.loads((out / "tectonics.json").read_text())
        self.assertEqual((settings["duration"], settings["step"]), (200.0, 10.0))
        eastland = next(p for p in settings["plates"] if p["plate_id"] == 102)
        self.assertAlmostEqual(eastland["rate"], 0.1)

    def test_an_empty_drawing_is_skipped_and_the_timeline_read_from_map_yml(self):
        self.draw()
        self.draw("earth_moon_1")
        empty = self.temp("earth_moon_1") / "plates.gpkg"
        connection = sqlite3.connect(empty)
        connection.execute("DELETE FROM plates")
        connection.commit()
        connection.close()
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        body["tectonics"] = {"duration": 50}
        path.write_text(yaml.safe_dump(body))
        self.assertEqual(self.prepare(), ["earth"])
        rot = (self.snapshot_folder(4_650_000_000) / "gplates" / "rotations.rot").read_text()
        self.assertIn("102 50.0 ", rot)

    def test_a_timeline_whose_step_exceeds_it_is_refused(self):
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        body["tectonics"] = {"duration": 5, "step": 10}
        path.write_text(yaml.safe_dump(body))
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "step <= duration"
        ):
            sh.services.cartography.read_manifest(self.project)

    def test_qgis_learns_where_each_bodys_plates_live(self):
        with computed():
            sh.services.CartographyService().write_qgis(self.project)
        bodies = json.loads(
            (self.project / "earth" / "qgis" / "project.json").read_text()
        )["bodies"]
        self.assertEqual(
            bodies[0]["tectonics"],
            [
                {
                    "name": "temp",
                    "gpkg": "../tectonics/temp/plates.gpkg",
                    "seed": "../tectonics/temp/seed",
                    "reconstructed": "../tectonics/temp/reconstructed",
                }
            ],
        )

    def sol_age(self):
        world = yaml.safe_load((self.project / "world.yml").read_text())
        return next(e for e in world["world"]["entities"] if e["id"] == "sol")["current_age"]

    def test_a_snapshot_is_named_by_the_stars_age_at_its_end_and_ages_the_star(self):
        self.draw()
        self.prepare()
        self.assertEqual(
            sh.services.tectonics.tectonic_folders(self.project, "earth"),
            [self.snapshot_folder()],
        )
        self.assertEqual(self.sol_age(), {"value": 4.8, "unit": "Gyr"})

    def test_an_age_changed_by_hand_is_refused(self):
        (self.snapshot_folder(4_700_000_000) / "gplates").mkdir(parents=True)
        self.draw()
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "its newest snapshot is at 4700000000"
        ):
            self.prepare()

    def test_a_snapshot_ending_before_another_bodys_is_refused(self):
        self.snapshot_folder(4_600_000_000).mkdir(parents=True)
        self.snapshot_folder(5_100_000_000, "earth_moon_1").mkdir(parents=True)
        self.draw()
        older = seed_world(Star={"current_age": {"value": 5.1, "unit": "Gyr"}})
        with computed(older), self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "let it last at least 500 Myr"
        ):
            sh.services.TectonicsService().prepare(self.project)

    def test_the_next_present_has_no_needles_or_cracks(self):
        self.draw()
        self.prepare()
        following = snapshot(self.snapshot_folder() / "next" / "plates.geojson")
        self.assertEqual(sum(needles(plate) for plate in following.values()), 0)

    def test_the_next_snapshot_starts_from_the_latest_present(self):
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "is reconstructed without a temp"
        ):
            self.next_snapshot()
        present = self.snapshot_folder() / "next"
        present.mkdir(parents=True)
        for kind in ("plates", "continents"):
            (present / (kind + ".geojson")).write_text('{"features": []}')
        (self.snapshot_folder() / "gplates").mkdir()
        (self.snapshot_folder() / "gplates" / "tectonics.json").write_text(
            json.dumps({"duration": 200.0, "radius": 6.371e6, "plates": []})
        )
        self.assertEqual(self.next_snapshot(), [self.temp()])
        self.assertEqual(
            sorted(p.name for p in (self.temp() / "seed").iterdir()),
            ["continents.geojson", "plates.geojson"],
        )
        self.assertEqual(
            sh.services.tectonics.tectonic_folders(self.project, "earth"),
            [self.snapshot_folder(), self.temp()],
        )
        self.assertEqual(self.prepare(), [], "an empty seed has nothing to turn")

    def test_the_present_day_reconstruction_becomes_a_locked_guide_layer(self):
        reconstructed = self.temp() / "reconstructed"
        reconstructed.mkdir(parents=True)
        (reconstructed / "continents_0Ma.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "properties": {},
                            "geometry": box(10, -20, 50, 20),
                        }
                    ],
                }
            )
        )
        with computed():
            sh.services.CartographyService().refresh(self.project)
        svg = sh.services.svg
        root = svg.read(self.project / "earth" / "inkscape" / "map.svg").getroot()
        layer = next(g for g in root if g.get("id") == "shamash-tectonics")
        self.assertEqual(layer.get(svg._q(svg.SHAMASH, "owner")), "shamash")
        self.assertEqual(layer.get(svg._q(svg.SODIPODI, "insensitive")), "true")
        self.assertIn(
            "shamash-tectonics",
            svg.generated_layers(svg.read(self.project / "earth" / "inkscape" / "map.svg")),
        )
        path = next(
            e
            for e in layer.iter()
            if e.get("id") == "shamash-tectonics-continents-path"
        )
        self.assertTrue(
            path.get("d").startswith("M190,110 L230,110"), "x = lon + 180, y = 90 - lat"
        )
        moon = svg.read(self.project / "earth_moon_1" / "inkscape" / "map.svg").getroot()
        self.assertFalse(
            any(g.get("id") == "shamash-tectonics" for g in moon),
            "nothing reconstructed there",
        )


class Generate(SeedProject, unittest.TestCase):
    EARTH = {
        "radius": 6.371e6,
        "degree": 5,
        "plate_speed": 49.3,
        "continental_fraction": 0.3,
        "duration": 200.0,
        "regime": "mobile lid",
    }

    @classmethod
    def setUpClass(cls):
        cls.result = generated.generate(cls.EARTH, Grid(4.0), 0)

    def setUp(self):
        super().setUp()
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        body["tectonics"]["resolution"] = 4.0
        path.write_text(yaml.safe_dump(body))

    def generate(self, data=None, overwrite=False):
        with computed(data), contextlib.redirect_stdout(io.StringIO()):
            return sh.services.TectonicsService().generate(self.project, overwrite)

    def test_the_seed_holds_moving_plates_and_continents(self):
        self.assertEqual(self.generate(), ["earth"])
        seed = self.temp() / "seed"
        read = lambda name: json.loads((seed / (name + ".geojson")).read_text())
        plates = [f["properties"] for f in read("plates")["features"]]
        self.assertGreater(len({p["PLATEID1"] for p in plates}), 10)
        for plate in plates:
            self.assertGreater(plate["speed"], 0)
            self.assertTrue(0 <= plate["direction"] < 360)
            self.assertIn("spin", plate)
        self.assertFalse((seed / "motion.geojson").exists(), "no arrows")
        self.assertTrue(read("continents")["features"])
        self.assertEqual(json.loads((seed / "plates.json").read_text())["degree"], 5)
        convection = self.project / "earth" / "tectonics" / "convection"
        self.assertTrue((convection / "convection.asc").is_file())
        self.assertTrue((convection / "flow.geojson").is_file())

    def test_a_drawing_is_only_replaced_when_asked(self):
        self.draw()
        with self.assertRaises(sh.core.exceptions.MapProjectError):
            self.generate()
        self.generate(overwrite=True)
        self.assertTrue((self.temp() / "plates.gpkg.bak").is_file())
        self.assertFalse((self.temp() / "plates.gpkg").exists())
        with self.assertRaises(sh.core.exceptions.MapProjectError):
            self.generate()

    def test_an_upwelling_in_map_yml_becomes_the_potential_high_around_it(self):
        sh.services.cartography.set_body_wells(
            self.project, "earth", [{"lon": -60, "lat": 20, "kind": "up"}]
        )
        self.generate()
        values, cell = orogen.grid.read_asc(
            self.project / "earth" / "tectonics" / "convection" / "convection.asc"
        )
        i, j = numpy.unravel_index(numpy.nanargmax(values), values.shape)
        lon, lat = -180 + (j + 0.5) * cell, 90 - (i + 0.5) * cell
        self.assertLess(math.hypot((lon + 60) * math.cos(math.radians(20)), lat - 20), 20)

    def test_wells_are_checked_and_written_keeping_comments(self):
        path = sh.services.cartography.manifest_path(self.project, "earth")
        path.write_text("# mine\n" + path.read_text())
        sh.services.cartography.set_body_wells(
            self.project, "earth", [{"lon": 10, "lat": -5, "kind": "down"}]
        )
        self.assertTrue(path.read_text().startswith("# mine\n"))
        entry = sh.services.cartography.read_manifest(self.project)["bodies"]["earth"]
        self.assertEqual(sh.services.tectonics.wells_of(entry), [(10, -5, -1)])
        for wells in ([{"lon": 10, "lat": 95, "kind": "up"}], [{"lon": 0, "lat": 0, "kind": "sideways"}], {"lon": 0}):
            with self.subTest(wells=wells):
                with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "wells is a list"):
                    sh.services.cartography.set_body_wells(self.project, "earth", wells)

    def reconstructed(self, years, duration, times):
        snapshot = self.snapshot_folder(years)
        for folder in ("reconstructed", "gplates", "next"):
            (snapshot / folder).mkdir(parents=True, exist_ok=True)
        for t in times:
            (snapshot / "reconstructed" / "plates_{}Ma.geojson".format(t)).write_text("{}")
        (snapshot / "next" / "plates.geojson").write_text("{}")
        (snapshot / "gplates" / "tectonics.json").write_text(
            json.dumps({"duration": duration})
        )

    def test_the_frames_are_the_reconstructed_times_in_order(self):
        self.reconstructed(4_700_000_000, 100, (100, 0, 10))
        (self.snapshot_folder(4_700_000_000) / "reconstructed" / "continents_0Ma.geojson").write_text("{}")
        self.assertEqual(
            sh.services.tectonics.frames(self.project, "earth"),
            {
                "snapshot": "earth-4700000000",
                "times": [0, 10, 100],
                "preview": False,
                "snapshots": [
                    {"snapshot": "earth-4700000000", "duration": 100.0, "offset": 0.0, "times": [0, 10, 100]}
                ],
            },
        )

    def test_an_earlier_snapshot_is_as_old_as_the_later_ones_last(self):
        self.reconstructed(4_800_000_000, 200, (0, 100, 200))
        self.reconstructed(4_850_000_000, 50, (0, 50))
        self.reconstructed(4_880_000_000, 30, (0, 30))
        (self.temp() / "seed").mkdir(parents=True)
        listed = sh.services.tectonics.frames(self.project, "earth")["snapshots"]
        self.assertEqual(
            [(p["snapshot"], p["duration"], p["offset"]) for p in listed],
            [
                ("earth-4800000000", 200.0, 80.0),
                ("earth-4850000000", 50.0, 30.0),
                ("earth-4880000000", 30.0, 0.0),
                ("temp", None, 0.0),
            ],
        )

    def test_removing_the_latest_snapshot_brings_back_the_one_before(self):
        self.reconstructed(4_800_000_000, 200, (0, 200))
        self.reconstructed(4_850_000_000, 50, (0, 50))
        removed = sh.services.tectonics.remove_latest_folder(self.project, "earth")
        self.assertEqual(removed, self.snapshot_folder().with_name("earth-4850000000.removed"))
        self.assertTrue((removed / "gplates" / "tectonics.json").is_file())
        frames = sh.services.tectonics.frames(self.project, "earth")
        self.assertEqual((frames["snapshot"], frames["times"]), ("earth-4800000000", [0, 200]))
        self.assertEqual([p["snapshot"] for p in frames["snapshots"]], ["earth-4800000000"])
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "first snapshot cannot be removed"):
            sh.services.tectonics.remove_latest_folder(self.project, "earth")
        self.assertTrue(self.snapshot_folder().is_dir())

    def test_map_tectonics_reads_the_seed_without_qgis(self):
        self.generate()
        seed = self.temp() / "seed"
        tectonics = sh.services.tectonics.service
        plates = tectonics.plate_ids(seed, tectonics.seed_layer(seed, "plates"))
        motions = tectonics.plate_motions(seed, plates, [], 6.371e6, 200.0)
        self.assertEqual(sorted(motions), sorted(plates))

    def test_a_stagnant_lid_is_one_plate_that_stands_still(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logs:
            self.generate(seed_world(Tectonics={"yield_stress": 4e8}))
        self.assertIn("stagnant lid", logs.output[0])
        seed = self.temp() / "seed"
        self.assertEqual(
            len(json.loads((seed / "plates.geojson").read_text())["features"]), 1
        )
        plate = json.loads((seed / "plates.geojson").read_text())["features"][0]
        self.assertNotIn("speed", plate["properties"])

    def assert_tiles(self, result):
        shapes = [shapely.union_all(parts) for _, parts in result["plates"]]
        total = sum(tiling.surface_fraction(shape) for shape in shapes)
        covered = tiling.surface_fraction(shapely.union_all(shapes))
        self.assertAlmostEqual(covered, 1.0, delta=1e-3)
        self.assertAlmostEqual(total, covered, delta=1e-3, msg="no overlap")

    def test_the_plates_tile_the_globe(self):
        self.assert_tiles(self.result)

    def test_a_resolution_inexact_in_binary_still_tiles_the_globe(self):
        result = generated.generate(self.EARTH, Grid(3.6), 0)
        self.assert_tiles(result)
        land = shapely.union_all([shapely.union_all(c) for c in result["continents"]])
        self.assertAlmostEqual(
            tiling.surface_fraction(land),
            self.EARTH["continental_fraction"],
            delta=0.02,
        )

    def test_every_plate_carries_exactly_its_fitted_rotation(self):
        result = self.result
        polygons = dict(result["plates"])
        self.assertEqual(sorted(result["motion"]), sorted(polygons))
        for plate_id, given in result["motion"].items():
            with self.subTest(plate=plate_id):
                at = motion.centre(generated.rings(polygons[plate_id]))
                omega = motion.omega(
                    given["direction"],
                    given["speed"],
                    given["spin"],
                    at,
                    self.EARTH["radius"],
                )
                spin = result["spins"][plate_id - generated.FIRST_PLATE_ID]
                numpy.testing.assert_allclose(
                    omega, spin * generated.SECONDS_PER_MYR, rtol=1e-9
                )


class Terrain(SeedProject, unittest.TestCase):

    def reconstruct(self, folder):
        for path in (
            folder / "reconstructed" / "plates_0Ma.geojson",
            folder / "next" / "plates.geojson",
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"type": "FeatureCollection", "features": []}')

    def build(self):
        with computed(), contextlib.redirect_stdout(io.StringIO()):
            return sh.services.TerrainService().build(self.project)

    def test_only_a_snapshot_with_a_present_counts_as_reconstructed(self):
        reconstruction = sh.services.tectonics.reconstruction
        self.assertIsNone(reconstruction(self.project, "earth"))
        self.reconstruct(self.temp())
        self.assertIsNone(reconstruction(self.project, "earth"), "temp is not a snapshot yet")
        self.temp().rename(self.snapshot_folder())
        (self.temp() / "seed").mkdir(parents=True)
        self.assertIsNone(
            reconstruction(self.project, "earth"), "no present snapshot yet"
        )
        present = (
            sh.services.snapshots.marks_directory(self.project, "earth")
            / self.snapshot_folder().name
        )
        self.reconstruct(present)
        self.assertEqual(reconstruction(self.project, "earth"), present)

    def test_nothing_to_build_is_a_warning(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logs:
            self.assertEqual(self.build(), [])
        self.assertIn("no body has a reconstructed snapshot", logs.output[0])

    def test_the_dem_spans_the_maps_range_and_is_linked_into_the_height_channel(self):
        self.draw()
        self.prepare()
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        body["terrain"] = {"resolution": 1}
        path.write_text(yaml.safe_dump(body))
        self.assertEqual(self.build(), ["earth"])
        out = sh.services.terrain.terrain_directory(self.project, "earth")
        with computed():
            low, high = sh.services.cartography.snapped_elevation(
                "earth", sh.services.cartography.ELEVATION_RANGE
            )[0]
        described = json.loads((out / "dem.json").read_text())
        self.assertEqual(
            {key: described[key] for key in ("resolution", "elevation")},
            {"resolution": 1.0, "elevation": [low, high]},
        )
        self.assertGreater(described["volcanoes"], 0)
        self.assertEqual(sh.services.cartography.png_size(out / "dem.png"), (360, 180))
        self.assertEqual(
            sh.services.cartography.png_size(out / "volcanoes.png"), (360, 180)
        )
        self.assertTrue((out / "dem.pgw").is_file())
        root = sh.services.svg.read(self.project / "earth" / "inkscape" / "map.svg").getroot()
        image = next(e for e in root.iter() if e.get("id") == "shamash-terrain")
        self.assertEqual(
            image.get(sh.services.svg._q(sh.services.svg.XLINK, "href")),
            "../terrain/earth-4800000000/dem_8bit.png",
        )

    def built_dem(self, **settings) -> tuple:
        sh.services.cartography.set_body_settings(
            self.project, "earth", "terrain", settings
        )
        self.build()
        out = sh.services.terrain.terrain_directory(self.project, "earth")
        return (
            read_png_rows(out / "dem.png", 16, 0),
            read_png_rows(out / "dem_8bit.png", 8, 0),
        )

    def test_an_area_rebuilds_the_terrain_only_inside_it(self):
        self.draw()
        self.prepare()
        before16, before8 = self.built_dem(resolution=1, seed=0)
        draw_areas(self.project, "earth", WEST, EAST)
        after16, after8 = self.built_dem(seed=1, area=1)
        with computed():
            radius = sh.god.summons("earth").radius
        inside = Grid(1.0).area_weight([WEST], radius) > 0
        wide = numpy.repeat(inside, 2, axis=1)
        self.assertTrue((after16[~wide] == before16[~wide]).all())
        self.assertTrue((after8[~inside] == before8[~inside]).all())
        self.assertFalse((after16[wide] == before16[wide]).all())
        self.assertFalse((after8[inside] == before8[inside]).all())

    def test_an_area_without_a_terrain_to_keep_is_refused(self):
        self.draw()
        self.prepare()
        draw_areas(self.project, "earth", WEST)
        sh.services.cartography.set_body_settings(
            self.project, "earth", "terrain", {"resolution": 1, "area": 1}
        )
        with self.assertRaisesRegex(ValueError, "build the terrain everywhere first"):
            self.build()

    def heights(self):
        out = sh.services.terrain.terrain_directory(self.project, "earth")
        return read_png16(out / "dem.png", *json.loads((out / "dem.json").read_text())["elevation"])

    def area_weight(self):
        with computed():
            radius = sh.god.summons("earth").radius
        return Grid(1.0).area_weight([WEST], radius)

    def test_a_new_dem_clipped_to_an_area_is_sea_level_outside_it(self):
        self.draw()
        self.prepare()
        draw_areas(self.project, "earth", WEST)
        self.built_dem(resolution=1, seed=0, area=1, fresh=1)
        clipped = self.heights()
        self.built_dem(area=0, fresh=0)
        everywhere = self.heights()
        weight = self.area_weight()
        self.assertTrue((abs(clipped[weight == 0]) < 1e-6).all())
        self.assertTrue((clipped[weight == 1] == everywhere[weight == 1]).all())
        self.assertFalse((everywhere[weight == 0] == 0).all())

    def test_a_new_dem_not_clipped_is_the_whole_globe(self):
        self.draw()
        self.prepare()
        draw_areas(self.project, "earth", WEST)
        everywhere = self.built_dem(resolution=1, seed=0)
        unclipped = self.built_dem(area=1, fresh=1, clip=0)
        self.assertTrue((unclipped[0] == everywhere[0]).all())
        self.assertTrue((unclipped[1] == everywhere[1]).all())

    def test_fresh_and_clip_are_0_or_1(self):
        for key in ("fresh", "clip"):
            with self.subTest(key=key), self.assertRaisesRegex(
                sh.core.exceptions.MapProjectError, "terrain.fresh is 0"
            ):
                sh.services.cartography.set_body_settings(self.project, "earth", "terrain", {key: 2})

    def land_share(self, inside) -> tuple:
        out = sh.services.terrain.terrain_directory(self.project, "earth")
        elevation = json.loads((out / "dem.json").read_text())["elevation"]
        land = read_png16(out / "dem.png", *elevation) > 0
        return land[inside].mean(), land[~inside].mean()

    def test_drawn_continents_are_the_land_instead_of_the_reconstructed_ones(self):
        self.draw()
        self.prepare()
        drawn = [
            [
                [100.0, -30.0],
                [140.0, -30.0],
                [140.0, 10.0],
                [100.0, 10.0],
                [100.0, -30.0],
            ]
        ]
        write_gpkg(
            sh.services.terrain.continents_path(self.project, "earth"),
            sh.services.terrain.CONTINENT_LAYER,
            [(polygon_wkb(drawn), {})],
        )
        inside = Grid(1.0).rasterise(shapely.Polygon(drawn[0]))
        self.built_dem(resolution=1, continents=0)
        reconstructed = self.land_share(inside)
        with mock.patch.object(
            orogen.boundaries, "classify", wraps=orogen.boundaries.classify
        ) as classify:
            self.built_dem(continents=1)
        self.assertEqual(
            classify.call_args.args[-1].bounds, (100.0, -30.0, 140.0, 10.0)
        )
        on_drawn = self.land_share(inside)
        self.assertLess(reconstructed[0], 0.05)
        self.assertGreater(on_drawn[0], 0.8)
        self.assertLess(on_drawn[1], 0.01)

    def test_drawn_continents_without_a_drawing_are_refused(self):
        self.draw()
        self.prepare()
        sh.services.cartography.set_body_settings(
            self.project, "earth", "terrain", {"resolution": 1, "continents": 1}
        )
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "holds no continents"
        ):
            self.build()
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "terrain.continents is 0"
        ):
            sh.services.cartography.set_body_settings(
                self.project, "earth", "terrain", {"continents": 2}
            )

    def test_the_dem_goes_under_what_is_painted_and_replaces_its_old_self(self):
        svg = sh.services.svg
        layer = svg.channel_layer("height")
        ET.SubElement(layer, svg._q(svg.SVG, "path"), {"id": "painted"})
        svg.put_image(layer, "dem", "old.png", 100)
        svg.put_image(layer, "dem", "new.png", 100)
        self.assertEqual([child.get("id") for child in layer], ["dem", "painted"])
        self.assertEqual(layer[0].get(svg._q(svg.XLINK, "href")), "new.png")

    def test_a_resolution_outside_0_to_1_degree_is_refused(self):
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        self.assertEqual(body["terrain"], sh.services.cartography.TERRAIN)
        body["terrain"] = {"resolution": 0}
        path.write_text(yaml.safe_dump(body))
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "terrain.resolution"
        ):
            sh.services.cartography.read_manifest(self.project)

    def test_a_resolution_that_does_not_divide_180_degrees_is_refused(self):
        for section in ("terrain", "climate", "tectonics"):
            with (
                self.subTest(section=section),
                self.assertRaisesRegex(
                    sh.core.exceptions.MapProjectError,
                    r"{}.resolution must divide 180 degrees.*like 0.18 or 0.2".format(
                        section
                    ),
                ),
            ):
                sh.services.cartography.set_body_settings(
                    self.project, "earth", section, {"resolution": 0.19}
                )
        sh.services.cartography.set_body_settings(
            self.project, "earth", "terrain", {"resolution": 0.25}
        )


if __name__ == "__main__":
    unittest.main()
