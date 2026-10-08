"""The Blender scene's numbers, checked as geometry rather than as text.

Every orientation is tested by what it does to a direction -- where the star
lands on the planet's own map, which way a moon looks -- so a transposed
matrix or a flipped sign fails on the quantity that would look wrong in the
render.
"""

import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml
from naturedynamics.astrophysics import orbital, photometry

import shamash as sh
from shamash.services.scene import service as scene_service
from tests.worlds import computed, quiet_logging, seed_world

DEG = math.radians


def body_frame(rotation, vector):
    """A world direction in a body's own axes: the transpose undoes it."""
    return [
        sum(rotation[row][col] * vector[row] for row in range(3)) for col in range(3)
    ]


def lat_lon(v):
    return (
        math.degrees(math.asin(v[2] / math.hypot(*v))),
        math.degrees(math.atan2(v[1], v[0])),
    )


class Scene(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def bake(self, world=None, png=False):
        with computed(world):
            sh.services.CartographyService().init_project("earth", self.tmp / "m")
            if png:
                (self.tmp / "m" / "earth" / "map.png").write_bytes(b"")
            sh.services.SceneService().write_blender(self.tmp / "m")
        return json.loads((self.tmp / "m" / "blender" / "scene.json").read_text())

    def test_the_star_is_overhead_at_the_subsolar_longitude_on_the_equator(self):
        world = seed_world(
            Planet={
                "subsolar_longitude": {"value": 75.0, "unit": "deg"},
                "axial_tilt": {"value": 30.0, "unit": "deg"},
            }
        )
        scene = self.bake(world)
        planet = scene["bodies"][0]
        lat, lon = lat_lon(body_frame(planet["rotation"], scene["star"]["direction"]))
        self.assertAlmostEqual(lat, 0.0, places=9)  # an equinox
        self.assertAlmostEqual(lon, 75.0, places=9)

    def test_the_pole_leans_towards_plus_y_by_the_tilt(self):
        planet = self.bake()["bodies"][0]
        pole = [row[2] for row in planet["rotation"]]
        for got, wanted in zip(pole, (0.0, math.sin(DEG(23.44)), math.cos(DEG(23.44)))):
            self.assertAlmostEqual(got, wanted, places=12)

    def test_rotations_are_rotations(self):
        for body in self.bake()["bodies"]:
            with self.subTest(body=body["id"]):
                m = body["rotation"]
                for i in range(3):
                    for j in range(3):
                        dot = sum(m[k][i] * m[k][j] for k in range(3))
                        self.assertAlmostEqual(dot, float(i == j), places=12)

    def test_starlight_is_the_inverse_square_at_the_equinox_distance(self):
        scene = self.bake()
        with computed():
            earth = sh.god.summons("earth")
            orbit = sh.god.summons(earth.parent_orbit)
            star = earth.habitability_star()
            distance = orbital.conic_radius(
                orbit.semi_major_axis,
                orbit.eccentricity,
                math.pi - orbit.longitude_of_periapsis,
            )
            expected = photometry.inverse_square_flux(star.luminosity, distance)
            perihelion, aphelion = earth.main_star_apparent_brightness
        self.assertAlmostEqual(scene["star"]["irradiance"], expected, places=6)
        self.assertTrue(aphelion < scene["star"]["irradiance"] < perihelion)
        self.assertAlmostEqual(
            2 ** scene["exposure"] * scene["star"]["irradiance"] / math.pi,
            scene_service.EXPOSURE_TARGET,
        )

    def test_a_moon_sits_at_periapsis_facing_its_planet(self):
        world = seed_world()
        for entry in world["world"]["entities"]:
            if entry["id"] == "earth_stable_orbit_1":
                entry["raan"] = {"value": 90.0, "unit": "deg"}
        scene = self.bake(world)
        moon = scene["bodies"][1]
        with computed(world):
            earth = sh.god.summons("earth")
            orbit = sh.god.summons("earth_stable_orbit_1")
            periapsis = orbit.perihelion_distance / earth.radius
            north = orbital.orbit_normal(orbit.inclination, orbit.raan)
        self.assertAlmostEqual(math.hypot(*moon["location"]), periapsis, places=9)
        facing = [row[0] for row in moon["rotation"]]
        towards_planet = [-c / periapsis for c in moon["location"]]
        for got, wanted in zip(
            facing + [row[2] for row in moon["rotation"]], towards_planet + list(north)
        ):
            self.assertAlmostEqual(got, wanted, places=12)

    def test_textures_are_used_when_exported(self):
        self.assertIsNone(self.bake()["bodies"][0]["texture"])
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(
            self.bake(png=True)["bodies"][0]["texture"], "../earth/map.png"
        )

    def test_the_atmosphere_is_twelve_scale_heights_deep(self):
        shell = self.bake()["bodies"][0]["atmosphere"]
        with computed():
            height = sum(sh.god.summons("earth_atmosphere").scale_height) / 2
            radius = sh.god.summons("earth").radius
        self.assertAlmostEqual(shell["radius"], 1 + 12 * height / radius, places=12)

    def test_channels_are_used_once_exported(self):
        body = self.bake()["bodies"][0]
        self.assertEqual(
            body["channels"], {name: None for name in sh.services.svg.CHANNELS}
        )
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with computed():
            sh.services.CartographyService().init_project("earth", self.tmp / "m")
            for name in ("height", "clouds"):
                (self.tmp / "m" / "earth" / (name + ".png")).write_bytes(b"")
            sh.services.SceneService().write_blender(self.tmp / "m")
            radius = sh.god.summons("earth").radius
        body = json.loads((self.tmp / "m" / "blender" / "scene.json").read_text())[
            "bodies"
        ][0]
        self.assertEqual(body["channels"]["height"], "../earth/height.png")
        self.assertIsNone(body["channels"]["water"])
        low, high = sh.services.cartography.ELEVATION_RANGE
        self.assertAlmostEqual(body["relief"], (high - low) / radius, places=15)
        self.assertAlmostEqual(
            (body["clouds_radius"] - 1) * radius, scene_service.CLOUD_ALTITUDE, places=6
        )

    def test_unpainted_ground_is_sea_where_there_is_an_ocean(self):
        earth, moon = self.bake()["bodies"]
        # Sea level is grey 140 of the default range; 141 is the first land.
        self.assertLess(140 / 255, earth["ocean_below"])
        self.assertLess(earth["ocean_below"], 141 / 255)
        self.assertIsNone(moon["ocean_below"], "no atmosphere, no ocean")

    def test_map_yml_decides_which_bodies_have_an_ocean(self):
        self.bake()
        path = self.tmp / "m" / sh.services.cartography.MANIFEST
        manifest = yaml.safe_load(path.read_text())
        manifest["bodies"]["earth"]["ocean"] = False
        del manifest["bodies"]["earth_moon_1"]["ocean"]
        path.write_text(yaml.safe_dump(manifest))
        with computed():
            sh.services.SceneService().write_blender(self.tmp / "m")
        earth, moon = json.loads(
            (self.tmp / "m" / "blender" / "scene.json").read_text()
        )["bodies"]
        self.assertIsNone(earth["ocean_below"])
        self.assertIsNone(moon["ocean_below"], "without the key: by atmosphere")

    def test_night_lights_are_a_fraction_of_daylight(self):
        scene = self.bake()
        self.assertAlmostEqual(
            scene["bodies"][0]["night_emission"],
            scene_service.NIGHT_FRACTION * scene["star"]["irradiance"] / math.pi,
        )

    def test_a_scene_is_built_around_a_planet(self):
        with computed():
            sh.services.CartographyService().init_project(
                "earth_moon_1", self.tmp / "moon"
            )
            with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "planet"):
                sh.services.SceneService().write_blender(self.tmp / "moon")


def cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


class Loop(unittest.TestCase):
    """The animation, checked against laws rather than against the solver:
    Kepler's second law for both orbits, the moon's extremes, the spin."""

    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, tmp)
        with computed():
            sh.services.CartographyService().init_project("earth", tmp / "m")
            sh.services.SceneService().write_blender(tmp / "m")
            moon_orbit = sh.god.summons("earth_stable_orbit_1")
            earth = sh.god.summons("earth")
            cls.periapsis = moon_orbit.perihelion_distance / earth.radius
            cls.apoapsis = moon_orbit.aphelion_distance / earth.radius
            cls.rotation_period = earth.rotation_period
            cls.loop_period = moon_orbit.orbital_period
        cls.scene = json.loads((tmp / "m" / "blender" / "scene.json").read_text())
        cls.animation = cls.scene["animation"]

    def test_frame_zero_is_the_static_scene(self):
        for body in self.scene["bodies"]:
            first = self.animation["bodies"][body["id"]][0]
            self.assertEqual(first["location"], body["location"])
            self.assertEqual(first["rotation"], body["rotation"])
        self.assertEqual(
            self.animation["star"][0]["direction"], self.scene["star"]["direction"]
        )
        self.assertEqual(self.animation["frames"], 240)
        self.assertEqual(self.animation["loop"], "one orbit of earth_moon_1")

    def test_the_moon_sweeps_equal_areas_from_periapsis_to_apoapsis(self):
        moon = [pose["location"] for pose in self.animation["bodies"]["earth_moon_1"]]
        self.assertAlmostEqual(math.hypot(*moon[0]), self.periapsis, places=9)
        self.assertAlmostEqual(math.hypot(*moon[120]), self.apoapsis, places=9)
        areas = [
            math.hypot(*cross(a, b)) / 2 for a, b in zip(moon, moon[1:] + moon[:1])
        ]  # the last pair closes the loop, back to periapsis
        self.assertLess((max(areas) - min(areas)) / min(areas), 1e-4)

    def test_the_planet_sweeps_equal_areas_around_its_star(self):
        star = self.animation["star"]
        # r is proportional to 1/sqrt(irradiance), so this reads distance off
        # the light and angle off the direction, independently of the solver.
        rates = [
            math.acos(
                min(1.0, sum(x * y for x, y in zip(a["direction"], b["direction"])))
            )
            / math.sqrt(a["irradiance"] * b["irradiance"])
            for a, b in zip(star, star[1:])
        ]
        self.assertLess((max(rates) - min(rates)) / min(rates), 1e-6)
        self.assertTrue(all(abs(light["direction"][2]) < 1e-15 for light in star))

    def test_the_planet_turns_eastwards_about_its_pole_once_a_day(self):
        poses = self.animation["bodies"]["earth"]
        step = 2 * math.pi * self.animation["seconds_per_frame"] / self.rotation_period
        pole = [row[2] for row in poses[0]["rotation"]]
        for before, after in zip(poses, poses[1:]):
            # The turn between frames, seen in world space: R_after R_before^T.
            x_before = [row[0] for row in before["rotation"]]
            x_after = [row[0] for row in after["rotation"]]
            turn = math.atan2(
                sum(p * c for p, c in zip(pole, cross(x_before, x_after))),
                sum(a * b for a, b in zip(x_before, x_after)),
            )
            self.assertAlmostEqual(turn, math.remainder(step, 2 * math.pi), places=9)
            self.assertEqual([row[2] for row in after["rotation"]], pole)
