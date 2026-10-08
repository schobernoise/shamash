"""The Blender scene's numbers, checked as geometry rather than as text.

Every orientation is tested by what it does to a direction -- where the star
lands on the planet's own map, which way a moon looks -- so a transposed
matrix or a flipped sign fails on the quantity that would look wrong in the
render.
"""

import json
import math
import tempfile
import unittest
from pathlib import Path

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

    def test_a_scene_is_built_around_a_planet(self):
        with computed():
            sh.services.CartographyService().init_project(
                "earth_moon_1", self.tmp / "moon"
            )
            with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "planet"):
                sh.services.SceneService().write_blender(self.tmp / "moon")
