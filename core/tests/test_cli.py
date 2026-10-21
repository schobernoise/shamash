import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import shamash as sh
from shamash import cli
from tests.worlds import clean_process_world, quiet_logging

SEED = sh.services.BaseService.default_world_path()


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    return code, out.getvalue()


class FlagPlacement(unittest.TestCase):

    def test_a_flag_means_the_same_on_either_side_of_the_verb(self):
        before = cli.parse_args(["-w", "w.yml", "-f", "json", "create", "Orbit", "sol"])
        after = cli.parse_args(["create", "Orbit", "sol", "-w", "w.yml", "-f", "json"])
        for field in ("verb", "worldfile", "format", "entity_type", "parent_id"):
            with self.subTest(field=field):
                self.assertEqual(getattr(before, field), getattr(after, field))

    def test_no_verb_leaves_the_original_behaviour_alone(self):
        args = cli.parse_args(["-p"])
        self.assertIsNone(args.verb)
        self.assertTrue(args.print_world)


class Output(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        clean_process_world(self)

    def test_a_bare_run_prints_the_help(self):
        code, printed = run()
        self.assertEqual(code, 0)
        self.assertTrue(printed.startswith("usage: shamash"))

    def test_a_world_alone_is_loaded_and_prints_nothing(self):
        self.assertEqual(run("-w", str(SEED)), (0, ""))

    def test_print_matches_export_in_every_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            for fmt in sh.services.formats.FORMATS:
                with self.subTest(format=fmt):
                    path = Path(tmp) / "out.{}".format(fmt)
                    code, printed = run("-f", fmt, "-p", "-e", str(path))
                    self.assertEqual(code, 0)
                    self.assertEqual(printed, path.read_text(encoding="utf-8"))

    def test_printed_yaml_reloads(self):
        _, printed = run("-p")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "round.yml"
            path.write_text(printed, encoding="utf-8")
            code, again = run("-w", str(path), "-p")
        self.assertEqual(code, 0)
        self.assertEqual(again, printed)

    def test_a_broken_world_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.yml"
            path.write_text("world: {}\n", encoding="utf-8")
            code, printed = run("-w", str(path), "-p")
        self.assertEqual(code, 1)
        self.assertEqual(printed, "")


class CreateVerb(unittest.TestCase):

    def setUp(self):
        quiet_logging(self)
        clean_process_world(self)
        self.enterContext(mock.patch("sys.stdin.isatty", return_value=False))
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.world = Path(self.tmp) / "world.yml"
        self.world.write_text(SEED.read_text(encoding="utf-8"), encoding="utf-8")

    def test_it_writes_the_entity_into_the_world_file(self):
        code, _ = run(
            "create",
            "Star",
            "--id",
            "alpha",
            "--set",
            "mass=1.2:MSol",
            "--set",
            "current_age=2.0:Gyr",
            "-w",
            str(self.world),
            "-y",
        )
        self.assertEqual(code, 0)
        with sh.god.scope():
            sh.services.Worldloader().load(self.world)
            self.assertAlmostEqual(
                sh.god.summons("alpha").mass / 1.98847e30, 1.2, places=3
            )

    def test_it_refuses_without_somewhere_to_write(self):
        self.assertEqual(run("create", "Biosphere", "earth", "-y")[0], 1)

    def test_it_refuses_to_write_csv(self):
        code, _ = run(
            "create", "Biosphere", "earth", "-w", str(self.world), "-f", "csv", "-y"
        )
        self.assertEqual(code, 1)

    def test_it_leaves_the_file_alone_when_it_cannot_ask(self):
        before = self.world.read_text(encoding="utf-8")
        code, _ = run("create", "Atmosphere", "earth", "-w", str(self.world), "-y")
        self.assertEqual(code, 1)
        self.assertEqual(self.world.read_text(encoding="utf-8"), before)

    def test_e_redirects_the_write_and_leaves_w_untouched(self):
        before = self.world.read_text(encoding="utf-8")
        elsewhere = Path(self.tmp) / "other.yml"
        code, _ = run(
            "create",
            "Biosphere",
            "earth",
            "--answer",
            "conflict=replace",
            "-w",
            str(self.world),
            "-e",
            str(elsewhere),
            "-y",
        )
        self.assertEqual(code, 0)
        self.assertEqual(self.world.read_text(encoding="utf-8"), before)
        self.assertTrue(elsewhere.read_text(encoding="utf-8"))

    def test_it_will_not_overwrite_without_being_told(self):
        before = self.world.read_text(encoding="utf-8")
        code, _ = run(
            "create",
            "Biosphere",
            "earth",
            "--answer",
            "conflict=replace",
            "-w",
            str(self.world),
        )
        self.assertEqual(code, 1)
        self.assertEqual(self.world.read_text(encoding="utf-8"), before)
