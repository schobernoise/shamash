"""The reference values CLAUDE.md calls regression baselines.

Every number here is quoted from prose in CLAUDE.md or a model docstring
that presents it as the thing a change must not break. The tolerances are
tight on purpose: these are deterministic functions of the seed world, and
the failures they guard against -- a unit dropped somewhere in a chain --
produce numbers that are wrong by orders of magnitude but still plausible
in isolation. A loose tolerance would wave exactly those through.
"""

import unittest

from naturedynamics.utils import units as u

import shamash as sh
from tests.worlds import computed, seed_entry, seed_world


class StarReferenceValues(unittest.TestCase):
    """CLAUDE.md: 'Sol must land at 1.000 RSol / 5770.8 K / 1408 kg/m3 /
    class G2.9 / #FFF1EA / absolute magnitude 4.83; that is the regression
    test.'

    It guards the Artexian mass-radius relation being fed solar masses
    rather than kilograms. Handing it kilograms made the sub-solar branch
    unreachable and returned a dimensionless ratio as metres: radius
    1.9e17 m, temperature 0.35 K, a black star, and star_class *raising* --
    which the exporter swallows, so the star quietly lost its class.
    """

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
        """CLAUDE.md records these as the model being simplified, not broken:
        0.5 MSol gives 4152 K against a real ~3800, 2.0 MSol gives 8686
        against ~9000. Pinned so a change to the relation is a decision
        rather than a surprise.
        """
        for mass, expected in ((0.5, 4152), (2.0, 8686)):
            with self.subTest(mass=mass):
                world = seed_world(Star={"mass": {"value": mass, "unit": "MSol"}})
                with computed(world):
                    self.assertAlmostEqual(
                        sh.god.summons("sol").temperature, expected, delta=1
                    )


class EarthReferenceValues(unittest.TestCase):
    """The dynamo, the colours and the climate, all for the seed world's Earth.

    CLAUDE.md: 'Validated against the solar system before it was written;
    treat these as the regression baseline.'
    """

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
            # greenhouse_effect is an emissivity, not a warming factor: 0.615
            # gives 289 K modeled against a real 288, where 1.0 would be a
            # bare 256 K blackbody.
            self.assertAlmostEqual(
                sh.god.summons("earth").surface_temperature[0], 289.3, delta=0.1
            )

    def test_flux_pairs_run_perihelion_first(self):
        """CLAUDE.md: index 0 is consistently the closest/brightest/hottest
        end. Everything downstream maps over these element-wise, so a
        reversed pair is wrong everywhere and obvious nowhere.
        """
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
    """Tropics and polar circles, the two latitudes a map template draws."""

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
    """CLAUDE.md: 'Perturbations must stay *graded* ... If a change makes the
    response binary again, the falloff or the floor is broken.'

    That is what FACTOR_FLOOR and the weighted geometric mean exist for.
    Linear falloffs put Mars and a slightly-cool Earth both at exactly 0;
    Gaussian decay only moved the problem, since exp() underflows for a body
    as far out as Titan.
    """

    def test_seed_world(self):
        with computed():
            self.assertAlmostEqual(sh.god.summons("earth").habitability, 1.0, places=3)
            moon = sh.god.summons("earth_moon_1")
            self.assertAlmostEqual(moon.habitability, 0.0, places=6)
            self.assertEqual(moon.habitability_limiting_factor, "atmosphere_present")

    def test_a_hostile_world_still_scores_above_zero(self):
        """This is the test FACTOR_FLOOR exists for, and the graded-oxygen
        one below does not reach it: those factors never get near the floor.

        Drive a factor hard against its limit and the clamp is the only
        thing between a hostile world and an impossible one. Without it a
        cold orbit scores exactly 0.000000 -- and so does a 90 atm
        atmosphere, and so did Mars and a slightly-cool Earth, which is the
        collapse the floor was introduced to stop.
        """
        cases = (
            (
                "a cold orbit",
                {"Orbit": {"semi_major_axis": {"value": 3.0, "unit": "ASol"}}},
                0.251189,
            ),
            (
                "a crushing atmosphere",
                {"Atmosphere": {"atmospheric_pressure": {"value": 90, "unit": "atm"}}},
                0.630957,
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
    """CLAUDE.md's 'Behaviour to keep' for sky_color.

    A colour that stops moving with its inputs is the failure mode here --
    the chain is long enough (blackbody -> Rayleigh -> CIE -> sRGB -> von
    Kries) that a broken stage still returns a plausible hex.
    """

    def test_sky_responds_to_star_and_pressure(self):
        cases = (
            ("0.3 MSol", {"Star": {"mass": {"value": 0.3, "unit": "MSol"}}}, "#4D8FC0"),
            ("2.5 MSol", {"Star": {"mass": {"value": 2.5, "unit": "MSol"}}}, "#9388C5"),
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
