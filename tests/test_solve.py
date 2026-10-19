import tempfile
import unittest
from pathlib import Path

import shamash as sh
from shamash import cli
from tests.worlds import clean_process_world, computed, quiet_logging

FIFTEEN_C = 288.15


class Solving(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_every_free_field_reaches_the_target(self):
        for free in sh.services.SolveService.FREE:
            with self.subTest(free=free), computed():
                sh.services.SolveService().solve("earth", FIFTEEN_C, free)
                mean = sh.services.SolveService.mean_temperature(
                    sh.god.summons("earth")
                )
                self.assertAlmostEqual(mean, FIFTEEN_C, delta=1e-4)

    def test_the_free_field_moves_on_the_entity_it_belongs_to(self):
        owners = {
            "greenhouse_effect": "earth",
            "albedo_bond": "earth",
            "semi_major_axis": "solar_stable_habitable_orbit",
            "mass": "sol",
        }
        for free, owner in owners.items():
            with self.subTest(free=free), computed():
                entity_id, field, value = sh.services.SolveService().solve(
                    "earth", FIFTEEN_C, free
                )
                self.assertEqual((entity_id, field), (owner, free))
                self.assertEqual(getattr(sh.god.summons(owner), free), value)

    def test_an_unreachable_target_names_the_reachable_range(self):
        with computed():
            with self.assertRaises(sh.core.exceptions.TargetUnreachableError) as caught:
                sh.services.SolveService().solve("earth", 773.15, "albedo_bond")
        low, high = caught.exception.details["reachable"]
        self.assertLess(high, 773.15)
        self.assertLess(low, high)

    def test_warmer_needs_less_emissivity(self):
        with computed():
            _, _, warm = sh.services.SolveService().solve(
                "earth", FIFTEEN_C + 10, "greenhouse_effect"
            )
        with computed():
            _, _, cool = sh.services.SolveService().solve(
                "earth", FIFTEEN_C - 10, "greenhouse_effect"
            )
        self.assertLess(warm, cool)


class Verb(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        clean_process_world(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "world.yml"
        self.original = sh.services.BaseService.default_world_path().read_text(
            encoding="utf-8"
        )
        self.path.write_text(self.original, encoding="utf-8")

    def run_solve(self, *extra) -> int:
        return cli.main(
            [
                "solve",
                "earth",
                "--mean-temperature",
                "15:C",
                "--free",
                "greenhouse_effect",
                "-w",
                str(self.path),
                *extra,
            ]
        )

    def test_solve_rewrites_one_line_and_reloads_on_target(self):
        self.assertEqual(self.run_solve(), 0)
        after = self.path.read_text(encoding="utf-8").splitlines()
        changed = [a for a, b in zip(after, self.original.splitlines()) if a != b]
        self.assertEqual(len(changed), 1)
        self.assertIn("greenhouse_effect:", changed[0])
        with sh.god.scope():
            sh.services.Worldloader().load(self.path)
            mean = sh.services.SolveService.mean_temperature(sh.god.summons("earth"))
        self.assertAlmostEqual(mean, FIFTEEN_C, delta=1e-3)

    def test_a_dry_run_writes_nothing(self):
        self.assertEqual(self.run_solve("--dry-run"), 0)
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.original)
