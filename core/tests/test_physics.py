import unittest

from naturedynamics.utils import units as u

import shamash as sh
from tests.worlds import computed, seed_entry, seed_world


class StarReferenceValues(unittest.TestCase):
    def test_sol(self):
        with computed():
            sol = sh.god.summons("sol")
            checks = {
                "radius (RSol)": (u.from_si(sol.radius, u.LengthUnit.RSOL), 1.0, 4),
                "temperature (K)": (sol.temperature, 5770.8, 1),
                "density (kg/m3)": (sol.density, 1408.0, 0),
                "magnitude": (sol.magnitude, 4.83, 2),
                "luminosity (LSol)": (sol.luminosity / 3.828e26, 1.0, 4),
            }
            for name, (actual, expected, places) in checks.items():
                with self.subTest(value=name):
                    self.assertAlmostEqual(actual, expected, places=places)
            self.assertEqual(sol.star_color[1], "#FFF1EA")
            self.assertEqual(sol.star_class[0].value, "G")
            self.assertAlmostEqual(sol.star_class[1], 2.9, places=1)

    def test_relation_loosens_at_the_ends_of_the_main_sequence(self):
        for mass, expected in ((0.5, 4044), (2.0, 8980)):
            with self.subTest(mass=mass):
                world = seed_world(Star={"mass": {"value": mass, "unit": "MSol"}})
                with computed(world):
                    self.assertAlmostEqual(
                        sh.god.summons("sol").temperature, expected, delta=1
                    )


class EarthReferenceValues(unittest.TestCase):
    def test_dynamo(self):
        with computed():
            earth, mag = sh.god.summons("earth"), sh.god.summons("earth_magnetosphere")
            checks = {
                "core radius (km)": (earth.core_radius / 1000, 3490.1, 0.1),
                "mantle density": (earth.mantle_density, 4454, 1),
                "magnetic moment": (earth.magnetic_moment / 1e22, 7.483, 0.001),
                "surface field (uT)": (
                    earth.surface_magnetic_field_equatorial * 1e6,
                    28.94,
                    0.01,
                ),
                "magnetopause (REarth)": (
                    u.from_si(mag.magnetopause_standoff, u.LengthUnit.REARTH),
                    9.518,
                    0.001,
                ),
                "bow shock (REarth)": (
                    u.from_si(mag.bow_shock_distance, u.LengthUnit.REARTH),
                    12.374,
                    0.001,
                ),
            }
            for name, (actual, expected, delta) in checks.items():
                with self.subTest(value=name):
                    self.assertAlmostEqual(actual, expected, delta=delta)
            self.assertTrue(mag.shielded)

    def test_colours_and_climate(self):
        with computed():
            self.assertEqual(
                sh.god.summons("earth_biosphere").plant_color[1], "#B3F49A"
            )
            self.assertEqual(sh.god.summons("earth_atmosphere").sky_color[1], "#788CC4")
            self.assertAlmostEqual(
                sh.god.summons("earth_biosphere").photon_availability, 1.0455, places=3
            )
            self.assertAlmostEqual(
                sh.god.summons("earth").surface_temperature[0], 289.3, delta=0.1
            )

    def test_the_moon_from_earth_and_its_eclipses(self):
        with computed():
            moon = sh.god.summons("earth_moon_1")
            self.assertAlmostEqual(moon.apparent_size(), 2 * 1737.4e3 / 384_400e3, delta=1e-5)
            self.assertEqual(moon.eclipses_possible(), sh.utils.enums.EclipsesPossible.YES)

    def test_a_moon_twice_the_suns_size_hides_it_only_partly(self):
        with computed(seed_world(Moon={"density": {"value": 3344 / 8, "unit": "kg/m³"}})):
            moon, sun = sh.god.summons("earth_moon_1"), sh.god.summons("sol")
            self.assertGreater(moon.apparent_size() / max(sun.apparent_size("earth")), 1.1)
            self.assertEqual(moon.eclipses_possible(), sh.utils.enums.EclipsesPossible.PARTLY)

    def test_a_total_eclipse_at_one_end_of_the_orbit_counts(self):
        with computed(seed_world(Moon={"density": {"value": 2307, "unit": "kg/m³"}})):
            moon, sun = sh.god.summons("earth_moon_1"), sh.god.summons("sol")
            ratios = sorted(moon.apparent_size() / size for size in sun.apparent_size("earth"))
            self.assertLess(ratios[0], 1.1)
            self.assertGreater(ratios[1], 1.1)
            self.assertEqual(moon.eclipses_possible(), sh.utils.enums.EclipsesPossible.YES)

    def test_tectonics(self):
        with computed():
            t = sh.god.summons("earth_tectonics")
            checks = {
                "mantle depth (km)": (t.mantle_depth / 1000, 2881, 1),
                "temperature contrast (K)": (t.mantle_temperature_contrast, 1292, 1),
                "Rayleigh number": (t.rayleigh_number / 1e7, 4.052, 0.001),
                "heat flux (mW/m2)": (t.surface_heat_flux * 1000, 59.7, 0.1),
                "plate speed (mm/yr)": (
                    u.convert(t.plate_speed, u.VelocityUnit.M_S, u.VelocityUnit.MM_YR),
                    49.3,
                    0.1,
                ),
            }
            for name, (actual, expected, delta) in checks.items():
                with self.subTest(value=name):
                    self.assertAlmostEqual(actual, expected, delta=delta)
            self.assertEqual(t.convection_degree, 5)
            self.assertEqual(t.tectonic_regime, "mobile lid")

    def test_a_dry_or_small_planet_has_a_stagnant_lid(self):
        for label, data in (
            ("dry, like Venus", seed_world(Tectonics={"yield_stress": 4e8})),
            (
                "small, like Mars",
                seed_world(
                    Planet={
                        "mass": {"value": 0.107, "unit": "MEarth"},
                        "density": {"value": 3933, "unit": "kg/m³"},
                    }
                ),
            ),
        ):
            with self.subTest(planet=label), computed(data):
                self.assertEqual(
                    sh.god.summons("earth_tectonics").tectonic_regime, "stagnant lid"
                )

    def test_flux_pairs_run_perihelion_first(self):
        with computed():
            earth = sh.god.summons("earth")
            self.assertGreater(
                earth.main_star_apparent_brightness[0],
                earth.main_star_apparent_brightness[1],
            )
            self.assertGreater(
                earth.surface_temperature[0], earth.surface_temperature[1]
            )


class AxialTilt(unittest.TestCase):
    def latitudes(self, tilt_deg):
        tilt = None if tilt_deg is None else {"value": tilt_deg, "unit": "deg"}
        with computed(seed_world(Planet={"axial_tilt": tilt})):
            earth = sh.god.summons("earth")
            return (
                u.from_si(earth.tropic_latitude, u.AngleUnit.DEG),
                u.from_si(earth.polar_circle_latitude, u.AngleUnit.DEG),
            )

    def test_tilt_folds_past_ninety_degrees(self):
        cases = {
            "Earth": (23.44, 23.44),
            "Uranus": (97.77, 82.23),
            "Venus": (177.36, 2.64),
        }
        for body, (tilt, tropic) in cases.items():
            with self.subTest(body=body):
                actual_tropic, polar = self.latitudes(tilt)
                self.assertAlmostEqual(actual_tropic, tropic, places=9)
                self.assertAlmostEqual(polar, 90 - tropic, places=9)

    def test_no_tilt_is_a_valid_world_without_tropics(self):
        with self.assertRaisesRegex(
            sh.core.exceptions.MissingModelDataError, "axial_tilt"
        ):
            self.latitudes(None)
        with computed(seed_world(Planet={"axial_tilt": None})) as loader:
            (earth,) = [
                e for e in loader.to_dict()["world"]["entities"] if e["id"] == "earth"
            ]
        self.assertIsNone(earth["axial_tilt"])
        self.assertNotIn("tropic_latitude", earth)


class Habitability(unittest.TestCase):
    def test_seed_world(self):
        with computed():
            self.assertAlmostEqual(sh.god.summons("earth").habitability, 1.0, places=3)
            moon = sh.god.summons("earth_moon_1")
            self.assertAlmostEqual(moon.habitability, 0.0, places=6)
            self.assertEqual(moon.habitability_limiting_factor, "atmosphere_present")

    def test_a_hostile_world_still_scores_above_zero(self):
        cases = (
            (
                "a cold orbit",
                {"Orbit": {"semi_major_axis": {"value": 3.0, "unit": "ASol"}}},
                0.251189,
            ),
            (
                "a crushing atmosphere",
                {"Atmosphere": {"atmospheric_pressure": {"value": 90, "unit": "atm"}}},
                0.316228,
            ),
        )
        for label, edits, expected in cases:
            with self.subTest(case=label):
                with computed(seed_world(**edits)):
                    score = sh.god.summons("earth").habitability
                    self.assertGreater(score, 0.0)
                    self.assertAlmostEqual(score, expected, places=5)

    def test_response_stays_graded(self):
        for oxygen, expected in ((30, 0.962), (35, 0.855)):
            with self.subTest(o_2=oxygen):
                composition = dict(
                    seed_entry("Atmosphere")["atm_composition"], o_2=oxygen
                )
                world = seed_world(Atmosphere={"atm_composition": composition})
                with computed(world):
                    self.assertAlmostEqual(
                        sh.god.summons("earth").habitability, expected, places=3
                    )


class ColourChainResponds(unittest.TestCase):
    def test_sky_responds_to_star_and_pressure(self):
        cases = (
            ("0.3 MSol", {"Star": {"mass": {"value": 0.3, "unit": "MSol"}}}, "#4B8FC0"),
            ("2.5 MSol", {"Star": {"mass": {"value": 2.5, "unit": "MSol"}}}, "#9488C6"),
            (
                "10 atm",
                {"Atmosphere": {"atmospheric_pressure": {"value": 10, "unit": "atm"}}},
                "#C3D3EE",
            ),
            (
                "90 atm",
                {"Atmosphere": {"atmospheric_pressure": {"value": 90, "unit": "atm"}}},
                "#FFF9F5",
            ),
        )
        for label, edits, expected in cases:
            with self.subTest(case=label):
                with computed(seed_world(**edits)):
                    self.assertEqual(
                        sh.god.summons("earth_atmosphere").sky_color[1], expected
                    )


def with_planets(*planets) -> dict:
    data = seed_world()
    for name, semi_major_axis_au, eccentricity, mass_earths in planets:
        planet, orbit = seed_entry("Planet"), seed_entry("Orbit")
        for key in ("moons", "orbits"):
            planet.pop(key)
        planet.update(
            id=name,
            mass={"value": mass_earths, "unit": "MEarth"},
            parent_orbit=name + "_orbit",
        )
        orbit.update(
            id=name + "_orbit",
            semi_major_axis={"value": semi_major_axis_au, "unit": "ASol"},
            eccentricity=eccentricity,
        )
        data["world"]["entities"] += [planet, orbit]
    return data


def in_au(pair) -> tuple:
    return tuple(u.from_si(d, u.LengthUnit.ASOL) for d in pair)


class AstronomyPorts(unittest.TestCase):
    def test_sol_frost_line_and_months(self):
        with computed():
            self.assertAlmostEqual(
                u.from_si(sh.god.summons("sol").frost_line, u.LengthUnit.ASOL),
                2.7,
                places=3,
            )
            self.assertAlmostEqual(
                sh.god.summons("earth_moon_1").months_per_year, 12.305, places=3
            )
            self.assertEqual(sh.god.summons("earth").habitable_zone_orbit, (True, True))
            self.assertEqual(
                sh.god.summons("earth_moon_1").habitable_zone_orbit, (True, True)
            )

    def test_sol_belts_from_jupiter_and_neptune(self):
        jupiter, neptune = ("jupiter", 5.2026, 0.0489, 317.8), (
            "neptune",
            30.07,
            0.0086,
            17.15,
        )
        with computed(with_planets(neptune, jupiter)):
            sol = sh.god.summons("sol")
            for got, expected in zip(in_au(sol.asteroid_belt), (2.065, 3.277)):
                self.assertAlmostEqual(got, expected, places=3)
            for got, expected in zip(in_au(sol.kuiper_belt), (39.403, 47.733)):
                self.assertAlmostEqual(got, expected, places=3)

    def test_ten_earth_masses_make_a_gas_giant(self):
        with computed(with_planets(("super_earth", 5.2, 0.0, 9.99))):
            for name in ("asteroid_belt", "kuiper_belt"):
                with (
                    self.subTest(belt=name),
                    self.assertRaises(sh.core.exceptions.MissingModelDataError),
                ):
                    getattr(sh.god.summons("sol"), name)
        with computed(with_planets(("giant", 5.2, 0.0, 10.0))):
            self.assertAlmostEqual(
                in_au(sh.god.summons("sol").asteroid_belt)[0], 2.064, places=3
            )

    def test_an_eccentric_orbit_leaves_the_zone_at_one_end(self):
        with computed(with_planets(("eccentric", 1.0, 0.35, 1.0))):
            self.assertEqual(
                sh.god.summons("eccentric").habitable_zone_orbit, (False, True)
            )


class AuroralOvals(unittest.TestCase):
    def test_earth(self):
        with computed():
            magnetosphere = sh.god.summons("earth_magnetosphere")
            equatorward, poleward = (
                u.from_si(edge, u.AngleUnit.DEG) for edge in magnetosphere.auroral_oval
            )
            self.assertAlmostEqual(poleward, 71.09, places=2)
            self.assertAlmostEqual(poleward - equatorward, 5.0, places=9)
            for pole, expected in (
                (magnetosphere.north_magnetic_pole, (80.59, -72.68)),
                (magnetosphere.south_magnetic_pole, (-80.59, 107.32)),
            ):
                for got, wanted in zip(pole, expected):
                    self.assertAlmostEqual(u.from_si(got, u.AngleUnit.DEG), wanted)

    def test_no_offset_puts_the_poles_on_the_spin_axis(self):
        world = seed_world(Magnetosphere={"magnetic_pole_offset": 0.0})
        with computed(world):
            magnetosphere = sh.god.summons("earth_magnetosphere")
            self.assertAlmostEqual(
                u.from_si(magnetosphere.north_magnetic_pole[0], u.AngleUnit.DEG), 90
            )
            self.assertAlmostEqual(
                u.from_si(magnetosphere.south_magnetic_pole[0], u.AngleUnit.DEG), -90
            )

    def test_an_unshielded_body_has_no_oval(self):
        with computed(seed_world(Planet={"core_liquid_fraction": 0.0})):
            magnetosphere = sh.god.summons("earth_magnetosphere")
            self.assertFalse(magnetosphere.shielded)
            self.assertIsNone(magnetosphere.auroral_oval)
