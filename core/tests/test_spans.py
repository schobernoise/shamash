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

    def test_every_field_with_choices_holds_one_of_them(self):
        checked = 0
        for entity in self.world.values():
            for field in dataclasses.fields(entity):
                choices = sh.utils.field_choices(field)
                if choices is not None:
                    checked += 1
                    with self.subTest(entity=entity._id, field=field.name):
                        self.assertIn(getattr(entity, field.name), [value for value, _ in choices])
        self.assertGreater(checked, 0)

    def test_every_reference_body_lies_in_its_types_span_to_its_three_figures(self):
        for type_name in ("Planet", "Moon"):
            fields = {f.name: f for f in dataclasses.fields(sh.models.ENTITY_TYPES[type_name])}
            for name, mass, density in sh.utils.reference_bodies(type_name):
                for field, value in (("mass", mass), ("density", density)):
                    low, high, _, _ = sh.utils.field_span(fields[field])
                    shown = float("{:.3g}".format(value))
                    with self.subTest(body=name, field=field):
                        self.assertLessEqual(float("{:.3g}".format(low)), shown)
                        self.assertLessEqual(shown, float("{:.3g}".format(high)))

    def test_earth_among_the_references_is_the_seed_worlds_earth(self):
        _, mass, density = next(body for body in sh.utils.reference_bodies("Planet") if body[0] == "Earth")
        earth = self.world["earth"]
        self.assertAlmostEqual(mass / earth.mass, 1.0, delta=0.005)
        self.assertAlmostEqual(density / earth.density, 1.0, delta=0.005)

    def test_an_orbit_is_judged_by_its_parent(self):
        orbits = [e for e in self.world.values() if isinstance(e, sh.models.Orbit)]
        field = next(f for f in dataclasses.fields(sh.models.Orbit) if f.name == "semi_major_axis")
        ranges = {sh.utils.field_span(field, orbit)[:2] for orbit in orbits}
        self.assertEqual(len(ranges), 2)

    def test_every_computed_span_is_ordered_and_holds_the_seed_world_at_both_ends(self):
        checked = 0
        for entity in self.world.values():
            for name, value, error in entity.iter_computed_properties():
                found = sh.utils.property_span(type(entity), name, entity)
                if found is None or error is not None:
                    continue
                low, high, scale, plausible = found
                checked += 1
                with self.subTest(entity=entity._id, property=name):
                    self.assertLess(low, high)
                    self.assertIn(scale, ("linear", "log"))
                    for end in value if isinstance(value, tuple) else (value,):
                        self.assertLessEqual(low, end)
                        self.assertLessEqual(end, high)
        self.assertGreaterEqual(checked, 11)

    def test_the_water_band_sits_inside_the_temperature_span(self):
        low, high, label = sh.utils.property_band(sh.models.Planet, "surface_temperature")
        span = sh.utils.property_span(sh.models.Planet, "surface_temperature")
        self.assertEqual((low, high), (273.15, 373.15))
        self.assertTrue(span[0] < low < high < span[1])
        self.assertIn("water", label)

    def test_the_luminosity_relation_overshoots_the_brightest_stars(self):
        sol = next(e for e in self.world.values() if isinstance(e, sh.models.Star))
        sol.mass *= 150
        high = sh.utils.property_span(sh.models.Star, "luminosity")[1]
        self.assertGreater(sol.luminosity, high)

    def test_a_density_typed_in_g_cm3_as_kg_m3_reads_out_of_range(self):
        field = next(f for f in dataclasses.fields(sh.models.Planet) if f.name == "density")
        low = sh.utils.field_span(field)[0]
        self.assertLess(5.3, low)


if __name__ == "__main__":
    unittest.main()


class FormSchema(unittest.TestCase):
    def test_the_schema_carries_every_static_span_and_choice_in_export_units(self):
        described = sh.utils.describe_entities()["entities"]
        for type_name, cls in sh.models.ENTITY_TYPES.items():
            entries = {entry["name"]: entry for entry in described[type_name]["fields"]}
            for field in dataclasses.fields(cls):
                if field.name == "_id":
                    continue
                with self.subTest(type=type_name, field=field.name):
                    entry = entries[field.name]
                    choices = sh.utils.decorators.field_choices(field)
                    self.assertEqual(
                        entry["choices"], None if choices is None else [list(c) for c in choices]
                    )
                    if sh.utils.schema._is_contextual(field):
                        self.assertIsNone(entry["span"])
                        continue
                    declared = sh.utils.field_span(field)
                    self.assertEqual(entry["span"] is None, declared is None)
        mass = next(e for e in described["Star"]["fields"] if e["name"] == "mass")
        self.assertAlmostEqual(mass["span"]["low"], 0.075)
        self.assertEqual(mass["span"]["scale"], "log")
        parent = next(e for e in described["Moon"]["fields"] if e["name"] == "parent_planet")
        self.assertEqual(parent["parents"], ["Planet"])

    def test_the_sun_among_the_reference_stars_is_the_seed_worlds_star(self):
        name, mass, temperature, luminosity, main_sequence = sh.utils.references.STARS[0]
        self.assertEqual((name, main_sequence), ("Sun", True))
        with computed():
            sol = sh.god.summons("sol")
            for got, wanted in (
                (sol.mass / sh.utils.units.to_si(1, sh.utils.units.MassUnit.MSOL), mass),
                (sol.temperature, temperature),
                (sol.luminosity / 3.828e26, luminosity),
            ):
                self.assertAlmostEqual(got / wanted, 1, delta=0.005)

    def test_reference_bodies_and_hr_axes_come_in_display_units(self):
        described = sh.utils.describe_entities()["entities"]
        earth = next(r for r in described["Planet"]["references"] if r["name"] == "Earth")
        self.assertAlmostEqual(earth["mass"], 1.0, delta=0.005)
        self.assertEqual(described["Star"]["references"], [])
        axes = sh.utils.schema.main_sequence()["axes"]
        self.assertEqual(axes["temperature"]["low"], 2000)
        self.assertAlmostEqual(axes["luminosity"]["low"], 1.49e-4, delta=1e-6)
