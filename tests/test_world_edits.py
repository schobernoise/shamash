import difflib
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

import shamash as sh
from shamash.services.world.file import _scalar
from tests.worlds import quiet_logging, scripted

SEED_TEXT = sh.services.BaseService.default_world_path().read_text(encoding="utf-8")
WRAPPED = SEED_TEXT.replace(
    "      description: Our Sun.\n",
    "      description: Our Sun, the star this whole seed world\n        hangs off, wrapped by hand.\n",
)


class Edits(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "world.yml"
        self.path.write_text(WRAPPED, encoding="utf-8")

    def edit(self, change) -> list:
        with sh.god.scope():
            sh.services.Worldloader().load(self.path)
            change(sh.services.EditService())
            world_file = sh.services.WorldFile(self.path)
            world_file.sync(sh.god.world)
            world_file.save()
        after = self.path.read_text(encoding="utf-8")
        return [
            line
            for line in difflib.unified_diff(
                WRAPPED.splitlines(), after.splitlines(), lineterm="", n=0
            )
            if line[:1] in "+-" and line[:3] not in ("+++", "---")
        ]

    def test_a_sync_without_changes_rewrites_nothing(self):
        self.assertEqual(self.edit(lambda service: None), [])

    def test_setting_a_plain_field_changes_its_line_only(self):
        changed = self.edit(lambda s: s.set_fields("earth", {"albedo_bond": "0.31"}))
        self.assertEqual(
            changed, ["-      albedo_bond: 0.306", "+      albedo_bond: 0.31"]
        )

    def test_a_value_keeps_the_unit_the_file_wrote_it_in(self):
        changed = self.edit(lambda s: s.set_fields("sol", {"mass": "2.0e+30:kg"}))
        units = sh.utils.units
        in_sol = units.convert(2.0e30, units.MassUnit.KG, units.MassUnit.MSOL)
        self.assertEqual(
            changed,
            ["-        value: 1.0", "+        value: {}".format(_scalar(in_sol))],
        )
        self.assertIn("unit: MSol", self.path.read_text(encoding="utf-8"))

    def test_hand_wrapped_prose_survives_an_edit(self):
        self.edit(lambda s: s.set_fields("earth", {"albedo_bond": "0.31"}))
        self.assertIn(
            "this whole seed world\n        hangs off, wrapped by hand.",
            self.path.read_text(encoding="utf-8"),
        )

    def test_a_parent_with_dependents_is_refused_and_names_them(self):
        with self.assertRaises(sh.core.exceptions.EntityHasDependentsError) as caught:
            self.edit(lambda s: s.delete("earth"))
        self.assertIn("earth_moon_1", caught.exception.details["dependents"])
        self.assertEqual(self.path.read_text(encoding="utf-8"), WRAPPED)

    def test_deleting_a_moon_removes_its_block_and_backref(self):
        self.edit(lambda s: s.delete("earth_moon_1"))
        with sh.god.scope():
            world = sh.services.Worldloader().load(self.path)
            self.assertNotIn("earth_moon_1", world)
            self.assertEqual(world["earth"].moons, [])

    def test_a_cascade_deletes_everything_hanging_off_and_reloads(self):
        self.edit(lambda s: s.delete("earth", cascade=True))
        with sh.god.scope():
            world = sh.services.Worldloader().load(self.path)
            self.assertEqual(world["sol"].planets, [])
            self.assertFalse(any(e._id.startswith("earth") for e in world.values()))

    def test_a_created_moon_is_appended_and_linked(self):
        moon = {
            "mass": "0.01:MEarth",
            "density": "3300",
            "albedo_bond": "0.1",
            "albedo_gemoetric": "0.1",
        }

        def create(service):
            ask = scripted(strategy="add", semi_major_axis="500000000")
            sh.services.CreateService(ask=ask).create(
                "Moon", "earth", values=moon, entity_id="moon_2"
            )

        changed = self.edit(create)
        self.assertIn("+    - type: Moon", changed)
        with sh.god.scope():
            world = sh.services.Worldloader().load(self.path)
            self.assertIn("moon_2", world["earth"].moons)

    def test_set_refuses_values_out_of_range_and_keeps_the_file(self):
        for values in (
            {"albedo_bond": "123123"},
            {"albedo_bond": "-0.1"},
            {"greenhouse_effect": "0"},
            {"greenhouse_effect": "2"},
        ):
            with self.subTest(values=values):
                with self.assertRaises(sh.core.exceptions.ValueOutOfRangeError):
                    self.edit(lambda s: s.set_fields("earth", values))
                self.assertEqual(self.path.read_text(encoding="utf-8"), WRAPPED)
        changed = self.edit(lambda s: s.set_fields("earth", {"greenhouse_effect": "1"}))
        self.assertEqual(
            changed,
            ["-      greenhouse_effect: 0.615", "+      greenhouse_effect: 1.0"],
        )

    def test_set_refuses_parent_and_unknown_fields(self):
        for values in ({"parent_planet": "earth"}, {"moons": "x"}, {"nonsense": "1"}):
            with self.subTest(values=values):
                with self.assertRaises(sh.core.exceptions.UnknownFieldError):
                    self.edit(lambda s: s.set_fields("earth_moon_1", values))


class EmptyWorld(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "world.yml"
        sh.services.BaseService.new_world(self.path, empty=True)

    def edit(self, change) -> str:
        with sh.god.scope():
            sh.services.Worldloader().load(self.path)
            change()
            world_file = sh.services.WorldFile(self.path)
            world_file.sync(sh.god.world)
            world_file.save()
        return self.path.read_text(encoding="utf-8")

    def test_an_empty_world_loads_takes_a_star_and_empties_again(self):
        self.assertEqual(self.edit(lambda: None), "world:\n  entities: []\n")
        values = {"mass": "0.9:MSol", "current_age": "4.0:Gyr"}
        text = self.edit(
            lambda: sh.services.CreateService().create(
                "Star", values=values, entity_id="vesta_star"
            )
        )
        self.assertIn("    - type: Star\n      id: vesta_star\n", text)
        with sh.god.scope():
            sh.services.Worldloader().load(self.path)
            self.assertEqual(list(sh.god.world), ["vesta_star"])
        text = self.edit(lambda: sh.services.EditService().delete("vesta_star"))
        self.assertEqual(text, "world:\n  entities: []\n")

    def test_a_backref_added_to_the_last_entity_stays_in_its_block(self):
        values = {"mass": "0.9:MSol", "current_age": "4.0:Gyr"}
        self.edit(
            lambda: sh.services.CreateService().create(
                "Star", values=values, entity_id="vesta_star"
            )
        )
        orbit = {"semi_major_axis": "1:ASol"}
        self.edit(
            lambda: sh.services.CreateService().create(
                "Orbit", "vesta_star", values=orbit, entity_id="vesta_orbit"
            )
        )
        with sh.god.scope():
            world = sh.services.Worldloader().load(self.path)
            self.assertEqual(world["vesta_star"].orbits, ["vesta_orbit"])
        star, orbit_block = self.path.read_text(encoding="utf-8").split("- type: Orbit")
        self.assertIn("orbits:", star)
        self.assertNotIn("orbits:", orbit_block)


@unittest.skipUnless(
    sys.platform == "win32", "only Windows refuses to replace an open file"
)
class HeldOpen(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "world.yml"
        self.path.write_text(SEED_TEXT, encoding="utf-8")

    def save_while_held(self, seconds: float) -> None:
        with sh.god.scope():
            sh.services.Worldloader().load(self.path)
            sh.services.EditService().set_fields("earth", {"albedo_bond": "0.31"})
            world_file = sh.services.WorldFile(self.path)
            world_file.sync(sh.god.world)
            held = open(self.path, encoding="utf-8")
            timer = threading.Timer(seconds, held.close)
            timer.start()
            self.addCleanup(timer.cancel)
            self.addCleanup(held.close)
            world_file.save()

    def test_a_file_held_for_a_moment_is_written_once_it_is_free(self):
        self.save_while_held(0.3)
        self.assertIn("albedo_bond: 0.31", self.path.read_text(encoding="utf-8"))

    def test_a_file_held_for_good_fails_and_leaves_no_temporary(self):
        with self.assertRaises(PermissionError):
            self.save_while_held(30)
        self.assertFalse(self.path.with_name("world.yml.tmp").exists())
        self.assertEqual(self.path.read_text(encoding="utf-8"), SEED_TEXT)


class Numbers(unittest.TestCase):
    def test_exponents_keep_a_dot_so_pyyaml_reads_a_float(self):
        for value in (1e21, 5e-05, 4.0e9, 0.306, 1.6000000000000003):
            with self.subTest(value=value):
                written = _scalar(value)
                self.assertIsInstance(
                    yaml.safe_load("x: {}".format(written))["x"], float
                )
                self.assertAlmostEqual(
                    yaml.safe_load("x: {}".format(written))["x"], value
                )
        self.assertEqual(_scalar(1.6000000000000003), "1.6")
