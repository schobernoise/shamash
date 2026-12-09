import unittest

import shamash as sh
from tests.worlds import computed, quiet_logging, seed_world

AU = 1.495978707e11


def giant_world():
    return seed_world(Planet={"mass": {"value": 20.0, "unit": "MEarth"}})


class Belts(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_a_belt_lies_between_the_giants_resonances(self):
        with computed(giant_world()):
            belt = sh.services.CreateService().create("AsteroidBelt", "sol")
            self.assertAlmostEqual(belt.inner_edge / AU, 0.397, places=3)
            self.assertAlmostEqual(belt.outer_edge / AU, 0.630, places=3)

    def test_a_belt_needs_a_gas_giant(self):
        with computed():
            with self.assertRaises(sh.core.exceptions.MissingModelDataError):
                sh.services.CreateService().create("AsteroidBelt", "sol")
            self.assertEqual(sh.god.summons_all_of_type(sh.models.AsteroidBelt), [])

    def test_a_star_has_one_belt(self):
        with computed(giant_world()):
            sh.services.CreateService().create("AsteroidBelt", "sol")
            with self.assertRaises(sh.core.exceptions.EntityAlreadyExistsError):
                sh.services.CreateService().create("AsteroidBelt", "sol")


class Asteroids(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_an_asteroid_inside_the_belt_has_a_mass_and_a_period(self):
        with computed(giant_world()):
            belt = sh.services.CreateService().create("AsteroidBelt", "sol")
            rock = sh.services.CreateService().create(
                "Asteroid", belt._id, {"semi_major_axis": "0.5:ASol", "radius": "10:km"}
            )
            self.assertTrue(rock.in_belt)
            self.assertAlmostEqual(rock.mass, 4 / 3 * 3.141592653589793 * 1e12 * 2000, delta=1e10)
            self.assertAlmostEqual(rock.orbital_period / 3.15576e7, 0.5**1.5, places=2)

    def test_an_asteroid_outside_the_belt_is_refused_on_create_and_set(self):
        with computed(giant_world()):
            belt = sh.services.CreateService().create("AsteroidBelt", "sol")
            with self.assertRaises(sh.core.exceptions.ValueOutOfRangeError):
                sh.services.CreateService().create(
                    "Asteroid", belt._id, {"semi_major_axis": "1.5:ASol"}
                )
            rock = sh.services.CreateService().create(
                "Asteroid", belt._id, {"semi_major_axis": "0.5:ASol"}
            )
            with self.assertRaises(sh.core.exceptions.ValueOutOfRangeError):
                sh.services.EditService().set_fields(rock._id, {"semi_major_axis": "1.5:ASol"})
            self.assertAlmostEqual(rock.semi_major_axis / AU, 0.5)


class Comets(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_a_comet_defaults_to_halleys_orbit(self):
        with computed():
            comet = sh.services.CreateService().create("Comet", "sol")
            self.assertAlmostEqual(comet.semi_major_axis / AU, 0.586 / 0.033, delta=0.05)
            self.assertAlmostEqual(comet.orbital_period / 3.15576e7, 74.9, delta=0.2)

    def test_a_comet_returns_every_period_after_its_perihelion(self):
        with computed():
            comet = sh.services.CreateService().create("Comet", "sol")
            period = comet.orbital_period
            returns = comet.returns(0.5 * period, 3.5 * period)
            self.assertEqual(len(returns), 3)
            for k, moment in enumerate(returns, start=1):
                self.assertAlmostEqual(moment / period, k)

    def test_a_comet_is_no_parent_of_a_moon(self):
        with computed():
            comet = sh.services.CreateService().create("Comet", "sol")
            with self.assertRaises(Exception):
                sh.services.CreateService().create("Moon", comet._id)


if __name__ == "__main__":
    unittest.main()
