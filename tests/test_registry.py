"""The `god` registry, and the scoping that lets two worlds exist at once.

Entities never hold references to each other -- they hold id strings and
resolve them on demand -- so the registry is the reactive graph the whole
model rests on, and `scope()` is what makes that graph safe to compute
twice concurrently.
"""

import concurrent.futures
import unittest

import shamash as sh
from tests.worlds import computed, quiet_logging, seed_world


class Registry(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_creates_assigns_an_id_when_one_is_missing(self):
        with sh.god.scope():
            orbit = sh.models.Orbit(
                semi_major_axis=1.0,
                eccentricity=0.0,
                inclination=0.0,
                longitude_of_periapsis=0.0,
                parent_celestial_object="x",
            )
            self.assertFalse(orbit._id)
            assigned = sh.god.creates(orbit)
            self.assertTrue(assigned)
            self.assertIs(sh.god.summons(assigned), orbit)

    def test_summons_names_the_id_it_could_not_find(self):
        """It used to raise the bare default message -- readable beside a
        traceback, useless as an HTTP 422, where the traceback is exactly
        what the caller does not get.
        """
        with sh.god.scope():
            with self.assertRaises(
                sh.core.exceptions.EntityDoesNotExistError
            ) as caught:
                sh.god.summons("ghost")
        self.assertIn("ghost", str(caught.exception))
        self.assertEqual(caught.exception.details["entity_id"], "ghost")

    def test_summons_companion_returns_none_rather_than_raising(self):
        """A body legitimately may have no atmosphere, so absence is an
        answer here, not an error.
        """
        with computed():
            self.assertIsNotNone(
                sh.god.summons_companion("earth", sh.models.Atmosphere)
            )
            self.assertIsNone(
                sh.god.summons_companion("earth_moon_1", sh.models.Atmosphere)
            )


class Scoping(unittest.TestCase):
    """CLAUDE.md: 'Measured, 20 computes over 8 threads. With scope() the same
    20 return one distinct result per input world and leave the process
    world empty.'

    Without it, two concurrent computes over one dict do not merely merge
    entities -- they raise RuntimeError: dictionary changed size during
    iteration.
    """

    def test_the_process_world_is_untouched_by_a_scope(self):
        self.assertEqual(sh.god.world, {})
        with computed():
            self.assertTrue(sh.god.world)
        self.assertEqual(sh.god.world, {})

    def test_concurrent_computes_are_isolated(self):
        def temperature_of(mass):
            world = seed_world(Star={"mass": {"value": mass, "unit": "MSol"}})
            with computed(world):
                return round(sh.god.summons("sol").temperature, 6)

        masses = [0.5 + step * 0.1 for step in range(20)]
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            results = list(pool.map(temperature_of, masses))

        self.assertEqual(len(set(results)), len(masses))
        self.assertEqual(sh.god.world, {})
