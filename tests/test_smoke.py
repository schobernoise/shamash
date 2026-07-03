import unittest
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib

import my_package
from my_package.cli import main


class SmokeTests(unittest.TestCase):
    def test_package_exports_version(self) -> None:
        with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as handle:
            project_version = tomllib.load(handle)["project"]["version"]

        self.assertEqual(my_package.__version__, project_version)

    def test_entrypoint_runs(self) -> None:
        self.assertEqual(main([]), 0)
