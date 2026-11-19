import json
import os
import tempfile
import unittest
from pathlib import Path

import shamash as sh
from tests.worlds import computed, quiet_logging

pipeline = sh.services.pipeline


def touch(path: Path, seconds: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(b"built")
    os.utime(path, (seconds, seconds))


class States(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        with computed():
            sh.services.CartographyService().init_project("earth", self.project)

    def states(self) -> dict:
        entry = sh.services.cartography.read_manifest(self.project)["bodies"]["earth"]
        with computed():
            return {
                s.step.name: s for s in pipeline.states(self.project, "earth", entry)
            }

    def build_through_climate(self) -> None:
        seed = sh.services.tectonics.phases(self.project, "earth")[-1] / "seed"
        seed.mkdir(parents=True)
        plate = {
            "type": "Polygon",
            "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 0]]],
        }
        (seed / "plates.geojson").write_text(
            json.dumps(
                {"features": [{"geometry": plate, "properties": {"PLATEID1": 1}}]}
            )
        )
        reconstructed = sh.services.tectonics.output(self.project, "earth")
        touch(pipeline.drawing(self.project, "earth"), 1000)
        touch(reconstructed, 2000)
        touch(reconstructed.parent.parent / "next" / "plates.geojson", 2000)
        touch(sh.services.terrain.output(self.project, "earth"), 3000)
        touch(sh.services.climate.output(self.project, "earth"), 4000)
        touch(sh.services.hydrology.output(self.project, "earth"), 5000)

    def test_a_fresh_project_is_blocked_after_tectonics_with_erosion_off(self):
        states = self.states()
        self.assertEqual(states["tectonics"].state, pipeline.BLOCKED)
        self.assertIn("no plates drawn", states["tectonics"].reason)
        self.assertEqual(states["terrain"].state, pipeline.BLOCKED)
        self.assertEqual(states["erosion"].state, pipeline.OFF)

    def test_a_newer_input_makes_the_step_and_everything_after_it_stale(self):
        self.build_through_climate()
        before = self.states()
        self.assertEqual(
            [before[name].state for name in ("terrain", "climate", "hydrology")],
            [pipeline.BUILT] * 3,
        )
        touch(sh.services.terrain.output(self.project, "earth"), 4500)
        after = self.states()
        self.assertEqual(after["terrain"].state, pipeline.BUILT)
        self.assertEqual(after["climate"].state, pipeline.STALE)
        self.assertEqual(after["climate"].reason, "earth/terrain/v1/dem.png is newer")
        self.assertEqual(after["hydrology"].state, pipeline.STALE)
        self.assertEqual(after["hydrology"].reason, "climate is stale")

    def test_a_climate_made_from_another_terrain_variant_is_stale(self):
        self.build_through_climate()
        sh.services.variants.record(self.project, ["earth"], "climate")
        terrain = self.project / "earth" / "terrain"
        (terrain / "v2").mkdir()
        os.utime(terrain / "v1" / "dem.png", (3000, 3000))
        sh.services.variants.choose(self.project, "earth", "terrain", 2)
        touch(terrain / "v2" / "dem.png", 3000)
        climate = self.states()["climate"]
        self.assertEqual(climate.state, pipeline.STALE)
        self.assertEqual(climate.reason, "made from terrain v1; terrain v2 is chosen")
