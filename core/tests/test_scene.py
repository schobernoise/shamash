import contextlib
import copy
import io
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
from tests.worlds import computed, edit_body, quiet_logging, seed_world

DEG = math.radians


def body_frame(rotation, vector):
    return [
        sum(rotation[row][col] * vector[row] for row in range(3)) for col in range(3)
    ]


def lat_lon(v):
    return (
        math.degrees(math.asin(v[2] / math.hypot(*v))),
        math.degrees(math.atan2(v[1], v[0])),
    )


class Scene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(contextlib.redirect_stderr(io.StringIO()))
        tmp = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        with computed():
            sh.services.CartographyService().init_project("earth", tmp / "m")
            sh.services.SceneService().write_blender(tmp / "m")
        cls.seed_scene = json.loads((tmp / "m" / "blender" / "scene.json").read_text())

    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def seed(self):
        return copy.deepcopy(self.seed_scene)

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
        self.assertAlmostEqual(lat, 0.0, places=9)
        self.assertAlmostEqual(lon, 75.0, places=9)

    def test_the_pole_leans_towards_plus_y_by_the_tilt(self):
        planet = self.seed()["bodies"][0]
        pole = [row[2] for row in planet["rotation"]]
        for got, wanted in zip(pole, (0.0, math.sin(DEG(23.44)), math.cos(DEG(23.44)))):
            self.assertAlmostEqual(got, wanted, places=12)

    def test_rotations_are_rotations(self):
        for body in self.seed()["bodies"]:
            with self.subTest(body=body["id"]):
                m = body["rotation"]
                for i in range(3):
                    for j in range(3):
                        dot = sum(m[k][i] * m[k][j] for k in range(3))
                        self.assertAlmostEqual(dot, float(i == j), places=12)

    def test_starlight_is_the_inverse_square_at_the_equinox_distance(self):
        scene = self.seed()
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
        self.assertIsNone(self.seed()["bodies"][0]["texture"])
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(
            self.bake(png=True)["bodies"][0]["texture"], "../earth/map.png"
        )

    def test_the_atmosphere_is_twelve_scale_heights_deep(self):
        shell = self.seed()["bodies"][0]["atmosphere"]
        with computed():
            height = sum(sh.god.summons("earth_atmosphere").scale_height) / 2
            radius = sh.god.summons("earth").radius
        self.assertAlmostEqual(shell["radius"], 1 + 12 * height / radius, places=12)

    def test_channels_are_used_once_exported(self):
        body = self.seed()["bodies"][0]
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
        earth, moon = self.seed()["bodies"]
        self.assertLess(140 / 255, earth["ocean_below"])
        self.assertLess(earth["ocean_below"], 141 / 255)
        self.assertIsNone(moon["ocean_below"], "no atmosphere, no ocean")

    def test_map_yml_decides_which_bodies_have_an_ocean(self):
        self.bake()
        edit_body(self.tmp / "m", "earth", lambda body: body.update(ocean=False))
        edit_body(self.tmp / "m", "earth_moon_1", lambda body: body.pop("ocean"))
        with computed():
            sh.services.SceneService().write_blender(self.tmp / "m")
        earth, moon = json.loads(
            (self.tmp / "m" / "blender" / "scene.json").read_text()
        )["bodies"]
        self.assertIsNone(earth["ocean_below"])
        self.assertIsNone(moon["ocean_below"], "without the key: by atmosphere")

    def assertLooksAtCentreNorthUp(self, camera, distance):
        rotation, location = camera["rotation"], camera["location"]
        columns = [[rotation[i][c] for i in range(3)] for c in range(3)]
        for a in range(3):
            for b in range(3):
                dot = sum(x * y for x, y in zip(columns[a], columns[b]))
                self.assertAlmostEqual(dot, 1.0 if a == b else 0.0, places=12)
        self.assertAlmostEqual(math.hypot(*location), distance, places=12)
        inward = [-c / distance for c in location]
        view = [-c for c in columns[2]]
        self.assertAlmostEqual(sum(a * b for a, b in zip(view, inward)), 1.0, places=12)
        self.assertGreaterEqual(columns[1][2], -1e-12, "north up, level at a pole")

    def test_every_body_gets_a_camera_turning_with_it(self):
        scene = self.seed()
        radius = {body["id"]: body["radius"] for body in scene["bodies"]}
        locked = [c for c in scene["cameras"] if c.get("parent")]
        self.assertEqual([c["parent"] for c in locked], list(radius))
        for camera in locked:
            with self.subTest(camera=camera["name"]):
                self.assertLooksAtCentreNorthUp(camera, 3 * radius[camera["parent"]])
                self.assertEqual(camera["location"][1:], [0.0, 0.0], "above 0°, 0°")

    def test_map_yml_places_each_camera(self):
        self.bake()
        edit_body(self.tmp / "m", "earth", lambda body: body.update(camera={"lat": 45, "lon": 90, "distance": 2}))
        edit_body(self.tmp / "m", "earth_moon_1", lambda body: body.update(camera={"lat": 90}))
        with computed():
            sh.services.SceneService().write_blender(self.tmp / "m")
        scene = json.loads((self.tmp / "m" / "blender" / "scene.json").read_text())
        earth, moon = [c for c in scene["cameras"] if c.get("parent")]
        for got, want in zip(
            earth["location"], (0, 2 * math.sqrt(0.5), 2 * math.sqrt(0.5))
        ):
            self.assertAlmostEqual(got, want, places=12)
        self.assertLooksAtCentreNorthUp(earth, 2)
        moon_radius = scene["bodies"][1]["radius"]
        self.assertAlmostEqual(moon["location"][2], 3 * moon_radius, places=12)
        self.assertLooksAtCentreNorthUp(moon, 3 * moon_radius)

    def test_night_lights_are_a_fraction_of_daylight(self):
        scene = self.seed()
        self.assertAlmostEqual(
            scene["bodies"][0]["night_emission"],
            scene_service.NIGHT_FRACTION * scene["star"]["irradiance"] / math.pi,
        )

    def test_without_a_mapped_planet_only_the_solar_systems_are_written(self):
        with computed():
            sh.services.CartographyService().init_project(
                "earth_moon_1", self.tmp / "moon"
            )
            sh.services.SceneService().write_blender(self.tmp / "moon")
        scene = json.loads((self.tmp / "moon" / "blender" / "scene.json").read_text())
        self.assertEqual([s["scene"] for s in scene["systems"]], ["solar system Sol"])
        self.assertNotIn("animation", scene)
        self.assertNotIn("observers", scene)


def with_jupiter() -> dict:
    data = seed_world()
    entities = data["world"]["entities"]
    earth = next(e for e in entities if e["id"] == "earth")
    orbit = next(e for e in entities if e["id"] == earth["parent_orbit"])
    jupiter = dict(
        copy.deepcopy(earth),
        id="jupiter",
        name="Jupiter",
        mass={"value": 317.8, "unit": "MEarth"},
        density={"value": 1326, "unit": "kg/m³"},
        parent_orbit="jupiter_orbit",
        moons=[],
        orbits=[],
    )
    entities += [
        jupiter,
        dict(
            copy.deepcopy(orbit),
            id="jupiter_orbit",
            semi_major_axis={"value": 5.2, "unit": "ASol"},
            eccentricity=0.0489,
        ),
    ]
    return data


class SolarSystem(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def system(self, world=None):
        project = Path(tempfile.mkdtemp(dir=self.tmp))
        shutil.rmtree(project)
        with computed(world):
            sh.services.CartographyService().init_project("earth", project)
            sh.services.SceneService().write_blender(project)
        scene = json.loads((project / "blender" / "scene.json").read_text())
        return scene["systems"][0]

    def planet(self, system, planet_id):
        return next(p for p in system["planets"] if p["id"] == planet_id)

    def test_distances_are_drawn_as_their_square_roots(self):
        system = self.system(with_jupiter())
        unit = scene_service.SYSTEM_UNIT
        for planet_id, a, e in (("earth", 1.0, 0.0167), ("jupiter", 5.2, 0.0489)):
            with self.subTest(planet=planet_id):
                orbit = self.planet(system, planet_id)["orbit"]
                half = len(orbit) // 2
                self.assertAlmostEqual(math.hypot(*orbit[0]), unit * math.sqrt(a * (1 - e)), places=4)
                self.assertAlmostEqual(math.hypot(*orbit[half]), unit * math.sqrt(a * (1 + e)), places=4)

    def test_one_size_factor_and_no_planet_reaches_a_neighbouring_orbit(self):
        system = self.system(with_jupiter())
        earth, jupiter = self.planet(system, "earth"), self.planet(system, "jupiter")
        with computed(with_jupiter()):
            true_ratio = sh.god.summons("jupiter").radius / sh.god.summons("earth").radius
        self.assertAlmostEqual(jupiter["radius"] / earth["radius"], true_ratio, places=6)
        unit = scene_service.SYSTEM_UNIT
        gap = unit * (math.sqrt(5.2) - 1.0)
        self.assertLessEqual(earth["radius"] + jupiter["radius"], gap)
        self.assertAlmostEqual(jupiter["radius"], scene_service.SIZE_SHARE * gap, places=6)
        self.assertLess(system["star"]["radius"], math.hypot(*earth["orbit"][0]))

    def test_the_loop_is_three_orbits_of_the_innermost_planet(self):
        system = self.system(with_jupiter())
        earth = self.planet(system, "earth")["poses"]
        with computed():
            year = sh.god.summons("solar_stable_habitable_orbit").orbital_period
        self.assertAlmostEqual(system["seconds_per_frame"] * system["frames"], 3 * year)
        third = system["frames"] // 3
        for a, b in zip(earth[0], earth[third]):
            self.assertAlmostEqual(a, b, places=6)
        self.assertGreater(math.dist(earth[0], earth[third // 2]), 5.0)

    def test_the_planets_do_not_start_in_a_line(self):
        system = self.system(with_jupiter())
        earth = self.planet(system, "earth")["poses"][0]
        jupiter = self.planet(system, "jupiter")["poses"][0]
        cosine = sum(a * b for a, b in zip(earth, jupiter)) / (math.hypot(*earth) * math.hypot(*jupiter))
        self.assertLess(cosine, 0.5)

    def test_belts_need_a_gas_giant(self):
        self.assertEqual(self.system()["belts"], [])
        system = self.system(with_jupiter())
        with computed(with_jupiter()):
            asteroid = sh.god.summons("sol").asteroid_belt
        unit, au = scene_service.SYSTEM_UNIT, 1.495978707e11
        self.assertEqual(len(system["belts"]), 2)
        self.assertAlmostEqual(system["belts"][0][0], unit * math.sqrt(asteroid[0] / au))
        self.assertTrue(self.planet(system, "jupiter")["giant"])
        self.assertFalse(self.planet(system, "earth")["giant"])

    def test_every_star_gets_its_own_scene(self):
        data = seed_world()
        star = next(e for e in data["world"]["entities"] if e["type"] == "Star")
        data["world"]["entities"].append(dict(copy.deepcopy(star), id="b", name="B", planets=[], orbits=[]))
        with computed(data):
            sh.services.CartographyService().init_project("earth", self.tmp / "m")
            sh.services.SceneService().write_blender(self.tmp / "m")
        scene = json.loads((self.tmp / "m" / "blender" / "scene.json").read_text())
        self.assertEqual([s["scene"] for s in scene["systems"]], ["solar system Sol", "solar system B"])
        lonely = scene["systems"][1]
        self.assertEqual((lonely["planets"], lonely["frames"], lonely["loop"]), ([], 1, "still"))
        self.assertIn("animation", scene)


def unwrapped(longitudes):
    out = [longitudes[0]]
    for lon in longitudes[1:]:
        out.append(out[-1] + (lon - out[-1] + 180) % 360 - 180)
    return out


class GroundTrack(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def track(self, world=None):
        with computed(world):
            planet = sh.god.summons("earth")
            moon = sh.god.summons("earth_moon_1")
            scene = sh.services.SceneService()
            track = scene.ground_track(moon, planet, scene.tilt(planet))
            orbit = sh.god.summons(moon.parent_orbit)
            facts = {
                "tilt": planet.axial_tilt or 0.0,
                "inclination": orbit.inclination,
                "turns": orbit.orbital_period / planet.rotation_period,
            }
        return [(math.degrees(a), math.degrees(b)) for a, b in track], facts

    def test_an_equatorial_moon_of_an_upright_planet_stays_on_the_equator(self):
        track, _ = self.track(
            seed_world(Planet={"axial_tilt": 0.0}, Orbit={"inclination": 0.0})
        )
        self.assertLess(max(abs(lat) for lat, _ in track), 1e-9)

    def test_it_reaches_tilt_plus_inclination_and_no_further(self):
        track, facts = self.track()
        limit = math.degrees(facts["tilt"] + facts["inclination"])
        self.assertAlmostEqual(max(abs(lat) for lat, _ in track), limit, delta=0.05)
        self.assertLessEqual(max(abs(lat) for lat, _ in track), limit + 1e-9)

    def test_a_prograde_moon_drifts_west_by_all_but_one_turn(self):
        track, facts = self.track()
        lon = unwrapped([lon for _, lon in track])
        self.assertAlmostEqual(
            lon[-1] - lon[0], -360 * (facts["turns"] - 1), delta=1e-6
        )
        self.assertLessEqual(max(abs(b - a) for a, b in zip(lon, lon[1:])), 1.0)

    def test_interpolating_the_moon_between_solves_costs_under_0_002_degrees(self):
        with computed():
            planet = sh.god.summons("earth")
            moon = sh.god.summons("earth_moon_1")
            scene = sh.services.SceneService()
            tilt = scene.tilt(planet)
            track = scene.ground_track(moon, planet, tilt)
            period, _ = scene._loop(planet, [moon])
            times = [period * k / (len(track) - 1) for k in range(0, len(track), 7)]
            exact = [
                [
                    math.radians(a)
                    for a in lat_lon(
                        body_frame(
                            scene._planet_rotation(planet, tilt, t),
                            scene._moon_pose(moon, planet, t)[0],
                        )
                    )
                ]
                for t in times
            ]
        for (lat, lon), (a, b) in zip(track[::7], exact):
            self.assertLess(math.degrees(abs(lat - a)), 0.002)
            self.assertLess(
                math.degrees(abs((lon - b + math.pi) % (2 * math.pi) - math.pi)), 0.002
            )

    def test_it_starts_where_the_scene_puts_the_moon(self):
        with tempfile.TemporaryDirectory() as tmp, computed():
            sh.services.CartographyService().init_project("earth", Path(tmp) / "m")
            sh.services.SceneService().write_blender(Path(tmp) / "m")
            scene = json.loads((Path(tmp) / "m" / "blender" / "scene.json").read_text())
        earth, moon = scene["bodies"]
        start = lat_lon(body_frame(earth["rotation"], moon["location"]))
        track, _ = self.track()
        self.assertAlmostEqual(track[0][0], start[0], places=9)
        self.assertAlmostEqual(track[0][1], start[1], places=9)


def cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


class Observer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(contextlib.redirect_stderr(io.StringIO()))
        tmp = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        with computed():
            sh.services.CartographyService().init_project("earth", tmp / "m")
            sh.services.SceneService().write_blender(tmp / "m")
            earth, moon = sh.god.summons("earth"), sh.god.summons("earth_moon_1")
            cls.facts = {
                "R": earth.radius,
                "moon_radius": moon.radius,
                "day": earth.rotation_period,
                "month": sh.god.summons(moon.parent_orbit).orbital_period,
                "height": earth.height_observer,
                "moon_height": moon.height_observer,
            }
            scene = sh.services.SceneService()
            cls.altitudes = [
                math.degrees(
                    math.asin(
                        sum(
                            a * b
                            for a, b in zip(
                                [
                                    row[0]
                                    for row in scene._planet_rotation(
                                        earth, earth.axial_tilt, t
                                    )
                                ],
                                scene._starlight(earth, earth.habitability_star(), t)[
                                    0
                                ],
                            )
                        )
                    )
                )
                for t in [cls.facts["day"] * k / 720 for k in range(0, 721, 30)]
            ]
        cls.scene = json.loads((tmp / "m" / "blender" / "scene.json").read_text())
        cls.earth, cls.moon = cls.scene["observers"]

    def test_the_camera_looks_level_at_its_azimuth(self):
        rotation = self.earth["camera"]["rotation"]
        view = [-rotation[i][2] for i in range(3)]
        up = [rotation[i][1] for i in range(3)]
        for got, want in zip(view, (1.0, 0.0, 0.0)):
            self.assertAlmostEqual(got, want, places=12)
        self.assertEqual(up, [0.0, 0.0, 1.0])

    def test_the_sun_stands_where_the_turning_planet_puts_it(self):
        keyed = [
            math.degrees(math.asin(self.earth["keys"][k]["star"]["direction"][2]))
            for k in range(0, 721, 30)
        ]
        for got, want in zip(keyed, self.altitudes):
            self.assertAlmostEqual(got, want, places=9)

    def test_the_sun_rises_a_quarter_turn_before_it_is_overhead(self):
        z = [key["star"]["direction"][2] for key in self.earth["keys"]]
        self.assertAlmostEqual(z[0], 1.0, places=6)
        rise = next(k for k in range(1, len(z)) if z[k - 1] < 0 <= z[k])
        self.assertAlmostEqual(rise / (len(z) - 1), 0.75, delta=0.01)
        self.assertAlmostEqual(
            self.earth["keys"][rise]["sky"][1], math.pi / 2, delta=0.02
        )

    def test_frame_zero_shows_the_moon_where_the_orbit_scene_has_it(self):
        earth, moon = self.scene["bodies"]
        rotation = earth["rotation"]
        axes = [[rotation[i][c] for i in range(3)] for c in (1, 2, 0)]
        stand = 1 + self.facts["height"] / self.facts["R"]
        relative = [m - stand * u for m, u in zip(moon["location"], axes[2])]
        want = [
            self.earth["scale"] * sum(a * b for a, b in zip(axis, relative))
            for axis in axes
        ]
        got = self.earth["keys"][0]["bodies"]["earth_moon_1"]["location"]
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, places=9)

    def test_a_moons_day_is_its_month_and_it_stands_on_its_own_ground(self):
        self.assertAlmostEqual(
            self.moon["seconds_per_frame"] * self.moon["frames"], self.facts["month"]
        )
        self.assertAlmostEqual(self.moon["ground"]["level"], -self.facts["moon_height"])
        self.assertEqual(list(self.moon["keys"][0]["bodies"]), ["earth"])

    def test_the_sky_shrinks_so_its_farthest_body_sits_at_the_sky_distance(self):
        for observer in (self.earth, self.moon):
            reach = max(
                math.hypot(*pose["location"])
                for key in observer["keys"]
                for pose in key["bodies"].values()
            )
            self.assertAlmostEqual(reach, scene_service.SKY_DISTANCE, places=6)
            self.assertGreater(observer["star_disc"]["distance"], reach)

    def test_the_ground_reaches_past_the_horizon(self):
        R, h = self.facts["R"], self.facts["height"]
        horizon = math.sqrt(2 * R * h + h * h)
        self.assertAlmostEqual(
            self.earth["ground"]["radius"], scene_service.GROUND_REACH * horizon
        )
        self.assertEqual(self.earth["ground"]["uv"], [0.5, 0.5])

    def test_the_star_disc_delivers_the_stars_irradiance(self):
        disc = self.earth["star_disc"]
        half = math.atan(disc["radius"] / disc["distance"])
        self.assertAlmostEqual(2 * half, self.scene["star"]["angle"], places=12)
        solid = 2 * math.pi * (1 - math.cos(half))
        self.assertAlmostEqual(
            disc["radiance"] * solid / self.scene["star"]["irradiance"], 1.0, places=9
        )

    def test_earth_has_earths_air_and_the_moon_none(self):
        sky = self.earth["air"]["sky"]
        self.assertAlmostEqual(sky["air_density"], 1.0, delta=0.02)
        self.assertAlmostEqual(
            sky["strength"],
            self.scene["star"]["irradiance"] / scene_service.SKY_SUN_IRRADIANCE,
        )
        self.assertIsNone(self.moon["air"])
        self.assertEqual(self.moon["keys"][500]["ground_light"], [1.0, 1.0, 1.0])

    def test_the_horizon_is_seen_through_kasten_and_youngs_38_airs(self):
        view = self.earth["air"]["view"]
        (horizon_sin, horizon), (zenith_sin, zenith) = view[0], view[-1]
        self.assertEqual((horizon_sin, zenith_sin), (0.0, 1.0))
        # Kasten & Young at h = 0 and h = 90 (where X is 0.99971, not 1).
        ratio = (1 + 0.50572 * 96.07995**-1.6364) / (0.50572 * 6.07995**-1.6364)
        for h, z in zip(horizon, zenith):
            self.assertAlmostEqual(math.log(h) / math.log(z), ratio, places=9)
        self.assertTrue(zenith[0] > zenith[1] > zenith[2], "blue is lost first")

    def test_the_ground_is_lit_through_the_air_towards_the_sun(self):
        zenith = self.earth["air"]["view"][-1][1]
        for got, want in zip(self.earth["keys"][0]["ground_light"], zenith):
            self.assertAlmostEqual(got, want, places=6)
        z = [key["star"]["direction"][2] for key in self.earth["keys"]]
        rise = next(k for k in range(1, len(z)) if z[k - 1] < 0 <= z[k])
        red, green, blue = self.earth["keys"][rise]["ground_light"]
        self.assertTrue(red > green > blue, "a reddened sunrise")
        self.assertLess(blue, 0.01)


class ObserverHeight(unittest.TestCase):
    def test_a_moon_without_its_own_stands_as_tall_as_on_its_planet(self):
        quiet_logging(self)
        with (
            tempfile.TemporaryDirectory() as tmp,
            computed(seed_world(Moon={"height_observer": None})),
        ):
            sh.services.CartographyService().init_project("earth", Path(tmp) / "m")
            sh.services.SceneService().write_blender(Path(tmp) / "m")
            R, h = (
                sh.god.summons("earth").radius,
                sh.god.summons("earth").height_observer,
            )
            moon = json.loads((Path(tmp) / "m" / "blender" / "scene.json").read_text())[
                "observers"
            ][1]
        self.assertAlmostEqual(moon["ground"]["level"], -h)


class Loop(unittest.TestCase):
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
        ]
        self.assertLess((max(areas) - min(areas)) / min(areas), 1e-4)

    def test_the_planet_sweeps_equal_areas_around_its_star(self):
        star = self.animation["star"]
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
            x_before = [row[0] for row in before["rotation"]]
            x_after = [row[0] for row in after["rotation"]]
            turn = math.atan2(
                sum(p * c for p, c in zip(pole, cross(x_before, x_after))),
                sum(a * b for a, b in zip(x_before, x_after)),
            )
            self.assertAlmostEqual(turn, math.remainder(step, 2 * math.pi), places=9)
            self.assertEqual([row[2] for row in after["rotation"]], pole)
