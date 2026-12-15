import contextlib
import io
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

import shamash as sh
from tests.worlds import quiet_logging

FIXTURE = Path(__file__).parent / "data" / "plates.gpkg"


class Missing(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        scope = sh.god.scope()
        scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
        with contextlib.redirect_stdout(io.StringIO()):
            sh.services.CartographyService().init_project(
                "earth", self.directory, width=720, moon_width=360
            )
        self.entry = sh.services.cartography.read_manifest(self.directory)["bodies"]["earth"]
        self.temp = sh.services.tectonics.working_folder(self.directory, "earth")

    def missing(self, step, body_id="earth"):
        return step.missing(self.directory, body_id, self.entry)

    def touch(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")

    def test_tectonics_needs_a_plate_with_geometry_not_just_a_file(self):
        self.assertIn("no plates drawn", self.missing(sh.services.tectonics))
        self.temp.mkdir(parents=True)
        drawing = self.temp / "plates.gpkg"
        shutil.copy(FIXTURE, drawing)
        self.assertIsNone(self.missing(sh.services.tectonics))
        with contextlib.closing(sqlite3.connect(drawing)) as database, database:
            database.execute("DELETE FROM plates")
        self.assertIn("no plates drawn", self.missing(sh.services.tectonics))

    def test_no_plates_names_what_generating_them_needs(self):
        self.assertIn("map plates", self.missing(sh.services.tectonics))
        sh.god.summons("earth").core_density = None
        self.assertIn("earth's core_density", self.missing(sh.services.tectonics))
        tectonics = sh.god.summons_companion("earth", sh.models.Tectonics)
        del sh.god.world[tectonics._id]
        self.assertIn("a Tectonics companion on earth", self.missing(sh.services.tectonics))

    def test_terrain_needs_a_reconstructed_snapshot(self):
        self.assertIn("map tectonics", self.missing(sh.services.terrain))
        snapshot = self.temp.with_name("earth-4800000000")
        self.touch(snapshot / "reconstructed" / "plates_0Ma.geojson")
        self.touch(snapshot / "next" / "plates.geojson")
        self.assertIn("map tectonics", self.missing(sh.services.terrain))
        present = self.directory / "earth" / "snapshots" / "earth-4800000000"
        self.touch(present / "reconstructed" / "plates_0Ma.geojson")
        self.touch(present / "next" / "plates.geojson")
        self.assertIsNone(self.missing(sh.services.terrain))

    def test_climate_needs_a_dem_and_an_atmosphere(self):
        self.assertIn("no DEM", self.missing(sh.services.climate))
        self.touch(sh.services.terrain.output(self.directory, "earth"))
        self.assertIsNone(self.missing(sh.services.climate))
        self.touch(sh.services.terrain.output(self.directory, "earth_moon_1"))
        self.assertIn("no atmosphere", self.missing(sh.services.climate, "earth_moon_1"))

    def test_a_climate_that_never_finished_is_no_climate(self):
        self.touch(sh.services.terrain.output(self.directory, "earth"))
        self.touch(sh.services.climate.climate_directory(self.directory, "earth") / "planet.json")
        for step in (sh.services.erosion.missing, sh.services.climate.climate_missing):
            with self.subTest(step=step.__module__):
                self.assertIn("map climate", step(self.directory, "earth", self.entry))
        self.touch(sh.services.climate.output(self.directory, "earth"))
        for step in (sh.services.erosion.missing, sh.services.climate.climate_missing):
            with self.subTest(step=step.__module__):
                self.assertIsNone(step(self.directory, "earth", self.entry))


if __name__ == "__main__":
    unittest.main()
