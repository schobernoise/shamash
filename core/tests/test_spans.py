import dataclasses
import unittest

import shamash as sh
from tests.worlds import computed


def spans(world):
    for entity in world.values():
        for field in dataclasses.fields(entity):
            found = sh.utils.field_span(field, entity)
            if found is not None:
                yield entity, field, found


class Spans(unittest.TestCase):
    def setUp(self):
        scope = computed()
        scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)
        self.world = dict(sh.god.world)

    def test_every_span_is_ordered_scaled_and_inside_the_hard_limits(self):
        for entity, field, (low, high, scale, _) in spans(self.world):
            with self.subTest(entity=entity._id, field=field.name):
                self.assertLess(low, high)
                self.assertIn(scale, ("linear", "log"))
                if scale == "log":
                    self.assertGreater(low, 0)
                minimum, exclusive_minimum, maximum = sh.utils.field_bounds(field)
                if minimum is not None:
                    self.assertGreaterEqual(low, minimum)
                if exclusive_minimum is not None:
                    self.assertGreater(low, exclusive_minimum)
                if maximum is not None:
                    self.assertLessEqual(high, maximum)

    def test_the_seed_world_is_plausible(self):
        checked = 0
        for entity, field, (low, high, _, plausible) in spans(self.world):
            value = getattr(entity, field.name)
            if plausible and value is not None:
                checked += 1
                with self.subTest(entity=entity._id, field=field.name):
                    self.assertLessEqual(low, value)
                    self.assertLessEqual(value, high)
        self.assertGreater(checked, 20)

    def test_an_orbit_is_judged_by_its_parent(self):
        orbits = [e for e in self.world.values() if isinstance(e, sh.models.Orbit)]
        field = next(f for f in dataclasses.fields(sh.models.Orbit) if f.name == "semi_major_axis")
        ranges = {sh.utils.field_span(field, orbit)[:2] for orbit in orbits}
        self.assertEqual(len(ranges), 2)

    def test_a_density_typed_in_g_cm3_as_kg_m3_reads_out_of_range(self):
        field = next(f for f in dataclasses.fields(sh.models.Planet) if f.name == "density")
        low = sh.utils.field_span(field)[0]
        self.assertLess(5.3, low)


if __name__ == "__main__":
    unittest.main()
