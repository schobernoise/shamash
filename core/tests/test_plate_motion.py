import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy
from orogen import motion

import shamash as sh
from shamash.services.tectonics import service as tectonics
from tests.worlds import quiet_logging

FIXTURE = Path(__file__).resolve().parent / "data" / "plates.gpkg"
RADIUS = 6.371e6
MM_PER_YEAR = 1e3 / RADIUS


def box(lon, lat, half=5.0):
    return [
        [
            [lon - half, lat - half],
            [lon + half, lat - half],
            [lon + half, lat + half],
            [lon - half, lat + half],
            [lon - half, lat - half],
        ]
    ]


def lonlat(vector):
    x, y, z = vector
    return math.degrees(math.atan2(y, x)), math.degrees(math.asin(z))


class Centre(unittest.TestCase):
    def test_a_small_box_is_centred_on_itself(self):
        lon, lat = lonlat(motion.centre([box(30.0, 20.0)]))
        self.assertAlmostEqual(lon, 30.0, places=9)
        self.assertAlmostEqual(lat, 20.0, delta=0.05)

    def test_the_drawing_direction_does_not_matter(self):
        forward = motion.centre([box(30.0, 20.0)])
        backward = motion.centre([[box(30.0, 20.0)[0][::-1]]])
        numpy.testing.assert_allclose(forward, backward, atol=1e-12)

    def test_a_hole_pulls_the_centre_away_from_itself(self):
        outer = box(0.0, 0.0, half=10.0)[0]
        hole = box(6.0, 0.0, half=3.0)[0]
        lon, _ = lonlat(motion.centre([[outer, hole]]))
        self.assertLess(lon, -0.5)

    def test_a_polar_cap_is_centred_on_its_pole(self):
        ring = [[lon, 60.0] for lon in range(-180, 181, 10)]
        cap = tectonics.unwrapped(ring)
        _, lat = lonlat(motion.centre([[cap]]))
        self.assertAlmostEqual(lat, 90.0, places=6)

    def test_parts_across_the_antimeridian_join_up(self):
        west = [
            [[170.0, -5.0], [180.0, -5.0], [180.0, 5.0], [170.0, 5.0], [170.0, -5.0]]
        ]
        east = [
            [
                [-180.0, -5.0],
                [-170.0, -5.0],
                [-170.0, 5.0],
                [-180.0, 5.0],
                [-180.0, -5.0],
            ]
        ]
        lon, lat = lonlat(motion.centre([west, east]))
        self.assertAlmostEqual(abs(lon), 180.0, places=9)
        self.assertAlmostEqual(lat, 0.0, places=9)


class Attributes(unittest.TestCase):
    at = motion.unit(0.0, 0.0)

    def velocity(self, omega):
        return numpy.cross(omega, self.at) * RADIUS / 1e3

    def test_east_at_the_equator_is_a_turn_about_the_north_pole(self):
        omega = motion.omega(90.0, 50.0, 0.0, self.at, RADIUS)
        numpy.testing.assert_allclose(omega, [0, 0, 50.0 * MM_PER_YEAR], atol=1e-18)
        numpy.testing.assert_allclose(self.velocity(omega), [0, 50.0, 0], atol=1e-9)

    def test_north_moves_the_centre_north(self):
        omega = motion.omega(0.0, 30.0, 0.0, self.at, RADIUS)
        numpy.testing.assert_allclose(self.velocity(omega), [0, 0, 30.0], atol=1e-9)

    def test_positive_spin_turns_anticlockwise_seen_from_above(self):
        omega = motion.omega(0.0, 0.0, 2.0, self.at, RADIUS)
        east_of_centre = motion.unit(1.0, 0.0)
        self.assertGreater(numpy.cross(omega, east_of_centre)[2], 0)
        self.assertAlmostEqual(math.degrees(numpy.linalg.norm(omega)), 2.0, places=12)

    def test_any_rotation_round_trips_through_the_attributes(self):
        rng = numpy.random.default_rng(3)
        for _ in range(50):
            omega = rng.normal(size=3) * 1e-8
            at = rng.normal(size=3)
            at /= numpy.linalg.norm(at)
            given = motion.attributes(omega, at, RADIUS)
            back = motion.omega(
                given["direction"], given["speed"], given["spin"], at, RADIUS
            )
            numpy.testing.assert_allclose(back, omega, rtol=1e-9, atol=1e-22)

    def test_the_attributes_read_as_a_map_would(self):
        given = motion.attributes(
            motion.omega(135.0, 40.0, -0.3, self.at, RADIUS), self.at, RADIUS
        )
        self.assertAlmostEqual(given["direction"], 135.0, places=9)
        self.assertAlmostEqual(given["speed"], 40.0, places=9)
        self.assertAlmostEqual(given["spin"], -0.3, places=12)


def plate(polygons, motion_by_fid=None, fid=1):
    return {
        "name": None,
        "polygons": polygons,
        "fids": [fid],
        "motion": motion_by_fid or {},
    }


class Reading(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_attributes_become_the_same_rotation_the_reconstruction_reads(self):
        plates = {
            101: plate(
                [box(0.0, 0.0)], {1: {"direction": 90.0, "speed": 50.0, "spin": 0.0}}
            )
        }
        pole, angle = tectonics.plate_motions(
            Path("x.gpkg"), plates, [], RADIUS, 100.0
        )[101]
        _, pole_lat = lonlat(pole)
        self.assertAlmostEqual(pole_lat, 90.0, delta=0.05)
        self.assertAlmostEqual(angle, 50.0 * MM_PER_YEAR * 100.0, delta=1e-9)

    def test_a_plate_without_attributes_stands_still(self):
        plates = {101: plate([box(0.0, 0.0)])}
        self.assertEqual(
            tectonics.plate_motions(Path("x.gpkg"), plates, [], RADIUS, 100.0), {}
        )

    def test_a_speed_needs_a_direction_and_features_must_agree(self):
        cases = (
            {1: {"direction": None, "speed": 10.0, "spin": None}},
            {1: {"direction": 10.0, "speed": -1.0, "spin": None}},
            {
                1: {"direction": 10.0, "speed": 5.0, "spin": None},
                2: {"direction": 20.0, "speed": 5.0, "spin": None},
            },
        )
        for given in cases:
            with self.subTest(given=given):
                with self.assertRaises(sh.core.exceptions.PlateDrawingError):
                    tectonics.plate_motions(
                        Path("x.gpkg"),
                        {101: plate([box(0.0, 0.0)], given)},
                        [],
                        RADIUS,
                        100.0,
                    )


class Migration(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.gpkg = Path(tmp.name) / "plates.gpkg"
        shutil.copy(FIXTURE, self.gpkg)

    def read(self):
        gpkg = sh.services.tectonics.gpkg
        plates = tectonics.plate_ids(self.gpkg, gpkg.read_layer(self.gpkg, "plates"))
        arrows = tectonics.legacy_arrows(self.gpkg, gpkg.read_layer)
        return plates, arrows

    def test_old_arrows_turn_into_attributes_once_and_give_the_same_rotation(self):
        plates, arrows = self.read()
        self.assertEqual(len(arrows), 2)
        from_arrows = tectonics.plate_motions(self.gpkg, plates, arrows, RADIUS, 100.0)
        written = sh.services.tectonics.gpkg.read_layer(self.gpkg, "plates")
        moved = [f for f in written if f["properties"].get("speed")]
        self.assertEqual(len(moved), 2)
        plates, _ = self.read()
        from_attributes = tectonics.plate_motions(self.gpkg, plates, [], RADIUS, 100.0)
        self.assertEqual(from_arrows.keys(), from_attributes.keys())
        for plate_id, (pole, angle) in from_arrows.items():
            numpy.testing.assert_allclose(from_attributes[plate_id][0], pole, atol=1e-9)
            self.assertAlmostEqual(from_attributes[plate_id][1], angle, places=12)

    def test_a_drawing_without_a_motion_layer_has_no_arrows(self):
        with sh.services.tectonics.gpkg.sqlite3.connect(self.gpkg) as connection:
            connection.execute(
                "DELETE FROM gpkg_geometry_columns WHERE table_name = 'motion'"
            )
        connection.close()
        _, arrows = self.read()
        self.assertEqual(arrows, [])


class NextSnapshot(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.snapshot = Path(tmp.name) / "earth-4800000000"
        (self.snapshot / "gplates").mkdir(parents=True)
        self.seed = Path(tmp.name) / "plates.geojson"

    def test_each_plate_keeps_turning_about_the_same_pole(self):
        omega = motion.omega(60.0, 45.0, 0.2, motion.unit(10.0, 5.0), RADIUS)
        rate = numpy.linalg.norm(omega)
        pole_lon, pole_lat = lonlat(omega / rate)
        (self.snapshot / "gplates" / "tectonics.json").write_text(
            json.dumps(
                {
                    "duration": 50.0,
                    "radius": RADIUS,
                    "plates": [
                        {
                            "plate_id": 101,
                            "pole": {"lat": pole_lat, "lon": pole_lon},
                            "angle": math.degrees(rate * 50.0),
                        }
                    ],
                }
            )
        )
        moved_on = {"type": "MultiPolygon", "coordinates": [box(40.0, 25.0)]}
        self.seed.write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "properties": {"PLATEID1": 101, "NAME": None},
                            "geometry": moved_on,
                        }
                    ],
                }
            )
        )
        tectonics.carry_motion(self.snapshot, self.seed)
        given = json.loads(self.seed.read_text())["features"][0]["properties"]
        at = motion.centre(tectonics._on_sphere(moved_on))
        back = motion.omega(
            given["direction"], given["speed"], given["spin"], at, RADIUS
        )
        numpy.testing.assert_allclose(back, omega, rtol=1e-9)
        self.assertNotAlmostEqual(given["direction"], 60.0, places=1)
